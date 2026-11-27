"""Kiểm tệp docx TRƯỚC KHI mở (ADR-007 mục 5). Tệp upload là đầu vào không tin cậy.

Chỉ đọc thư mục trung tâm của zip (kích thước khai báo), không giải nén gì. Python giới hạn việc đọc mỗi mục ở đúng
`file_size` khai báo, nên một tiêu đề khai báo nhỏ mà dữ liệu lớn không làm tràn RAM (chỉ làm tệp hỏng): kiểm khai báo
là đủ để chặn zip bomb. python-docx KHÔNG tự giới hạn gì (đã thử: 200 MB toàn số 0 nén còn ~190 KB).

Loại tệp xác định theo NỘI DUNG, không theo đuôi: tệp đuôi .docx nhưng là mã thực thi bị từ chối; tệp đúng định dạng
nhưng đặt sai đuôi vẫn đọc được. Đuôi chỉ dùng để nói câu thông báo dễ hiểu.
"""

import io
import zipfile

from app.config import settings
from app.docio.model import DocioError

OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # .doc, .xls, .ppt cũ
MB = 1024 * 1024
BIG_ENTRY = MB  # chỉ kiểm tỉ lệ nén với mục lớn hơn mức này sau giải nén: XML nhỏ nén 50 lần là bình thường


def check_docx(
    data: bytes,
    *,
    max_bytes: int | None = None,
    max_unzipped: int | None = None,
    max_entries: int | None = None,
    max_ratio: int | None = None,
) -> zipfile.ZipFile:
    """Trả ZipFile đã mở nếu là docx an toàn, không thì ném DocioError. Tham số mặc định lấy từ cấu hình."""
    max_bytes = max_bytes if max_bytes is not None else int(settings.ocr_max_mb * MB)
    max_unzipped = max_unzipped if max_unzipped is not None else int(settings.docio_max_unzipped_mb * MB)
    max_entries = max_entries if max_entries is not None else settings.docio_max_entries
    max_ratio = max_ratio if max_ratio is not None else settings.docio_max_ratio

    if not data:
        raise DocioError("empty", "Tệp rỗng.")
    if len(data) > max_bytes:
        raise DocioError("too_large", f"Tệp vượt giới hạn {max_bytes / MB:g} MB.")
    if data.startswith(OLE_MAGIC):
        raise DocioError("unsupported_format", "Đây là tệp Word đời cũ (.doc). Hãy mở bằng Word rồi lưu lại thành .docx.")
    if data.lstrip()[:5] == b"{\\rtf":
        raise DocioError("unsupported_format", "Đây là tệp RTF. Hãy mở bằng Word rồi lưu lại thành .docx.")
    if not zipfile.is_zipfile(io.BytesIO(data)):
        raise DocioError("corrupt", "Không phải tệp Word (.docx) hợp lệ.")

    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
        infos = zf.infolist()
    except (zipfile.BadZipFile, ValueError, OSError) as e:
        raise DocioError("corrupt", "Tệp .docx bị hỏng, không mở được.") from e

    if len(infos) > max_entries:
        raise DocioError("zip_bomb", f"Tệp có quá nhiều thành phần ({len(infos)} > {max_entries}).")
    total = 0
    for i in infos:
        total += i.file_size
        if total > max_unzipped:
            raise DocioError("zip_bomb", f"Tệp giải nén ra quá lớn (hơn {max_unzipped / MB:g} MB).")
        if i.file_size > BIG_ENTRY and i.compress_size and i.file_size / i.compress_size > max_ratio:
            raise DocioError("zip_bomb", "Tệp có thành phần nén bất thường (nghi tệp độc hại).")
        if i.flag_bits & 0x1:
            raise DocioError("encrypted", "Tệp được đặt mật khẩu, không đọc được.")

    names = {i.filename for i in infos}
    if "word/document.xml" not in names or "[Content_Types].xml" not in names:
        if "mimetype" in names and zf.read("mimetype").startswith(b"application/vnd.oasis.opendocument"):
            raise DocioError("unsupported_format", "Đây là tệp OpenDocument (.odt). Hãy lưu lại thành .docx.")
        kind = "Excel" if any(n.startswith("xl/") for n in names) else "PowerPoint" if any(
            n.startswith("ppt/") for n in names) else None
        raise DocioError("unsupported_format", f"Đây là tệp {kind}, không phải Word." if kind
                         else "Không phải tệp Word (.docx) hợp lệ.")
    if any(n.lower().endswith("vbaproject.bin") for n in names):
        raise DocioError("macro", "Tệp có chứa macro (VBA). Vì an toàn, hệ thống không đọc tệp loại này.")
    return zf
