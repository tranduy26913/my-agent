"""LocalClient.complete_json: bóc JSON từ phản hồi kiểu OpenAI của model local (không cần LocalAI chạy)."""

import httpx

from app.llm.local import LocalClient


def client_replying(content: str) -> LocalClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 7},
        })

    c = LocalClient(base_url="http://x/v1", model="qwen3-4b")
    c._http = httpx.Client(transport=httpx.MockTransport(handler))
    return c


def test_bo_think_va_rao_code_va_tinh_usage():
    out, usage = client_replying('<think>nghĩ</think>```json\n{"a": "b"}\n```').complete_json(
        system="s", prompt="p", schema={})
    assert out == {"a": "b"} and (usage.input_tokens, usage.output_tokens) == (12, 7)


def test_ky_tu_xuong_dong_tho_trong_chuoi_khong_lam_hong_ca_cau_tra_loi():
    # Model chép câu trích có xuống dòng thật bên trong chuỗi JSON: json.loads mặc định báo "Invalid control character"
    raw = '{"bang_chung": "Em hỏi \\"phép năm ngoái\\nđến khi nào\\"", "loai": "x"}'.replace("\\n", "\n")
    out, _ = client_replying(raw).complete_json(system="s", prompt="p", schema={})
    assert out["loai"] == "x" and "phép năm ngoái" in out["bang_chung"]
