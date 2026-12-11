import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

import pymupdf
from fastapi.testclient import TestClient
from backend import main
from backend.studymate import database as db
from backend.studymate.pdf_ingest import ExtractedPDF, TextChunk


def pdf_bytes():
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 72), 'StudyMate learning material. Photosynthesis uses sunlight to produce energy. Plants need water and light.')
        return doc.tobytes()


QUESTIONS = [dict(question='What do plants need?', options=[dict(id='A',text='Light'),dict(id='B',text='Plastic')], correct_option_id='A', explanation='Plants need light.', sources=[dict(filename='sample.pdf',page=1)])]


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.paths = patch.multiple(db, DATA_DIR=root, DB_PATH=root/'studymate.sqlite3', PDF_DIR=root/'pdfs')
        self.paths.start()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.paths.stop)

    def upload(self, client, filename='sample.pdf'):
        response = client.post('/api/documents', files={'files':(filename,pdf_bytes(),'application/pdf')})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['errors'],[],response.text)
        return response.json()['documents'][0]['id']

    def create_quiz(self, client, doc):
        with patch.object(main,'generate_quiz_questions',return_value=QUESTIONS):
            response=client.post(f'/api/documents/{doc}/study/quizzes',json={})
        self.assertEqual(response.status_code,200,response.text)
        self.assertNotIn('correct_option_id',response.json()['questions'][0])
        return response.json()['quiz_id']

    def test_restart_history_review_delete(self):
        with TestClient(main.app) as client:
            doc=self.upload(client)
            other=self.upload(client)  # same filename, different identity
            self.assertEqual((db.PDF_DIR/f'{doc}.pdf').read_bytes()[:4],b'%PDF')
            with patch.object(main,'answer_from_sources',return_value=dict(answer='Light',sources=[],used_gemini=True)):
                self.assertEqual(client.post(f'/api/documents/{doc}/answer',json={'query':'plants light'}).status_code,200)
            quiz=self.create_quiz(client,doc)
        with TestClient(main.app) as client:  # restart lifespan; no in-memory repository
            self.assertEqual(len(client.get('/api/documents').json()),2)
            self.assertTrue(db.get_document(doc).chunks)
            self.assertEqual(client.get(f'/api/documents/{doc}/qa-history').json()[0]['answer'],'Light')
            self.assertEqual(client.post(f'/api/documents/{other}/study/quizzes/{quiz}/submit',json={'answers':{'q1':'B'}}).status_code,404)
            url=f'/api/documents/{doc}/study/quizzes/{quiz}/submit'
            self.assertEqual(client.post(url,json={'answers':{'q1':'Z'}}).status_code,422)
            result=client.post(url,json={'answers':{'q1':'B'}})
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(result.json()['correct_count'],0)
            self.assertEqual(client.post(url,json={'answers':{'q1':'A'}}).status_code,409)
            attempt=result.json()['attempt_id']
        with TestClient(main.app) as client:
            base=f'/api/documents/{doc}/study'
            self.assertEqual(client.get(base+'/history').json()[0]['results'][0]['selected_option_id'],'B')
            wrong=client.get(base+'/wrong-answers').json()
            self.assertEqual(len(wrong),1)
            self.assertNotIn('correct_option_id',wrong[0])
            self.assertEqual(client.get(f'/api/documents/{other}/study/wrong-answers').json(),[])
            review=base+f'/attempts/{attempt}/review/q1'
            self.assertFalse(client.post(review,json={'selected_option_id':'B'}).json()['is_correct'])
            self.assertEqual(len(client.get(base+'/wrong-answers').json()),1)
            self.assertTrue(client.post(review,json={'selected_option_id':'A'}).json()['is_correct'])
        with TestClient(main.app) as client:
            self.assertEqual(client.get(base+'/wrong-answers').json(),[])
            history=client.get(base+'/history').json()[0]
            self.assertEqual(history['correct_count'],0)
            self.assertTrue(history['results'][0]['reviewed_at'])
            self.assertEqual(client.delete(f'/api/documents/{doc}').status_code,204)
            self.assertFalse((db.PDF_DIR/f'{doc}.pdf').exists())
            self.assertTrue((db.PDF_DIR/f'{other}.pdf').exists())
            with db.connection() as conn:
                for table in ('qa_history','quiz_sets','quiz_questions','quiz_attempts','quiz_answers'):
                    self.assertEqual(conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0],0)
                self.assertEqual(conn.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_upload_rollback_and_invalid_file(self):
        with TestClient(main.app) as client:
            response=client.post('/api/documents',files=[('files',('bad.pdf',b'bad','application/pdf')),('files',('good.pdf',pdf_bytes(),'application/pdf'))])
            self.assertEqual(len(response.json()['documents']),1)
            self.assertEqual(len(response.json()['errors']),1)
            broken=ExtractedPDF(1,[TextChunk('bad.pdf',1,'text','nonexistent','title')],[])
            with self.assertRaises(sqlite3.IntegrityError):
                db.save_document('bad.pdf',pdf_bytes(),broken)
            self.assertEqual(len(db.list_documents()),1)
            self.assertEqual(len(list(db.PDF_DIR.iterdir())),1)

    def test_startup_recovers_interrupted_file_operations(self):
        with TestClient(main.app) as client:
            doc=self.upload(client)
        original=db.PDF_DIR/f'{doc}.pdf'
        original.replace(original.with_suffix('.pdf.deleting'))
        orphan=db.PDF_DIR/'aaaaaaaa-aaaa-4aaa-aaaa-aaaaaaaaaaaa.pdf'
        orphan.write_bytes(pdf_bytes())
        pending=db.PDF_DIR/'bbbbbbbb-bbbb-4bbb-aaaa-bbbbbbbbbbbb.pdf.uploading'
        pending.write_bytes(b'test')
        with TestClient(main.app):
            self.assertTrue(original.exists())
            self.assertFalse(orphan.exists())
            self.assertFalse(pending.exists())

    def test_concurrent_submission(self):
        with TestClient(main.app) as client:
            doc=self.upload(client)
            quiz=self.create_quiz(client,doc)
            url=f'/api/documents/{doc}/study/quizzes/{quiz}/submit'
            with ThreadPoolExecutor(max_workers=2) as pool:
                statuses=list(pool.map(lambda _:client.post(url,json={'answers':{'q1':'A'}}).status_code,range(2)))
            self.assertEqual(sorted(statuses),[200,409])

if __name__=='__main__':
    unittest.main()
