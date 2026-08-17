"""
Contrôle d'accès par rôle (RBAC) — cf. §15 Sécurité minimale.

Usage :
    from services.permissions import require_role
    from models import ROLE_ADMIN

    @admin_bp.route("/api/admin/users")
    @require_role(ROLE_ADMIN)
    def api_users():
        ...
"""

from functools import wraps

from flask import jsonify, redirect, request, session, url_for

from models import ROLE_ADMIN


def current_role():
    return session.get("role")


def require_role(*allowed_roles):
    """
    Restreint une route aux rôles listés. Comportement :
    - requête API (Accept: application/json ou chemin /api/...) -> 403 JSON
    - requête page -> redirection vers la page de connexion
    """

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            role = current_role()
            if role not in allowed_roles:
                is_api = request.path.startswith("/api/") or request.is_json
                if is_api:
                    return jsonify({"error": "Accès refusé pour ce rôle."}), 403
                return redirect(url_for("auth.login"))
            return view_func(*args, **kwargs)

        return wrapped

    return decorator


def is_admin() -> bool:
    return current_role() == ROLE_ADMIN
