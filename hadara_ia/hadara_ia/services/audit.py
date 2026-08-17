"""
Journalisation des actions administratives importantes (§15).

Usage :
    from services.audit import log_action
    log_action("user.create", target_type="user", target_id=new_user.id,
               details=f"Création de {new_user.email} ({new_user.role})")
"""

from flask import session

from models import AuditLog, db


def log_action(action: str, target_type: str = "", target_id="", details: str = "") -> None:
    entry = AuditLog(
        actor_name=session.get("name", "système"),
        actor_role=session.get("role", ""),
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else "",
        details=details,
    )
    db.session.add(entry)
    db.session.commit()
