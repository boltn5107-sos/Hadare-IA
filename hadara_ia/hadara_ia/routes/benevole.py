from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for

from models import (
    Alert,
    AssistanceRequest,
    Incident,
    ROLE_VOLUNTEER,
    Volunteer,
    db,
)
from services.geo import estimate_walking_minutes, haversine_km
from services.permissions import require_role

benevole_bp = Blueprint("benevole", __name__)


def _current_volunteer():
    return Volunteer.query.filter_by(user_id=session.get("user_id")).first()


# ============================================================================
# Pages
# ============================================================================

@benevole_bp.route("/benevole")
@require_role(ROLE_VOLUNTEER)
def espace():
    return render_template("benevole.html")


@benevole_bp.route("/benevole/historique")
@require_role(ROLE_VOLUNTEER)
def historique_page():
    return render_template("benevole_historique.html")


# ============================================================================
# Profil / disponibilité
# ============================================================================

@benevole_bp.route("/api/benevole/profil")
@require_role(ROLE_VOLUNTEER)
def api_profil():
    volunteer = _current_volunteer()
    if not volunteer:
        volunteer = Volunteer(user_id=session["user_id"], status="disponible")
        db.session.add(volunteer)
        db.session.commit()
    return jsonify(volunteer.to_dict())


@benevole_bp.route("/api/benevole/profil", methods=["PATCH"])
@require_role(ROLE_VOLUNTEER)
def api_update_profil():
    volunteer = _current_volunteer()
    if not volunteer:
        return jsonify({"error": "Profil bénévole introuvable."}), 404

    data = request.get_json(silent=True) or {}

    if "status" in data:
        if data["status"] not in ("disponible", "indisponible"):
            return jsonify({"error": "Statut invalide."}), 400
        # On ne permet pas de se marquer "disponible" en écrasant une
        # mission en cours ; en_mission est géré automatiquement par le flux.
        if volunteer.status != "en_mission":
            volunteer.status = data["status"]
    if "zone" in data:
        volunteer.zone = data["zone"]
    if "phone" in data:
        volunteer.phone = data["phone"]
    if "latitude" in data and "longitude" in data:
        volunteer.latitude = data["latitude"]
        volunteer.longitude = data["longitude"]

    db.session.commit()
    return jsonify(volunteer.to_dict())


# ============================================================================
# Missions : réception, acceptation, refus, suivi de statut
# ============================================================================

@benevole_bp.route("/api/benevole/missions")
@require_role(ROLE_VOLUNTEER)
def api_missions():
    volunteer = _current_volunteer()

    # Missions proposées par l'affectation intelligente / l'admin, pas
    # encore acceptées : ce sont les demandes EN_ATTENTE déjà affectées
    # à CE bénévole (proposition), plus les demandes globales sans
    # affectation (pool ouvert, au cas où un bénévole veut se porter volontaire).
    proposees = AssistanceRequest.query.filter_by(status="EN_ATTENTE").filter(
        (AssistanceRequest.volunteer_id == (volunteer.id if volunteer else None))
        | (AssistanceRequest.volunteer_id.is_(None))
    ).all()

    mes_missions = []
    if volunteer:
        mes_missions = (
            AssistanceRequest.query.filter_by(volunteer_id=volunteer.id)
            .filter(AssistanceRequest.status.in_(["ACCEPTEE", "EN_ROUTE", "EN_INTERVENTION"]))
            .all()
        )

    def enrich(d):
        payload = d.to_dict()
        # Coordonnées du bénévole transmises pour que le tracé d'itinéraire
        # soit calculé et affiché DIRECTEMENT sur la carte côté client
        # (aucun lien externe généré côté serveur).
        if volunteer:
            payload["volunteer_latitude"] = volunteer.latitude
            payload["volunteer_longitude"] = volunteer.longitude
        if volunteer and volunteer.latitude is not None and d.latitude is not None:
            payload["distance_km"] = haversine_km(
                volunteer.latitude, volunteer.longitude, d.latitude, d.longitude
            )
            payload["eta_minutes"] = estimate_walking_minutes(payload["distance_km"])
        return payload

    return jsonify(
        {
            "proposees": [enrich(d) for d in proposees],
            "mes_missions": [enrich(d) for d in mes_missions],
        }
    )


