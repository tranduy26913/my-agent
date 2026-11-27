"""Ứng dụng FastAPI của backend. Chạy:

    uvicorn app.main:app --port 8000

Cổng 8000 theo docs/06-ke-hoach-zitadel.md (BFF của portal chuyển tiếp tới FastAPI :8000).
Không bật CORS: portal gọi qua proxy phía server (BFF), trình duyệt không gọi thẳng vào đây.

File này DÙNG CHUNG: /api/kb, /api/ocr, /api/me... đều đăng ký router ở `create_app()`.
Mỗi router là một file trong app/api/, chỉ nhận request rồi gọi tầng nghiệp vụ (ADR-004).
"""

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import tracing
from app.api import (
    admin,
    admin_users,
    ask,
    compare,
    health,
    hr,
    kb,
    library,
    me,
    ocr,
    prompts,
    stt,
    text2sql,
    triage,
)
from app.compare import service as compare_service
from app.ocr import jobs
from app.prompts import service as prompt_service
from app.stt import jobs as stt_jobs

log = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Chạy nền: DB tắt/chậm không được chặn API khởi động (/readyz sẽ báo 503 đúng tình trạng).
    threading.Thread(target=jobs.startup, name="ocr-startup", daemon=True).start()
    threading.Thread(target=stt_jobs.startup, name="stt-startup", daemon=True).start()
    threading.Thread(target=prompt_service.startup, name="prompts-startup", daemon=True).start()
    threading.Thread(target=compare_service.startup, name="compare-startup", daemon=True).start()
    threading.Thread(target=tracing.startup, name="trace-startup", daemon=True).start()
    yield
    tracing.shutdown()


def create_app() -> FastAPI:
    app = FastAPI(title="CTA Agent Platform API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(tracing.TraceMiddleware)  # ADR-011: mỗi request một span gốc http.request
    app.include_router(health.router)
    app.include_router(ocr.router, prefix="/api/ocr")
    app.include_router(stt.router, prefix="/api/stt")
    app.include_router(kb.router, prefix="/api/kb")
    app.include_router(ask.router, prefix="/api/kb")
    app.include_router(library.router, prefix="/api/kb")
    # ^ /api/kb/ask và /api/kb/library dành cho mọi nhân viên, khác phần còn lại của /api/kb (chỉ admin)
    app.include_router(me.router, prefix="/api/me")
    app.include_router(hr.router, prefix="/api/hr")
    app.include_router(prompts.router, prefix="/api/prompts")
    app.include_router(text2sql.router, prefix="/api/data")
    app.include_router(triage.router, prefix="/api/triage")
    app.include_router(compare.router, prefix="/api/compare")
    app.include_router(admin.router, prefix="/api/admin")
    app.include_router(admin_users.router, prefix="/api/admin")
    # Router nghiệp vụ khác thêm ở đây, mỗi cái một dòng.
    return app


app = create_app()
