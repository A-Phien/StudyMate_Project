from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
import math
import re
import statistics
import unicodedata

import pymupdf as fitz


@dataclass(frozen=True)
class TextChunk:
    document_name: str
    page_number: int
    text: str
    section_id: str
    section_title: str


@dataclass(frozen=True)
class PDFSection:
    section_id: str
    title: str
    start_page: int
    end_page: int
    chunk_count: int


@dataclass(frozen=True)
class ExtractedPDF:
    page_count: int
    chunks: list[TextChunk]
    sections: list[PDFSection]


@dataclass
class _Line:
    text: str
    page: int
    bbox: tuple[float, float, float, float]
    font_size: float
    bold: bool


_TOC_LINE = re.compile(r"(?:\.{2,}|…{2,}|·{3,}|\s)\s*\d{1,4}\s*$")
_PAGE_NUMBER = re.compile(r"^\s*(?:[-–—]\s*)?\d{1,4}(?:\s*[-–—])?\s*$")
_TOC_TITLE = re.compile(r"^(?:mục lục|nội dung|table of contents|contents)$", re.I)
_TOC_LEADER = re.compile(r"\.{2,}|…{2,}|·{3,}")
_TITLE_ENDING = (".", ":", ";", "?", "!")
_BOLD_FLAG = 16  # Bit 4 trong flags của span biểu thị font đậm theo PyMuPDF.


def extract_pdf(pdf_bytes: bytes, filename: str) -> ExtractedPDF:
    """Trích văn bản PDF theo bố cục, lọc mục lục/header/footer rồi gom section."""
    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError("Không thể mở PDF. Hãy kiểm tra tệp có hợp lệ không.") from exc

    try:
        if doc.is_encrypted:
            raise ValueError("PDF đang được bảo vệ bằng mật khẩu. Hãy tải bản không khóa.")
        if doc.page_count > 300:
            raise ValueError("Bản thử nghiệm giới hạn tối đa 300 trang mỗi tài liệu.")
        if doc.page_count == 0:
            raise ValueError("PDF không có trang nào.")

        page_lines = [_extract_page_lines(page, index + 1) for index, page in enumerate(doc)]
        repeated = _repeated_edge_text(page_lines, [page.rect.height for page in doc])
        for lines, page in zip(page_lines, doc):
            lines[:] = [line for line in lines if not _is_repeated_edge(line, page.rect.height, repeated)]

        # Phát hiện mục lục theo mật độ dòng leader/số trang, rồi loại nguyên trang khỏi nguồn.
        toc_pages = {i + 1 for i, lines in enumerate(page_lines) if _is_contents_page(lines)}
        page_lines = [lines if i + 1 not in toc_pages else [] for i, lines in enumerate(page_lines)]
        body_font_size = _body_font_size(page_lines)
        toc_entries = _valid_bookmarks(doc, toc_pages)
        sections = _build_sections(page_lines, body_font_size, toc_entries)
        sections = _merge_short_sections(sections)

        chunks: list[TextChunk] = []
        for section in sections:
            for page_number, text in _section_page_text(section):
                for piece in _split_text(text):
                    chunks.append(TextChunk(filename, page_number, piece, section["id"], section["title"]))
            section["chunk_count"] = sum(1 for chunk in chunks if chunk.section_id == section["id"])

        if not chunks:
            raise ValueError("Không trích được văn bản. PDF có thể là bản scan; OCR hiện chưa được hỗ trợ.")

        public_sections = [
            PDFSection(s["id"], s["title"], s["start_page"], s["end_page"], s["chunk_count"])
            for s in sections if s["chunk_count"]
        ]
        return ExtractedPDF(doc.page_count, chunks, public_sections)
    finally:
        doc.close()


def _extract_page_lines(page: fitz.Page, page_number: int) -> list[_Line]:
    """Gộp các span thành dòng, giữ cỡ chữ, độ đậm và tọa độ để phân loại bố cục."""
    result: list[_Line] = []
    raw = page.get_text("dict", sort=False)
    for block in raw.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            spans = [span for span in line.get("spans", []) if span.get("text", "").strip()]
            text = re.sub(r"\s+", " ", "".join(span["text"] for span in spans)).strip()
            if not text:
                continue
            boxes = [span["bbox"] for span in spans]
            bbox = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
            sizes = [float(span.get("size", 0)) for span in spans]
            result.append(_Line(text, page_number, bbox, max(sizes, default=0.0), any(int(s.get("flags", 0)) & _BOLD_FLAG for s in spans)))
    return _reading_order(result, page.rect.width)


