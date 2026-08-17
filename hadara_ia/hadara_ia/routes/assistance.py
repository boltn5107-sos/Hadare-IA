from flask import Blueprint, jsonify, render_template, request, session

from models import AssistanceRequest, db
from services.assignment import auto_assign

assistance_bp = Blueprint("assistance", __name__)

REQUEST_TYPES = [
    {"key": "medical", "label": "Besoin médical"},
    {"key": "orientation", "label": "Orientation / lieu"},
    {"key": "perte", "label": "Personne perdue / égarée"},
    {"key": "securite", "label": "Sécurité"},
    {"key": "autre", "label": "Autre"},
]

PRIORITIES = ["basse", "normale", "haute", "urgente"]


@assistance_bp.route("/assistance")
def assistance_page():
    return render_template("assistance.html", request_types=REQUEST_TYPES, priorities=PRIORITIES)


@assistance_bp.route("/api/assistance", methods=["POST"])
def api_creer_demande():
    data = request.get_json(silent=True) or {}

    if not data.get("type") or not data.get("description"):
        return jsonify({"error": "Le type et la description sont requis."}), 400

    demande = AssistanceRequest(
        requester_id=session.get("user_id"),
        requester_name=session.get("name", "Pèlerin anonyme"),
        type=data["type"],
        description=data["description"],
        location_text=data.get("location_text", ""),
        latitude=data.get("latitude"),
        longitude=data.get("longitude"),
        priority=data.get("priority", "normale"),
        status="EN_ATTENTE",
    )
    db.session.add(demande)
    db.session.flush()

    # Affectation intelligente : propose automatiquement le bénévole
    # disponible le plus proche si la position du demandeur est connue.
    # Le statut reste EN_ATTENTE tant que le bénévole n'a pas accepté ;
    # l'administrateur peut modifier cette proposition à tout moment.
    if demande.latitude is not None and demande.longitude is not None:
        auto_assign(demande)

    db.session.commit()
    return jsonify(demande.to_dict()), 201


@assistance_bp.route("/api/assistance/<int:demande_id>")
def api_suivre_demande(demande_id):
    demande = AssistanceRequest.query.get_or_404(demande_id)
    return jsonify(demande.to_dict())
