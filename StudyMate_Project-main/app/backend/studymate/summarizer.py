from __future__ import annotations

from collections import Counter
import math
import re

from .pdf_ingest import TextChunk
from .retrieval import tokenize


_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-ỸĐ0-9“\"'(])")
_ABBREVIATIONS = (
    "ts", "ths", "pgs", "gs", "tp", "st", "dr", "mr", "mrs", "ms",
    "e.g", "i.e", "etc", "vs", "cf", "no", "vol", "fig", "eq", "approx",
)
_MAX_SENTENCES = 5000
_MIN_SUMMARY_WORDS = 8


def _split_sentences(text: str) -> list[str]:
    """Bảo vệ dấu chấm viết tắt, số thập phân, đề mục và ellipsis trước khi tách câu."""
    marker = "\uE000"
    protected = text
    # Ellipsis là một dấu ngắt ý, không phải ba ranh giới câu độc lập.
    protected = re.sub(r"(?:\.{3,}|…+)", marker, protected)
    # Không tách giữa các thành phần số thập phân hoặc số mục như 2.1.3.
    protected = re.sub(r"(?<=\d)\.(?=\d)", marker, protected)
    protected = re.sub(r"(?<!\w)(\d+)\.(?=\s+[A-ZÀ-ỸĐ])", lambda match: match.group(1) + marker, protected)
    # Các từ viết tắt thường gặp trong tài liệu tiếng Việt và học thuật.
    for abbreviation in _ABBREVIATIONS:
        protected = re.sub(rf"\b{re.escape(abbreviation)}\.", lambda m: m.group(0)[:-1] + marker, protected, flags=re.I)
    parts = _SENTENCE_BREAK.split(protected)
    return [part.replace(marker, ".").strip() for part in parts if part.strip()]


def summarize_chunks(chunks: list[TextChunk], length: str = "short") -> list[dict]:
    """Chọn câu có nội dung từ văn bản nguồn, giữ nguyên trang và section trích dẫn."""
    sentences: list[dict] = []
    seen: set[str] = set()
    total_words = sum(len(chunk.text.split()) for chunk in chunks)
    if total_words < 40:
        return []

    for chunk in chunks:
        for sentence in _split_sentences(chunk.text):
            terms = tokenize(sentence)
            # Chặn tiêu đề/câu vụn khiến TextRank trả về kết quả nhiễu.
            if len(terms) < _MIN_SUMMARY_WORDS:
                continue
            key = " ".join(terms)
            if key in seen:
                continue
            seen.add(key)
            sentences.append({"text": sentence, "page": chunk.page_number, "section": chunk.section_title, "terms": Counter(terms)})

    if not sentences:
        return []
    if len(sentences) > _MAX_SENTENCES:
        stride = math.ceil(len(sentences) / _MAX_SENTENCES)
        sentences = sentences[::stride][:_MAX_SENTENCES]

    ranks = _text_rank([sentence["terms"] for sentence in sentences])
    limit = 4 if length == "short" else 8
    selected = sorted(range(len(sentences)), key=lambda index: ranks[index], reverse=True)[:limit]
    selected.sort()
    return [{"text": sentences[i]["text"], "page": sentences[i]["page"], "section": sentences[i]["section"]} for i in selected]


def _text_rank(sentence_terms: list[Counter[str]], damping: float = 0.85, iterations: int = 25) -> list[float]:
    """Xếp hạng câu theo độ liên hệ ngữ nghĩa dựa trên TF-IDF và PageRank."""
    count = len(sentence_terms)
    if count == 1:
        return [1.0]
    document_frequency: Counter[str] = Counter()
    for terms in sentence_terms:
        document_frequency.update(terms.keys())
    vectors: list[dict[str, float]] = []
    for terms in sentence_terms:
        weighted = {term: (1 + math.log(freq)) * (math.log((1 + count) / (1 + document_frequency[term])) + 1) for term, freq in terms.items()}
        norm = math.sqrt(sum(value * value for value in weighted.values()))
        vectors.append({term: value / norm for term, value in weighted.items()} if norm else {})
    graph: list[dict[int, float]] = [dict() for _ in range(count)]
    row_sums = [0.0] * count
    for left in range(count):
        for right in range(left + 1, count):
            smaller, larger = (vectors[left], vectors[right]) if len(vectors[left]) < len(vectors[right]) else (vectors[right], vectors[left])
            similarity = sum(weight * larger.get(term, 0.0) for term, weight in smaller.items())
            if similarity > 0:
                graph[left][right] = graph[right][left] = similarity
                row_sums[left] += similarity
                row_sums[right] += similarity
    ranks = [1.0 / count] * count
    for _ in range(iterations):
        updated = [(1.0 - damping) / count] * count
        for target in range(count):
            for source, similarity in graph[target].items():
                if row_sums[source]:
                    updated[target] += damping * ranks[source] * similarity / row_sums[source]
        ranks = updated
    return ranks