@benevole_bp.route("/api/benevole/missions/<int:demande_id>/accepter", methods=["POST"])
@require_role(ROLE_VOLUNTEER)
def api_accepter(demande_id):
    volunteer = _current_volunteer()
    if not volunteer:
        volunteer = Volunteer(user_id=session["user_id"], status="disponible")
        db.session.add(volunteer)
        db.session.flush()

    demande = AssistanceRequest.query.get_or_404(demande_id)

    if demande.status != "EN_ATTENTE":
        return jsonify({"error": "Cette demande n'est plus disponible."}), 400

    if demande.latitude is not None and volunteer.latitude is not None:
        demande.distance_km = haversine_km(
            demande.latitude, demande.longitude, volunteer.latitude, volunteer.longitude
        )

    demande.volunteer_id = volunteer.id
    demande.status = "ACCEPTEE"
    volunteer.status = "en_mission"
    db.session.commit()
    return jsonify(demande.to_dict())


@benevole_bp.route("/api/benevole/missions/<int:demande_id>/refuser", methods=["POST"])
@require_role(ROLE_VOLUNTEER)
def api_refuser(demande_id):
    """Le bénévole refuse une mission qui lui était proposée : elle
    redevient disponible pour affectation (à un autre bénévole)."""
    demande = AssistanceRequest.query.get_or_404(demande_id)
    volunteer = _current_volunteer()

    if demande.volunteer_id and volunteer and demande.volunteer_id == volunteer.id:
        demande.volunteer_id = None
        demande.distance_km = None
        db.session.commit()

    return jsonify(demande.to_dict())


@benevole_bp.route("/api/benevole/missions/<int:demande_id>/statut", methods=["POST"])
@require_role(ROLE_VOLUNTEER)
def api_changer_statut(demande_id):
    data = request.get_json(silent=True) or {}
    nouveau_statut = data.get("status")

    if nouveau_statut not in ("EN_ROUTE", "EN_INTERVENTION", "RESOLUE"):
        return jsonify({"error": "Statut invalide."}), 400

    demande = AssistanceRequest.query.get_or_404(demande_id)
    demande.status = nouveau_statut

    if nouveau_statut == "RESOLUE":
        from datetime import datetime
        demande.closed_at = datetime.utcnow()
        demande.closure_note = data.get("note", "")
        if demande.volunteer:
            demande.volunteer.status = "disponible"

    db.session.commit()
    return jsonify(demande.to_dict())


@benevole_bp.route("/api/benevole/missions/<int:demande_id>/incident", methods=["POST"])
@require_role(ROLE_VOLUNTEER)
def api_signaler_incident(demande_id):
    volunteer = _current_volunteer()
    demande = AssistanceRequest.query.get_or_404(demande_id)
    data = request.get_json(silent=True) or {}

    description = (data.get("description") or "").strip()
    if not description:
        return jsonify({"error": "Merci de décrire le problème rencontré."}), 400

    incident = Incident(
        request_id=demande.id,
        volunteer_id=volunteer.id if volunteer else None,
        description=description,
    )
    db.session.add(incident)
    db.session.commit()
    return jsonify(incident.to_dict()), 201


# ============================================================================
# Historique des missions
# ============================================================================

@benevole_bp.route("/api/benevole/historique")
@require_role(ROLE_VOLUNTEER)
def api_historique():
    volunteer = _current_volunteer()
    if not volunteer:
        return jsonify([])

    missions = (
        AssistanceRequest.query.filter_by(volunteer_id=volunteer.id)
        .filter(AssistanceRequest.status.in_(["RESOLUE", "ANNULEE"]))
        .order_by(AssistanceRequest.updated_at.desc())
        .all()
    )
    return jsonify([m.to_dict() for m in missions])


# ============================================================================
# Alertes (lecture)
# ============================================================================

@benevole_bp.route("/api/benevole/alertes")
@require_role(ROLE_VOLUNTEER)
def api_alertes():
    alerts = Alert.query.filter_by(active=True).order_by(Alert.created_at.desc()).all()
    return jsonify([a.to_dict() for a in alerts])
