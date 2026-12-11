from __future__ import annotations

from .gemini_client import generate_json
from .pdf_ingest import TextChunk


MAX_CONTEXT_CHUNKS = 6
MAX_CHARS_PER_CHUNK = 900
MIN_TOPIC_WORDS = 80
FLASHCARD_COUNT = 6
QUIZ_COUNT = 5

_FLASHCARD_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "cards": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "front": {"type": "STRING"},
                    "back": {"type": "STRING"},
                    "source_ids": {"type": "ARRAY", "items": {"type": "STRING"}},
                },
                "required": ["front", "back", "source_ids"],
            },
        }
    },
    "required": ["cards"],
}

_QUIZ_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "questions": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "question": {"type": "STRING"},
                    "options": {
                        "type": "ARRAY",
                        "items": {
                            "type": "OBJECT",
                            "properties": {"id": {"type": "STRING"}, "text": {"type": "STRING"}},
                            "required": ["id", "text"],
                        },
                    },
                    "correct_option_id": {"type": "STRING"},
                    "explanation": {"type": "STRING"},
                    "source_ids": {"type": "ARRAY", "items": {"type": "STRING"}},
                },
                "required": ["question", "options", "correct_option_id", "explanation", "source_ids"],
            },
        }
    },
    "required": ["questions"],
}


def _select_context(chunks: list[TextChunk], topic_title: str) -> tuple[dict[str, TextChunk], str]:
    word_count = sum(len(chunk.text.split()) for chunk in chunks)
    if word_count < MIN_TOPIC_WORDS:
        raise ValueError("Chủ đề này chưa có đủ nội dung để tạo bộ ôn tập. Hãy chọn mục dài hơn hoặc toàn tài liệu.")

    # Lấy mẫu rải theo toàn chủ đề để bao quát nhiều trang mà không gửi cả PDF.
    if len(chunks) <= MAX_CONTEXT_CHUNKS:
        selected = chunks
    else:
        indexes = [round(i * (len(chunks) - 1) / (MAX_CONTEXT_CHUNKS - 1)) for i in range(MAX_CONTEXT_CHUNKS)]
        selected = [chunks[index] for index in dict.fromkeys(indexes)]

    source_map: dict[str, TextChunk] = {}
    parts: list[str] = []
    for index, chunk in enumerate(selected, start=1):
        source_id = f"S{index}"
        source_map[source_id] = chunk
        excerpt = chunk.text[:MAX_CHARS_PER_CHUNK].strip()
        parts.append(f"[{source_id}] trang {chunk.page_number}; mục {chunk.section_title}\n{excerpt}")
    context = f"Chủ đề cần ôn: {topic_title}\n\nNguồn tài liệu:\n" + "\n\n".join(parts)
    return source_map, context


def _valid_sources(source_ids: object, source_map: dict[str, TextChunk]) -> list[dict]:
    if not isinstance(source_ids, list):
        return []
    valid = list(dict.fromkeys(item for item in source_ids if isinstance(item, str) and item in source_map))
    return [
        {
            "filename": source_map[item].document_name,
            "section": source_map[item].section_title,
            "page": source_map[item].page_number,
            "excerpt": source_map[item].text[:320],
        }
        for item in valid
    ]


def generate_flashcards(chunks: list[TextChunk], topic_title: str) -> list[dict]:
    source_map, context = _select_context(chunks, topic_title)
    prompt = (
        context + "\n\nTạo đúng 6 flashcard tiếng Việt để ôn tập. Mặt trước hỏi một ý trọng tâm; mặt sau trả lời ngắn gọn, "
        "không lặp ý và chỉ dùng thông tin trong nguồn. Mỗi thẻ phải ghi source_ids của nguồn trực tiếp hỗ trợ nội dung."
    )
    result = generate_json(prompt, _FLASHCARD_SCHEMA, max_output_tokens=700, temperature=0.2)
    cards = result.get("cards", []) if isinstance(result, dict) else []
    output: list[dict] = []
    for item in cards[:FLASHCARD_COUNT] if isinstance(cards, list) else []:
        front = item.get("front", "").strip() if isinstance(item, dict) and isinstance(item.get("front"), str) else ""
        back = item.get("back", "").strip() if isinstance(item, dict) and isinstance(item.get("back"), str) else ""
        sources = _valid_sources(item.get("source_ids"), source_map) if isinstance(item, dict) else []
        if front and back and sources:
            output.append({"front": front, "back": back, "sources": sources})
    if len(output) < 3:
        raise RuntimeError("Gemini chưa tạo được đủ flashcard có nguồn hợp lệ. Hãy thử lại hoặc chọn chủ đề khác.")
    return output


def generate_quiz_questions(chunks: list[TextChunk], topic_title: str) -> list[dict]:
    source_map, context = _select_context(chunks, topic_title)
    prompt = (
        context + "\n\nTạo đúng 5 câu trắc nghiệm tiếng Việt, mỗi câu có đúng 4 lựa chọn A, B, C, D và chỉ một đáp án đúng. "
        "Giải thích ngắn vì sao đáp án đúng. Không hỏi kiến thức ngoài nguồn, không tạo câu mơ hồ hoặc lặp ý. "
        "Mỗi câu ghi source_ids của nguồn trực tiếp hỗ trợ đáp án."
    )
    result = generate_json(prompt, _QUIZ_SCHEMA, max_output_tokens=1100, temperature=0.2)
    questions = result.get("questions", []) if isinstance(result, dict) else []
    output: list[dict] = []
    for item in questions[:QUIZ_COUNT] if isinstance(questions, list) else []:
        if not isinstance(item, dict):
            continue
        question = item.get("question", "")
        explanation = item.get("explanation", "")
        options = item.get("options", [])
        correct = item.get("correct_option_id", "")
        sources = _valid_sources(item.get("source_ids"), source_map)
        valid_options = (
            isinstance(options, list)
            and len(options) == 4
            and all(
                isinstance(option, dict)
                and isinstance(option.get("id"), str)
                and option["id"] in {"A", "B", "C", "D"}
                and isinstance(option.get("text"), str)
                and option["text"].strip()
                for option in options
            )
            and {option["id"] for option in options} == {"A", "B", "C", "D"}
        )
        valid_correct = isinstance(correct, str) and correct in {"A", "B", "C", "D"}
        if isinstance(question, str) and question.strip() and isinstance(explanation, str) and explanation.strip() and valid_options and valid_correct and sources:
            output.append({
                "question": question.strip(),
                "options": [{"id": option["id"], "text": option["text"].strip()} for option in options],
                "correct_option_id": correct,
                "explanation": explanation.strip(),
                "sources": sources,
            })
    if len(output) < 3:
        raise RuntimeError("Gemini chưa tạo được đủ câu quiz có đáp án và nguồn hợp lệ. Hãy thử lại hoặc chọn chủ đề khác.")
    return output
