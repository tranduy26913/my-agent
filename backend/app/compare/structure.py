"""Dựng Điều của một văn bản ĐÃ NẠP VÀO KHO từ bảng `chunks` (docs/09 mục 5, bước 3).

`Unit`, `normalize_text`, `build_units` nằm ở `app/docio/structure.py` (ADR-007 mục 8) và dùng chung với văn bản upload
(`docio.structure.parse_blocks`). File này chỉ giữ phần biết dạng chunk của kho: nguồn là bảng `chunks`, không phải tệp
gốc (tệp có thể đã bị xoá, còn chunk luôn có và mang sẵn đường dẫn heading `section`: "Chương II > Điều 3. Số ngày...").
Mỗi chunk bắt đầu bằng một dòng tiền tố ngữ cảnh "[CTA-QC-003 · tiêu đề · số hiệu ... · section]" (kb_ingest.context_header):
dòng đó chỉ để embed, phải bỏ đi; chunk liền nhau của một Điều dài còn có phần gối đầu cần loại khi nối lại.
"""

from app.docio.structure import MO_DAU, Unit, build_units, norm_title, normalize_text

__all__ = ["MO_DAU", "Unit", "norm_title", "normalize_text", "parse_units"]

MAX_OVERLAP = 300  # chunk_markdown cắt câu dài với phần gối 150 ký tự: loại phần lặp khi nối lại


def _strip_header(content: str, doc_id: str) -> str:
    first, sep, rest = content.partition("\n")
    if sep and first.startswith(f"[{doc_id}") and first.rstrip().endswith("]"):
        return rest
    return content


def _join(pieces: list[str]) -> str:
    """Nối các chunk liên tiếp cùng section; bỏ phần gối đầu của chunk sau nếu trùng đuôi chunk trước."""
    out = ""
    for p in pieces:
        if not out:
            out = p
            continue
        k = min(len(out), len(p), MAX_OVERLAP)
        while k >= 20 and not out.endswith(p[:k]):
            k -= 1
        out = out + (p[k:] if k >= 20 else "\n\n" + p)
    return out


def parse_units(rows: list[tuple[str, str]], doc_id: str = "") -> list[Unit]:
    """rows = [(section, content)] theo thứ tự chunk. Trả các đơn vị theo thứ tự xuất hiện."""
    groups: list[tuple[str, list[str]]] = []  # (section, các chunk), gom chunk liên tiếp cùng section
    for section, content in rows:
        body = _strip_header(content, doc_id) if doc_id else content
        if groups and groups[-1][0] == section:
            groups[-1][1].append(body)
        else:
            groups.append((section, [body]))
    return build_units([(section, _join(pieces)) for section, pieces in groups])
