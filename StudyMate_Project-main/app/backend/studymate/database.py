"""SQLite repository and local PDF storage. No SQL is needed in API routes."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

from .pdf_ingest import PDFSection, TextChunk

DATA_DIR = Path(os.environ.get('STUDYMATE_DATA_DIR', Path(__file__).resolve().parents[2] / 'data')).expanduser().resolve()
DB_PATH = DATA_DIR / 'studymate.sqlite3'
PDF_DIR = DATA_DIR / 'pdfs'
logger = logging.getLogger(__name__)

SCHEMA = '''
CREATE TABLE IF NOT EXISTS documents (
 id TEXT PRIMARY KEY, filename TEXT NOT NULL, file_path TEXT NOT NULL UNIQUE,
 size_bytes INTEGER NOT NULL, page_count INTEGER NOT NULL, uploaded_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sections (
 document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 id TEXT NOT NULL, title TEXT NOT NULL, start_page INTEGER NOT NULL,
 end_page INTEGER NOT NULL, chunk_count INTEGER NOT NULL, position INTEGER NOT NULL,
 PRIMARY KEY(document_id,id)
);
CREATE TABLE IF NOT EXISTS chunks (
 id INTEGER PRIMARY KEY, document_id TEXT NOT NULL, section_id TEXT NOT NULL,
 page_number INTEGER NOT NULL, text TEXT NOT NULL, position INTEGER NOT NULL,
 FOREIGN KEY(document_id,section_id) REFERENCES sections(document_id,id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS qa_history (
 id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 section_id TEXT, question TEXT NOT NULL, answer TEXT NOT NULL,
 sources_json TEXT NOT NULL, used_gemini INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_sets (
 id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
 section_id TEXT, topic_title TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_questions (
 quiz_id TEXT NOT NULL REFERENCES quiz_sets(id) ON DELETE CASCADE,
 id TEXT NOT NULL, position INTEGER NOT NULL, question TEXT NOT NULL,
 options_json TEXT NOT NULL, correct_option_id TEXT NOT NULL, explanation TEXT NOT NULL,
 sources_json TEXT NOT NULL, PRIMARY KEY(quiz_id,id)
);
CREATE TABLE IF NOT EXISTS quiz_attempts (
 id TEXT PRIMARY KEY, quiz_id TEXT NOT NULL UNIQUE REFERENCES quiz_sets(id) ON DELETE CASCADE,
 correct_count INTEGER NOT NULL, total INTEGER NOT NULL, submitted_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS quiz_answers (
 attempt_id TEXT NOT NULL REFERENCES quiz_attempts(id) ON DELETE CASCADE,
 question_id TEXT NOT NULL, selected_option_id TEXT NOT NULL, correct_option_id TEXT NOT NULL,
 is_correct INTEGER NOT NULL CHECK(is_correct IN (0,1)), reviewed_at TEXT,
 PRIMARY KEY(attempt_id,question_id)
);
CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id,position);
CREATE INDEX IF NOT EXISTS idx_qa_document ON qa_history(document_id,created_at);
CREATE INDEX IF NOT EXISTS idx_quiz_document ON quiz_sets(document_id,created_at);
'''

@dataclass
class DocumentRecord:
    document_id: str
    filename: str
    page_count: int
    sections: list[PDFSection]
    chunks: list[TextChunk]
    size_bytes: int
    uploaded_at: str

class MissingRecord(Exception):
    pass

class AlreadySubmitted(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def encode(value):
    return json.dumps(value, ensure_ascii=False)


@contextmanager
def connection(write=False):
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    try:
        conn.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize():
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    with connection(write=True) as conn:
        # executescript commits any pending transaction; explicit transaction for schema.
        conn.executescript('BEGIN IMMEDIATE;\n' + SCHEMA + '\nCOMMIT;')
    # Recover a staged deletion if interrupted before commit; discard if committed.
    with connection(write=True) as conn:
        for path in PDF_DIR.glob('*.pdf.deleting'):
            original = path.with_suffix('')
            if conn.execute('SELECT 1 FROM documents WHERE file_path=?', (f'pdfs/{original.name}',)).fetchone():
                if not original.exists():
                    path.replace(original)
                else:
                    path.unlink()
            else:
                path.unlink()
        for path in PDF_DIR.glob('*.pdf.uploading'):
            path.unlink()
        # An interruption between rename and commit can leave an unreferenced UUID PDF.
        for path in PDF_DIR.glob('*.pdf'):
            try:
                from uuid import UUID
                UUID(path.stem)
            except ValueError:
                continue
            if not conn.execute('SELECT 1 FROM documents WHERE file_path=?', (f'pdfs/{path.name}',)).fetchone():
                path.unlink()


def _document(conn, row, include_chunks=True):
    doc_id = row['id']
    sections = [PDFSection(s['id'], s['title'], s['start_page'], s['end_page'], s['chunk_count'])
                for s in conn.execute('SELECT * FROM sections WHERE document_id=? ORDER BY position', (doc_id,))]
    chunks = [TextChunk(row['filename'], c['page_number'], c['text'], c['section_id'], c['title'])
              for c in conn.execute('''SELECT c.*, s.title FROM chunks c JOIN sections s
               ON c.document_id=s.document_id AND c.section_id=s.id
               WHERE c.document_id=? ORDER BY c.position''', (doc_id,))] if include_chunks else []
    return DocumentRecord(doc_id, row['filename'], row['page_count'], sections, chunks, row['size_bytes'], row['uploaded_at'])


def list_documents():
    with connection() as conn:
        return [_document(conn, row, False) for row in conn.execute('SELECT * FROM documents ORDER BY uploaded_at,id')]


def get_document(doc_id):
    with connection() as conn:
        row = conn.execute('SELECT * FROM documents WHERE id=?', (doc_id,)).fetchone()
        return _document(conn, row) if row else None


def save_document(filename, content, extracted):
    doc_id = str(uuid4())
    relative = f'pdfs/{doc_id}.pdf'
    final = DATA_DIR / relative
    staged = final.with_suffix('.pdf.uploading')
    uploaded = now()
    try:
        with connection(write=True) as conn:
            with staged.open('xb') as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            conn.execute('INSERT INTO documents VALUES (?,?,?,?,?,?)', (doc_id,filename,relative,len(content),extracted.page_count,uploaded))
            conn.executemany('INSERT INTO sections VALUES (?,?,?,?,?,?,?)', [
                (doc_id,s.section_id,s.title,s.start_page,s.end_page,s.chunk_count,i) for i,s in enumerate(extracted.sections)])
            conn.executemany('INSERT INTO chunks(document_id,section_id,page_number,text,position) VALUES (?,?,?,?,?)', [
                (doc_id,c.section_id,c.page_number,c.text,i) for i,c in enumerate(extracted.chunks)])
            staged.replace(final)
    except BaseException:
        staged.unlink(missing_ok=True)
        final.unlink(missing_ok=True)
        raise
    return DocumentRecord(doc_id,filename,extracted.page_count,extracted.sections,extracted.chunks,len(content),uploaded)


def delete_document(doc_id):
    original = staged = None
    try:
        with connection(write=True) as conn:
            row = conn.execute('SELECT file_path FROM documents WHERE id=?', (doc_id,)).fetchone()
            if not row:
                return False
            original = DATA_DIR / row['file_path']
            staged = original.with_suffix('.pdf.deleting')
            if original.exists():
                original.replace(staged)
            conn.execute('DELETE FROM documents WHERE id=?', (doc_id,))
    except BaseException:
        if staged and staged.exists():
            staged.replace(original)
        raise
    if staged:
        try:
            staged.unlink(missing_ok=True)
        except OSError:
            logger.exception('Deferred PDF cleanup until next startup')
    return True


def save_qa(doc_id, section_id, question, generated):
    with connection(write=True) as conn:
        _require_document(conn,doc_id)
        conn.execute('INSERT INTO qa_history VALUES (?,?,?,?,?,?,?,?)', (str(uuid4()),doc_id,section_id,question,generated['answer'],encode(generated['sources']),int(generated['used_gemini']),now()))


def _require_document(conn, doc_id):
    if not conn.execute('SELECT 1 FROM documents WHERE id=?',(doc_id,)).fetchone():
        raise MissingRecord('Không tìm thấy tài liệu.')


def qa_history(doc_id):
    with connection() as conn:
        _require_document(conn,doc_id)
        return [dict(id=r['id'],section_id=r['section_id'],query=r['question'],answer=r['answer'],sources=json.loads(r['sources_json']),used_gemini=bool(r['used_gemini']),created_at=r['created_at']) for r in conn.execute('SELECT * FROM qa_history WHERE document_id=? ORDER BY created_at DESC,id', (doc_id,))]


def save_quiz(quiz_id, doc_id, section_id, topic_title, questions):
    with connection(write=True) as conn:
        _require_document(conn,doc_id)
        conn.execute('INSERT INTO quiz_sets VALUES (?,?,?,?,?)',(quiz_id,doc_id,section_id,topic_title,now()))
        conn.executemany('INSERT INTO quiz_questions VALUES (?,?,?,?,?,?,?,?)',[(quiz_id,f'q{i}',i,q['question'],encode(q['options']),q['correct_option_id'],q['explanation'],encode(q['sources'])) for i,q in enumerate(questions,1)])


def _question(row):
    return dict(id=row['id'],question=row['question'],options=json.loads(row['options_json']),correct_option_id=row['correct_option_id'],explanation=row['explanation'],sources=json.loads(row['sources_json']))


def _graded(question, selected, correct):
    return {**question,'selected_option_id':selected,'correct_option_id':correct,'correct_option':next(o['text'] for o in question['options'] if o['id']==correct),'is_correct':selected==correct}


def submit_quiz(doc_id, quiz_id, answers):
    with connection(write=True) as conn:
        quiz = conn.execute('SELECT * FROM quiz_sets WHERE id=? AND document_id=?',(quiz_id,doc_id)).fetchone()
        if not quiz:
            raise MissingRecord('Không tìm thấy quiz.')
        if conn.execute('SELECT 1 FROM quiz_attempts WHERE quiz_id=?',(quiz_id,)).fetchone():
            raise AlreadySubmitted('Quiz này đã được nộp.')
        questions = [_question(r) for r in conn.execute('SELECT * FROM quiz_questions WHERE quiz_id=? ORDER BY position',(quiz_id,))]
        if set(answers) != {q['id'] for q in questions}:
            raise ValueError('Hãy chọn đáp án cho tất cả câu hỏi trước khi nộp.')
        graded = []
        for q in questions:
            selected = answers[q['id']]
            if selected not in {o['id'] for o in q['options']}:
                raise ValueError('Có lựa chọn đáp án không hợp lệ.')
            graded.append(_graded(q,selected,q['correct_option_id']))
        attempt_id, submitted = str(uuid4()), now()
        correct_count = sum(q['is_correct'] for q in graded)
        conn.execute('INSERT INTO quiz_attempts VALUES (?,?,?,?,?)',(attempt_id,quiz_id,correct_count,len(graded),submitted))
        conn.executemany('INSERT INTO quiz_answers VALUES (?,?,?,?,?,NULL)',[(attempt_id,q['id'],q['selected_option_id'],q['correct_option_id'],int(q['is_correct'])) for q in graded])
        return dict(quiz_id=quiz_id,attempt_id=attempt_id,topic_title=quiz['topic_title'],section_id=quiz['section_id'],correct_count=correct_count,total=len(graded),submitted_at=submitted,results=graded)


def quiz_history(doc_id):
    with connection() as conn:
        _require_document(conn,doc_id)
        history=[]
        for a in conn.execute('''SELECT a.*,s.topic_title,s.section_id FROM quiz_attempts a JOIN quiz_sets s ON s.id=a.quiz_id WHERE s.document_id=? ORDER BY a.submitted_at DESC,a.id''',(doc_id,)):
            results=[]
            for q in conn.execute('''SELECT q.*, b.selected_option_id,b.correct_option_id AS saved_correct,b.reviewed_at FROM quiz_answers b JOIN quiz_questions q ON q.quiz_id=? AND q.id=b.question_id WHERE b.attempt_id=? ORDER BY q.position''',(a['quiz_id'],a['id'])):
                results.append({**_graded(_question(q),q['selected_option_id'],q['saved_correct']),'reviewed_at':q['reviewed_at']})
            history.append(dict(attempt_id=a['id'],quiz_id=a['quiz_id'],topic_title=a['topic_title'],section_id=a['section_id'],correct_count=a['correct_count'],total=a['total'],submitted_at=a['submitted_at'],results=results))
        return history


def wrong_answers(doc_id):
    with connection() as conn:
        _require_document(conn,doc_id)
        return [dict(attempt_id=r['attempt_id'],quiz_id=r['quiz_id'],id=r['id'],section_id=r['section_id'],topic_title=r['topic_title'],question=r['question'],options=json.loads(r['options_json'])) for r in conn.execute('''SELECT q.*,a.id AS attempt_id,s.section_id,s.topic_title FROM quiz_answers b JOIN quiz_attempts a ON a.id=b.attempt_id JOIN quiz_sets s ON s.id=a.quiz_id JOIN quiz_questions q ON q.quiz_id=s.id AND q.id=b.question_id WHERE s.document_id=? AND b.is_correct=0 AND b.reviewed_at IS NULL ORDER BY a.submitted_at,q.position''',(doc_id,))]


def review_answer(doc_id, attempt_id, question_id, selected):
    with connection(write=True) as conn:
        r=conn.execute('''SELECT q.*,b.correct_option_id AS saved_correct,b.reviewed_at FROM quiz_answers b JOIN quiz_attempts a ON a.id=b.attempt_id JOIN quiz_sets s ON s.id=a.quiz_id JOIN quiz_questions q ON q.quiz_id=s.id AND q.id=b.question_id WHERE s.document_id=? AND b.attempt_id=? AND b.question_id=? AND b.is_correct=0''',(doc_id,attempt_id,question_id)).fetchone()
        if not r:
            raise MissingRecord('Không tìm thấy câu sai.')
        q=_question(r)
        if selected not in {o['id'] for o in q['options']}:
            raise ValueError('Có lựa chọn đáp án không hợp lệ.')
        result=_graded(q,selected,r['saved_correct'])
        if result['is_correct'] and not r['reviewed_at']:
            conn.execute('UPDATE quiz_answers SET reviewed_at=? WHERE attempt_id=? AND question_id=?',(now(),attempt_id,question_id))
        return result
