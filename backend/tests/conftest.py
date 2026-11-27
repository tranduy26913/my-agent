"""Cấu hình dùng chung cho mọi test.

Test không được phụ thuộc backend/.env của người chạy: máy demo đặt OCR_ENGINE=paddleocr_vl kèm server OCR và
engine dự phòng, nhưng test cần engine giả và hành vi "engine tắt thì 503" mặc định.
"""

import pytest

from app import tracing
from app.config import settings


@pytest.fixture(scope="session", autouse=True)
def _trace_schema_va_sink():
    """ADR-011: bảng audit_logs/usage_logs của DB thật cần cột trace_id trước khi test ghi vào. Backend
    tự migrate khi khởi động, còn test thì không khởi động backend. Span trong test vào ListSpanSink."""
    from sqlalchemy import create_engine

    engine = create_engine(settings.database_url.replace("@localhost:", "@127.0.0.1:"),
                           connect_args={"connect_timeout": 3})
    try:
        tracing.migrate(engine)
    except Exception:  # noqa: BLE001 - DB tắt: các test cần DB tự skip
        pass
    finally:
        engine.dispose()
    tracing.set_sink(tracing.ListSpanSink())
    yield
    tracing.set_sink(None)


@pytest.fixture(autouse=True)
def _ocr_settings_khong_phu_thuoc_env(monkeypatch):
    monkeypatch.setattr(settings, "ocr_engine", "tesseract")
    monkeypatch.setattr(settings, "ocr_fallback_engine", "")
    monkeypatch.setattr(settings, "ocr_paddlevl_url", "")
    monkeypatch.setattr(settings, "ocr_sglang_url", "")
