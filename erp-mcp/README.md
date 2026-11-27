# erp-mcp

ERP giả lập của Công ty A (CTA), gồm dự án, tài chính, đơn hàng, QA/QC và bộ máy. Chat chỉ đọc được dữ liệu qua MCP này (FastAPI, streamable HTTP, cổng 8101).

Thiết kế, dữ liệu và cách chạy: [docs/14](../docs/14-erp-gia-lap-va-mcp.md). Luật quyền: [ADR-009](../docs/adr/ADR-009-phan-quyen-du-lieu-du-an.md).

```powershell
uv venv .venv; uv pip install --python .venv\Scripts\python.exe -e ".[dev]"
.\.venv\Scripts\python -m erp_mcp.seed
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m erp_mcp.server
```