def _reading_order(lines: list[_Line], page_width: float) -> list[_Line]:
    """Đọc từng cột từ trên xuống dưới khi có khoảng gutter rõ ràng."""
    if len(lines) < 4:
        return sorted(lines, key=lambda line: (line.bbox[1], line.bbox[0]))
    centers = sorted((line.bbox[0] + line.bbox[2]) / 2 for line in lines if line.bbox[2] - line.bbox[0] < page_width * 0.82)
    gaps = [(centers[i + 1] - centers[i], centers[i], centers[i + 1]) for i in range(len(centers) - 1)]
    if not gaps:
        return sorted(lines, key=lambda line: (line.bbox[1], line.bbox[0]))
    gap, left_edge, right_edge = max(gaps)
    is_two_column = gap > page_width * 0.12 and left_edge < page_width * 0.58 and right_edge > page_width * 0.42
    if not is_two_column:
        return sorted(lines, key=lambda line: (line.bbox[1], line.bbox[0]))
    gutter = (left_edge + right_edge) / 2
    full_width = [line for line in lines if line.bbox[2] - line.bbox[0] >= page_width * 0.72]
    column_lines = [line for line in lines if line not in full_width]
    left = [line for line in column_lines if (line.bbox[0] + line.bbox[2]) / 2 < gutter]
    right = [line for line in column_lines if (line.bbox[0] + line.bbox[2]) / 2 >= gutter]
    # Các dòng tràn hai cột (thường là tiêu đề) được đặt trước cột nếu ở phía trên.
    return sorted(full_width, key=lambda line: line.bbox[1]) + sorted(left, key=lambda line: (line.bbox[1], line.bbox[0])) + sorted(right, key=lambda line: (line.bbox[1], line.bbox[0]))


def _repeated_edge_text(pages: list[list[_Line]], heights: list[float]) -> set[str]:
    occurrences: dict[str, set[int]] = {}
    for index, lines in enumerate(pages):
        height = heights[index]
        for line in lines:
            if line.bbox[1] <= height * 0.09 or line.bbox[3] >= height * 0.91:
                key = _normalize(line.text)
                if len(key) >= 3:
                    occurrences.setdefault(key, set()).add(index)
    threshold = max(3, math.ceil(len(pages) * 0.5))
    return {text for text, page_ids in occurrences.items() if len(page_ids) >= threshold}


def _is_repeated_edge(line: _Line, height: float, repeated: set[str]) -> bool:
    at_edge = line.bbox[1] <= height * 0.09 or line.bbox[3] >= height * 0.91
    return at_edge and _normalize(line.text) in repeated


def _is_contents_page(lines: list[_Line]) -> bool:
    texts = [line.text for line in lines if line.text.strip()]
    if len(texts) < 6:
        return False
    candidates = [text for text in texts if _TOC_LINE.search(text) or (_PAGE_NUMBER.match(text) and len(texts) > 0)]
    leader_count = sum(bool(_TOC_LEADER.search(text)) for text in texts)
    # Trang mục lục thường có nhiều leader; chấp nhận cả PDF dùng khoảng trắng thay leader.
    return leader_count >= 3 and len(candidates) / len(texts) >= 0.35


def _body_font_size(pages: list[list[_Line]]) -> float:
    sizes = [line.font_size for lines in pages for line in lines if len(line.text.split()) >= 5 and line.font_size > 0]
    return statistics.median(sizes) if sizes else 10.0


def _valid_bookmarks(doc: fitz.Document, toc_pages: set[int]) -> list[tuple[int, int, str]]:
    """Chỉ dùng bookmark nếu có nhiều mục hợp lệ và trỏ tới trang không bị loại."""
    try:
        raw = doc.get_toc()
    except Exception:
        return []
    valid: list[tuple[int, int, str]] = []
    for row in raw:
        if len(row) < 3:
            continue
        level, page, title = row[:3]
        title = re.sub(r"\s+", " ", str(title)).strip()
        if not isinstance(page, int) or not 1 <= page <= doc.page_count or page in toc_pages:
            continue
        if not title or len(title) >= 120 or title.endswith(_TITLE_ENDING) or _TOC_LEADER.search(title):
            continue
        valid.append((int(level), page, title))
    # Một bookmark đơn thường chỉ là metadata tên tài liệu, chưa đủ để thay heuristic.
    return valid if len(valid) >= 2 else []


