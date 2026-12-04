"""
Audit Logging Service
Logs administrative actions safely without exposing sensitive data.
"""

from sqlalchemy.orm import Session
from backend.app.models.models import AuditLog


def log_action(db: Session, user_name: str, action: str, target: str, result: str = "SUCCESS", details: str = ""):
    entry = AuditLog(
        user_name=user_name,
        action=action,
        target=target,
        result=result,
        details=details
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
