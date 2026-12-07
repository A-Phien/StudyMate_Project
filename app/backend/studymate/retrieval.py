from __future__ import annotations

from collections import Counter
import math
import re

from .pdf_ingest import TextChunk


_TOKEN_RE = re.compile(r"[^\W_]+", flags=re.UNICODE)
_STOP_WORDS = {
    "và", "là", "của", "có", "cho", "trong", "được", "các", "những", "một",
    "thì", "với", "này", "đó", "theo", "từ", "khi", "về", "như", "ở", "ra",
    "để", "đến", "hay", "hoặc", "nào", "gì", "tại", "do", "bởi", "đã", "sẽ",
}
_MIN_SCORE = 0.10
_MIN_QUERY_COVERAGE = 0.35
_MIN_TOP_SCORE_RATIO = 0.68


def tokenize(text: str) -> list[str]:
    return [token for token in _TOKEN_RE.findall(text.lower()) if token not in _STOP_WORDS and len(token) > 1]


def search_chunks(query: str, chunks: list[TextChunk], limit: int = 5) -> list[tuple[float, TextChunk]]:
    """Xếp hạng và loại kết quả yếu trước khi trả về các đoạn đáng xem."""
    # Chuyển truy vấn và từng đoạn văn thành số lượng token trước khi tính trọng số.
    query_terms = Counter(tokenize(query))
    if not query_terms or not chunks:
        return []

    documents = [Counter(tokenize(chunk.text)) for chunk in chunks]
    document_frequency: Counter[str] = Counter()
    for terms in documents:
        document_frequency.update(terms.keys())
    total_docs = len(documents)

    def vector(terms: Counter[str]) -> dict[str, float]:
        # TF-IDF tăng trọng số cho thuật ngữ hiếm nhưng hữu ích và giảm trọng số từ xuất hiện khắp nơi.
        values = {
            term: (1 + math.log(count)) * (math.log((1 + total_docs) / (1 + document_frequency[term])) + 1)
            for term, count in terms.items()
        }
        norm = math.sqrt(sum(value * value for value in values.values()))
        return {term: value / norm for term, value in values.items()} if norm else {}

    # Độ tương đồng cosine so sánh các vector đã chuẩn hóa nên độ dài đoạn văn ít ảnh hưởng hơn.
    qv = vector(query_terms)
    ranked: list[tuple[float, TextChunk]] = []
    for chunk, terms in zip(chunks, documents):
        dv = vector(terms)
        score = sum(weight * dv.get(term, 0.0) for term, weight in qv.items())
        if score > 0:
            ranked.append((score, chunk))
    ranked.sort(key=lambda item: item[0], reverse=True)
    if not ranked:
        return []

    # Không ép đủ 5 kết quả: các đoạn yếu hơn nhiều so với kết quả tốt nhất dễ gây nhiễu.
    minimum_score = max(_MIN_SCORE, ranked[0][0] * _MIN_TOP_SCORE_RATIO)
    query_vocabulary = set(query_terms)
    relevant = [
        (score, chunk)
        for score, chunk in ranked
        if score >= minimum_score
        and len(query_vocabulary.intersection(tokenize(chunk.text))) / len(query_vocabulary) >= _MIN_QUERY_COVERAGE
    ]
    return relevant[:limit]
