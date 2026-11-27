"""Cấu hình erp-mcp. Đọc từ biến môi trường tiền tố ERP_ hoặc erp-mcp/.env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]  # thư mục repo


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="ERP_", extra="ignore")

    # DB riêng của hệ thống doanh nghiệp, KHÔNG dùng chung database `agent` của backend.
    # Postgres: postgresql+psycopg://erp:<mật khẩu>@localhost:5433/cta_erp (cùng container agent-db, khác database
    # và khác user). Mặc định SQLite để chạy được khi Docker tắt.
    database_url: str = f"sqlite:///{(Path(__file__).resolve().parents[1] / 'cta_erp.sqlite').as_posix()}"

    # Danh bạ nhân sự gốc: ERP giả lập nạp từ đây (cùng email với tài khoản Zitadel).
    hr_csv_dir: Path = ROOT / "data" / "hr"

    host: str = "127.0.0.1"
    port: int = 8101

    # Xác thực giống knowledge-mcp: access token Zitadel của người đang chat.
    oidc_issuer: str = ""
    oidc_project_id: str = ""
    oidc_internal_url: str = ""
    oidc_host_header: str = ""

    # CHỈ DÙNG KHI DEV: "token1=email1,token2=email2". Chỉ có tác dụng khi env = "dev".
    # Dùng để thử từng persona bằng MCP Inspector khi chưa đăng nhập Zitadel.
    env: str = "prod"
    dev_tokens: str = ""

    # ADR-011: nơi ghi span (bảng trace_spans của backend), vd postgresql+psycopg://agent:agent@127.0.0.1:5433/agent.
    # Rỗng = không ghi span; trace_id vẫn có trong audit_logs của ERP.
    trace_database_url: str = ""

    # Cắt bớt danh sách dài trả cho model chat (model nhỏ, ngữ cảnh ngắn).
    max_rows: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
