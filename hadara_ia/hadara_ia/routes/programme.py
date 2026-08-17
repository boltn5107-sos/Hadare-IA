from flask import Blueprint, jsonify, render_template, request

from models import Event, ROLE_ADMIN, db
from services.audit import log_action
from services.permissions import require_role

programme_bp = Blueprint("programme", __name__)


@programme_bp.route("/programme")
def programme_page():
    dates = sorted({e.date for e in Event.query.all()})
    return render_template("programme.html", dates=dates)


@programme_bp.route("/api/evenements")
def api_evenements():
    date = request.args.get("date")
    query = Event.query
    if date:
        query = query.filter_by(date=date)
    evenements = query.order_by(Event.date, Event.time).all()
    return jsonify([e.to_dict() for e in evenements])


@programme_bp.route("/api/evenements", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_creer_evenement():
    data = request.get_json(silent=True) or {}
    required = ("title", "date", "time")
    if not all(data.get(f) for f in required):
        return jsonify({"error": "Champs requis manquants."}), 400

    event = Event(
        title=data["title"],
        date=data["date"],
        time=data["time"],
        location_name=data.get("location_name", ""),
        description=data.get("description", ""),
    )
    db.session.add(event)
    db.session.commit()
    log_action("event.create", "event", event.id, event.title)
    return jsonify(event.to_dict()), 201


@programme_bp.route("/api/evenements/<int:event_id>", methods=["DELETE"])
@require_role(ROLE_ADMIN)
def api_supprimer_evenement(event_id):
    event = Event.query.get_or_404(event_id)
    title = event.title
    db.session.delete(event)
    db.session.commit()
    log_action("event.delete", "event", event_id, title)
    return jsonify({"deleted": True})
