from flask import Blueprint, jsonify, render_template, session

from models import Alert, Event, Location, ROLE_DAHIRA_MANAGER, User
from services.permissions import require_role

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def accueil():
    lieux_a_la_une = Location.query.limit(4).all()
    prochain_evenement = Event.query.order_by(Event.date, Event.time).first()
    return render_template(
        "accueil.html",
        lieux_a_la_une=lieux_a_la_une,
        prochain_evenement=prochain_evenement,
    )


@main_bp.route("/api/alertes")
def api_alertes_publiques():
    """Alertes actives visibles par tous (pèlerins inclus) — bandeau global."""
    alerts = Alert.query.filter_by(active=True).order_by(Alert.created_at.desc()).limit(5).all()
    return jsonify([a.to_dict() for a in alerts])


@main_bp.route("/ma-dahira")
@require_role(ROLE_DAHIRA_MANAGER)
def ma_dahira():
    """Vue en lecture seule pour un responsable de dahira (ROLE_DAHIRA_MANAGER)."""
    user = User.query.get(session.get("user_id"))
    dahira = user.dahira if user else None
    return render_template("dahira_manager.html", dahira=dahira)
