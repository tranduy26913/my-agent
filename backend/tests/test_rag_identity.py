from datetime import date
from types import SimpleNamespace

from sqlalchemy import select, text

from app.db import _upgrade_log_ids
from app.llm.base import Usage
from app.models import AuditLog, UsageLog
from app.observability import month_spend, record_usage
from app.rag.acl import Principal
from app.rag.answer import AskResult, _audit
from tests.kb_testkit import _kb_db  # noqa: F401


def test_employee_and_api_user_with_same_id_are_accounted_separately(kb_db):
    user = SimpleNamespace(id=1999999998, department="IT")
    principal = Principal("hr@example.test", "HR", employee_id=user.id)
    usage = Usage(input_tokens=2500)
    result = AskResult("OK", True, model="claude-sonnet-5-5", usage=usage)
    api_cost = record_usage(kb_db, user, result.model, usage)
    _audit(kb_db, principal, "Policy?", date.today(), result)

    audit = kb_db.scalars(select(AuditLog).where(AuditLog.employee_id == user.id)).one()
    cost = kb_db.scalars(select(UsageLog).where(UsageLog.employee_id == user.id)).one()
    assert audit.user_id is None and cost.user_id is None
    assert cost.cost_usd == api_cost and month_spend(kb_db, user.id) == api_cost


def test_upgrade_preserves_legacy_identity_namespaces(kb_db):
    conn = kb_db.connection()
    conn.execute(text("CREATE TEMP TABLE audit_logs (event text, user_id integer) ON COMMIT DROP"))
    conn.execute(text("CREATE TEMP TABLE usage_logs (purpose text, user_id integer NOT NULL) ON COMMIT DROP"))
    conn.execute(text("INSERT INTO audit_logs VALUES ('rag_error', 7), ('kb_upload', 7)"))
    conn.execute(text("INSERT INTO usage_logs VALUES ('rag', 7), ('ocr', 7)"))
    _upgrade_log_ids(conn)
    _upgrade_log_ids(conn)
    assert conn.execute(text("SELECT user_id, employee_id FROM audit_logs ORDER BY event")).all() == [
        (7, None), (None, 7),
    ]
    assert conn.execute(text("SELECT user_id, employee_id FROM usage_logs ORDER BY purpose")).all() == [
        (7, None), (None, 7),
    ]
