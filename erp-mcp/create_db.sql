-- Tạo database riêng cho ERP giả lập trong container agent-db (chạy bằng tài khoản quản trị Postgres):
--   docker exec -i agent-db psql -U agent -d agent -v pw="'<mật khẩu>'" < erp-mcp/create_db.sql
-- Sau đó đặt ERP_DATABASE_URL=postgresql+psycopg://erp:<mật khẩu>@localhost:5433/cta_erp và chạy
--   .\.venv\Scripts\python -m erp_mcp.seed
CREATE ROLE erp LOGIN PASSWORD :pw NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE cta_erp OWNER erp;
-- Chặn mọi role khác kết nối vào database của ERP (backend vẫn là superuser: xem docs/14 mục 6).
REVOKE CONNECT ON DATABASE cta_erp FROM PUBLIC;
GRANT CONNECT ON DATABASE cta_erp TO erp;