def _build_sections(pages: list[list[_Line]], body_size: float, bookmarks: list[tuple[int, int, str]]) -> list[dict]:
    sections: list[dict] = []
    active: dict | None = None
    bookmark_by_page: dict[int, list[str]] = {}
    for _, page, title in bookmarks:
        bookmark_by_page.setdefault(page, []).append(title)

    for page_number, lines in enumerate(pages, start=1):
        page_bookmarks = bookmark_by_page.get(page_number, [])
        page_fallback_used = False
        for line in lines:
            if bookmarks:
                normalized_line = _normalize(line.text)
                matched_title = next((title for title in page_bookmarks if _normalize(title) in normalized_line), None)
                if matched_title:
                    active = _new_section(sections, matched_title, page_number)
                    page_bookmarks.remove(matched_title)
                elif line is lines[0] and page_bookmarks and not page_fallback_used:
                    # Khi PDF không có text tiêu đề trùng bookmark, dùng bookmark đầu trang.
                    active = _new_section(sections, page_bookmarks.pop(0), page_number)
                    page_fallback_used = True
            is_heading = _looks_like_heading(line, body_size) if not bookmarks else False
            if is_heading:
                active = _new_section(sections, line.text, page_number)
                continue
            if active is None:
                active = _new_section(sections, "Mở đầu", page_number)
            active["pages"].append((page_number, line.text))
            active["end_page"] = page_number
    if not sections:
        return []
    if len(sections) == 1 and sections[0]["title"] == "Mở đầu":
        sections[0]["title"] = "Toàn bộ tài liệu"
    return sections


def _looks_like_heading(line: _Line, body_size: float) -> bool:
    text = line.text.strip()
    if not text or len(text) >= 120 or text.endswith(_TITLE_ENDING) or _TOC_LEADER.search(text):
        return False
    if _PAGE_NUMBER.match(text) or len(text.split()) > 18:
        return False
    # Bỏ câu văn dài mở đầu bằng “Chương”, và các dòng liệt kê dẫn vào dấu hai chấm.
    if text.endswith(":") or (len(text.split()) >= 10 and re.match(r"^(chương|chapter|phần)\b", text, re.I)):
        return False
    title_like = line.font_size > body_size * 1.08 or line.bold
    return title_like and (len(text.split()) <= 14)


def _new_section(sections: list[dict], title: str, page: int) -> dict:
    section = {"id": f"section-{len(sections) + 1}", "title": title[:119], "start_page": page, "end_page": page, "pages": []}
    sections.append(section)
    return section


def _merge_short_sections(sections: list[dict]) -> list[dict]:
    """Gộp section dưới 40 từ vào section liền kề để không tóm tắt phần rỗng."""
    if len(sections) < 2:
        return sections
    index = 0
    while index < len(sections) and len(sections) > 1:
        word_count = sum(len(text.split()) for _, text in _section_page_text(sections[index]))
        if word_count >= 40:
            index += 1
            continue
        if index + 1 < len(sections):
            target = sections[index + 1]
            target["pages"] = sections[index]["pages"] + target["pages"]
            target["start_page"] = min(sections[index]["start_page"], target["start_page"])
            sections.pop(index)
        else:
            previous = sections[index - 1]
            previous["pages"].extend(sections[index]["pages"])
            previous["end_page"] = max(previous["end_page"], sections[index]["end_page"])
            sections.pop(index)
            index = max(0, index - 1)
    # Đánh lại ID sau khi gộp và sửa tham chiếu section ở bước dựng chunks.
    for number, section in enumerate(sections, start=1):
        section["id"] = f"section-{number}"
    return sections


def _section_page_text(section: dict) -> list[tuple[int, str]]:
    """Nối hard-wrap theo trang trước khi chunk; vẫn giữ mốc trang để trích dẫn."""
    grouped: dict[int, list[str]] = {}
    for page, text in section["pages"]:
        grouped.setdefault(page, []).append(text)
    return [(page, _join_lines(lines)) for page, lines in sorted(grouped.items()) if any(line.strip() for line in lines)]


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"[^\w]+", " ", text, flags=re.UNICODE).strip()


def _join_lines(lines: list[str]) -> str:
    # Nối từ bị ngắt do dàn trang (ví dụ “ngôn-\nngữ”) rồi nối các dòng trong đoạn.
    text = " ".join(re.sub(r"\s+", " ", line).strip() for line in lines if line.strip())
    return re.sub(r"(?<=[A-Za-zÀ-ỹ])[-‐]\s+(?=[a-zà-ỹ])", "", text)


def _split_text(text: str, max_chars: int = 900, overlap: int = 120) -> list[str]:
    text = _join_lines([text])
    if len(text) <= max_chars:
        return [text] if text else []
    results: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start + max_chars // 2, end)
            if boundary > start:
                end = boundary
        piece = text[start:end].strip()
        if piece:
            results.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return results
