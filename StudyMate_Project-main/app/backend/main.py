from __future__ import annotations

from contextlib import asynccontextmanager
import logging
import sqlite3
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, Response, UploadFile, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.studymate.answering import answer_from_sources
from backend.studymate.gemini_client import GeminiConfigurationError
from backend.studymate.study_content import generate_flashcards, generate_quiz_questions
from backend.studymate.pdf_ingest import TextChunk, extract_pdf
from backend.studymate import database as db
from backend.studymate.database import DocumentRecord
from backend.studymate.retrieval import search_chunks
from backend.studymate.summarizer import summarize_chunks


MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_FILES_PER_UPLOAD = 10

@asynccontextmanager
async def lifespan(app: FastAPI):
    db.initialize()
    yield


app = FastAPI(
    title="StudyMate API",
    description="API xử lý PDF và tìm đoạn văn bản có liên quan.",
    version="0.2.0",
    lifespan=lifespan,
)

@app.exception_handler(db.MissingRecord)
async def missing_record(request: Request, exc: db.MissingRecord):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(sqlite3.Error)
@app.exception_handler(OSError)
async def storage_error(request: Request, exc: Exception):
    logging.getLogger(__name__).error("Storage operation failed", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Không thể lưu hoặc đọc dữ liệu local."})


# Vite phục vụ ứng dụng Vue trên cổng 5173 và API Python trên cổng 8000.
# CORS chỉ cho phép giao diện chạy local gọi API này.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)


class SearchRequest(BaseModel):
    # Giới hạn dữ liệu người dùng nhập để tránh truy vấn quá lớn khi dán nhầm.
    query: str = Field(min_length=2, max_length=300)
    limit: int = Field(default=5, ge=1, le=10)
    section_id: str | None = None


class SummaryRequest(BaseModel):
    # Cho phép tóm tắt toàn file hoặc giới hạn trong một mục đã nhận diện.
    section_id: str | None = None
    length: Literal["short", "detailed"] = "short"


class StudyTopicRequest(BaseModel):
    section_id: str | None = None


class QuizSubmitRequest(BaseModel):
    answers: dict[str, str]


def describe_document(document: DocumentRecord) -> dict:
    """Chỉ trả về thông tin tài liệu; toàn bộ nội dung văn bản vẫn ở backend."""
    return {
        "id": document.document_id,
        "filename": document.filename,
        "page_count": document.page_count,
        "chunk_count": sum(section.chunk_count for section in document.sections),
        "size_bytes": document.size_bytes,
        "uploaded_at": document.uploaded_at,
        "section_count": len(document.sections),
        "sections": [
            {
                "id": section.section_id,
                "title": section.title,
                "start_page": section.start_page,
                "end_page": section.end_page,
                "chunk_count": section.chunk_count,
            }
            for section in document.sections
        ],
    }


@app.get("/api/health")
def health() -> dict[str, str]:
    """Endpoint nhỏ để giao diện kiểm tra backend có hoạt động hay không."""
    return {"status": "ok", "service": "StudyMate API"}


@app.get("/api/documents")
def list_documents() -> list[dict]:
    """Liệt kê PDF đã lưu trong SQLite."""
    return [describe_document(document) for document in db.list_documents()]


@app.post("/api/documents")
async def upload_documents(files: list[UploadFile] = File(...)) -> dict:
    """Kiểm tra từng PDF, trích văn bản theo trang/chương và lưu tài liệu hợp lệ."""
    if not files:
        raise HTTPException(status_code=400, detail="Chưa chọn file PDF.")
    if len(files) > MAX_FILES_PER_UPLOAD:
        for uploaded in files:
            await uploaded.close()
        raise HTTPException(status_code=413, detail="Mỗi lần chỉ tải tối đa 10 file PDF.")

    pending: list[DocumentRecord] = []
    errors: list[dict[str, str]] = []
    for uploaded in files:
        filename = (uploaded.filename or "Tệp không tên").replace("\\", "/").split("/")[-1]
        try:
            # Kiểm tra cả phần mở rộng và chữ ký PDF; loại MIME của trình duyệt có thể bị giả mạo.
            if not filename.lower().endswith(".pdf"):
                raise ValueError("Đây không phải file PDF.")

            content = await uploaded.read(MAX_UPLOAD_BYTES + 1)
            if len(content) > MAX_UPLOAD_BYTES:
                raise ValueError("File vượt quá giới hạn 25 MB.")
            if not content.startswith(b"%PDF"):
                raise ValueError("Nội dung file không có chữ ký PDF hợp lệ.")

            try:
                extracted = await run_in_threadpool(extract_pdf, content, filename)
            except ValueError as exc:
                raise ValueError(str(exc)) from exc
            except Exception as exc:
                # Không trả chi tiết bộ phân tích nội bộ cho trình duyệt khi tệp lỗi.
                raise ValueError("Không đọc được file. Có thể PDF bị lỗi hoặc không được hỗ trợ.") from exc

            pending.append(await run_in_threadpool(db.save_document, filename, content, extracted))
        except ValueError as exc:
            errors.append({"filename": filename, "message": str(exc)})
        except (sqlite3.Error, OSError):
            logging.getLogger(__name__).exception("PDF storage failed")
            errors.append({"filename": filename, "message": "Không thể lưu PDF vào bộ nhớ local."})
        finally:
            # Đóng luồng tạm cho từng file dù file đó hợp lệ hay gặp lỗi.
            await uploaded.close()

    return {
        "documents": [describe_document(document) for document in pending],
        "errors": errors,
    }


@app.delete("/api/documents/{document_id}", status_code=204)
def delete_document(document_id: str) -> Response:
    """Xóa PDF local và toàn bộ dữ liệu liên quan."""
    if not db.delete_document(document_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")
    # Phản hồi 204 không được chứa phần thân JSON.
    return Response(status_code=204)


@app.post("/api/documents/{document_id}/search")
def search_document(document_id: str, request: SearchRequest) -> dict:
    """Chỉ trả các đoạn vượt ngưỡng liên quan; điểm xếp hạng không đưa ra giao diện."""
    document = db.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")

    search_chunks_for = document.chunks
    if request.section_id:
        if not any(section.section_id == request.section_id for section in document.sections):
            raise HTTPException(status_code=404, detail="Không tìm thấy mục trong tài liệu.")
        search_chunks_for = [chunk for chunk in document.chunks if chunk.section_id == request.section_id]

    ranked = search_chunks(request.query, search_chunks_for, limit=request.limit)
    return {
        "query": request.query,
        "section_id": request.section_id,
        "results": [
            {
                "filename": chunk.document_name,
                "section": chunk.section_title,
                "page": chunk.page_number,
                "text": chunk.text,
            }
            for _, chunk in ranked
        ],
    }


@app.post("/api/documents/{document_id}/answer")
def answer_document(document_id: str, request: SearchRequest) -> dict:
    """Truy xuất nguồn trước, rồi nhờ Gemini trả lời ngắn dựa riêng trên các nguồn đó."""
    document = db.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")

    search_chunks_for = document.chunks
    if request.section_id:
        if not any(section.section_id == request.section_id for section in document.sections):
            raise HTTPException(status_code=404, detail="Không tìm thấy mục trong tài liệu.")
        search_chunks_for = [chunk for chunk in document.chunks if chunk.section_id == request.section_id]

    # Chặn câu hỏi ngoài tài liệu trước khi gọi API để tiết kiệm hạn mức miễn phí.
    ranked = search_chunks(request.query, search_chunks_for, limit=request.limit)
    if not ranked:
        generated = answer_from_sources(request.query, [])
        db.save_qa(document_id, request.section_id, request.query, generated)
        return {"query": request.query, **generated}

    try:
        generated = answer_from_sources(request.query, ranked)
    except GeminiConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        # Không đưa nội dung tài liệu hay thông tin xác thực vào log/phản hồi lỗi.
        raise HTTPException(
            status_code=502,
            detail="Gemini đang bận hoặc đã chạm giới hạn miễn phí. Hãy thử lại sau.",
        ) from exc

    db.save_qa(document_id, request.section_id, request.query, generated)
    return {"query": request.query, **generated}


def _study_scope(document: DocumentRecord, section_id: str | None) -> tuple[str, list[TextChunk]]:
    """Lấy đúng phần nội dung người học chọn để giới hạn token gửi cho Gemini."""
    if not section_id:
        return "Toàn bộ tài liệu", document.chunks
    section = next((item for item in document.sections if item.section_id == section_id), None)
    if section is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy chủ đề trong tài liệu.")
    scoped_chunks = [chunk for chunk in document.chunks if chunk.section_id == section_id]
    return section.title, scoped_chunks


@app.post("/api/documents/{document_id}/study/flashcards")
def create_flashcards(document_id: str, request: StudyTopicRequest) -> dict:
    """Sinh một bộ flashcard cho chủ đề đã chọn; mỗi thẻ giữ trang nguồn đã kiểm tra."""
    document = db.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")
    topic_title, chunks = _study_scope(document, request.section_id)
    try:
        cards = generate_flashcards(chunks, topic_title)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except GeminiConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Không tạo được flashcard. Gemini có thể đang bận hoặc hết hạn mức miễn phí.") from exc
    return {"filename": document.filename, "topic_title": topic_title, "cards": cards}


@app.post("/api/documents/{document_id}/study/quizzes")
def create_quiz(document_id: str, request: StudyTopicRequest) -> dict:
    """Tạo quiz một lần; đáp án đúng và giải thích chỉ được gửi sau khi nộp bài."""
    document = db.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")
    topic_title, chunks = _study_scope(document, request.section_id)
    try:
        questions = generate_quiz_questions(chunks, topic_title)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except GeminiConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Không tạo được quiz. Gemini có thể đang bận hoặc hết hạn mức miễn phí.") from exc

    quiz_id = str(uuid4())
    db.save_quiz(quiz_id, document_id, request.section_id, topic_title, questions)
    # Chưa trả đáp án, giải thích hoặc nguồn trước khi người học nộp.
    return {
        "quiz_id": quiz_id,
        "filename": document.filename,
        "topic_title": topic_title,
        "questions": [
            {"id": f"q{index}", "question": question["question"], "options": question["options"]}
            for index, question in enumerate(questions, start=1)
        ],
    }


@app.post("/api/documents/{document_id}/study/quizzes/{quiz_id}/submit")
def submit_quiz(document_id: str, quiz_id: str, request: QuizSubmitRequest) -> dict:
    """Chấm bài ở backend, rồi mới gửi đáp án, giải thích và trang nguồn về giao diện."""
    try:
        return db.submit_quiz(document_id, quiz_id, request.answers)
    except db.AlreadySubmitted as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/documents/{document_id}/qa-history")
def get_qa_history(document_id: str) -> list[dict]:
    return db.qa_history(document_id)


@app.get("/api/documents/{document_id}/study/history")
def get_quiz_history(document_id: str) -> list[dict]:
    return db.quiz_history(document_id)


@app.get("/api/documents/{document_id}/study/wrong-answers")
def get_wrong_answers(document_id: str) -> list[dict]:
    return db.wrong_answers(document_id)


class ReviewRequest(BaseModel):
    selected_option_id: str


@app.post("/api/documents/{document_id}/study/attempts/{attempt_id}/review/{question_id}")
def review_answer(document_id: str, attempt_id: str, question_id: str, request: ReviewRequest) -> dict:
    try:
        return db.review_answer(document_id, attempt_id, question_id, request.selected_option_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/documents/{document_id}/summary")
def summarize_document(document_id: str, request: SummaryRequest) -> dict:
    """Tóm tắt toàn PDF hoặc một mục bằng cách chọn câu quan trọng từ nguồn."""
    document = db.get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu.")

    summary_chunks = document.chunks
    scope_title = "Toàn bộ tài liệu"
    if request.section_id:
        section = next(
            (item for item in document.sections if item.section_id == request.section_id),
            None,
        )
        if section is None:
            raise HTTPException(status_code=404, detail="Không tìm thấy mục trong tài liệu.")
        scope_title = section.title
        summary_chunks = [chunk for chunk in document.chunks if chunk.section_id == section.section_id]

    # TextRank chọn câu có sẵn trong PDF và giữ lại số trang làm căn cứ.
    points = summarize_chunks(summary_chunks, request.length)
    if not points:
        raise HTTPException(status_code=422, detail="Mục này chưa có đủ văn bản để tóm tắt.")

    return {
        "document_id": document.document_id,
        "filename": document.filename,
        "scope_title": scope_title,
        "length": request.length,
        "method": "TextRank trích xuất",
        "items": points,
    }
