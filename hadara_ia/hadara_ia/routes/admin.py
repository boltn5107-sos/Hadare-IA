"""
Routes administrateur — Hadara IA.

Couvre : gestion des utilisateurs/rôles, des dahiras, des lieux, du
programme, des demandes d'assistance (priorité/affectation/suivi/
clôture), le dashboard statistique, la carte de supervision, les
alertes, la gestion documentaire du RAG et le journal d'audit.

Toutes les routes sont protégées par @require_role(ROLE_ADMIN).
Les responsables de dahira (ROLE_DAHIRA_MANAGER) ont un accès limité
en lecture à leur propre dahira via routes/dahira_manager.py (non
inclus ici pour rester focalisé sur le périmètre admin).
"""

import os
from datetime import datetime

from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for
from werkzeug.utils import secure_filename

from models import (
    Alert,
    AssistanceRequest,
    AuditLog,
    Dahira,
    DocumentSource,
    Event,
    Incident,
    Location,
    ROLE_ADMIN,
    ROLE_DAHIRA_MANAGER,
    ROLE_LABELS_FR,
    ROLE_PILGRIM,
    ROLE_VOLUNTEER,
    User,
    Volunteer,
    db,
)
from services.assignment import find_nearby_volunteers
from services.audit import log_action
from services.geo import haversine_km
from services.permissions import require_role

admin_bp = Blueprint("admin", __name__)

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "documents", "uploaded")
ALLOWED_DOC_EXTENSIONS = {".pdf", ".txt", ".md", ".markdown", ".html", ".htm"}


# ============================================================================
# Page shell (les données sont chargées en JS via les API ci-dessous)
# ============================================================================

@admin_bp.route("/dashboard")
@require_role(ROLE_ADMIN)
def dashboard():
    return render_template("admin/dashboard.html")


@admin_bp.route("/dashboard/utilisateurs")
@require_role(ROLE_ADMIN)
def users_page():
    return render_template("admin/users.html", roles=ROLE_LABELS_FR)


@admin_bp.route("/dashboard/dahiras")
@require_role(ROLE_ADMIN)
def dahiras_page():
    return render_template("admin/dahiras.html")


@admin_bp.route("/dashboard/lieux")
@require_role(ROLE_ADMIN)
def locations_page():
    return render_template("admin/locations.html")


@admin_bp.route("/dashboard/programme")
@require_role(ROLE_ADMIN)
def events_page():
    return render_template("admin/events.html")


@admin_bp.route("/dashboard/demandes")
@require_role(ROLE_ADMIN)
def requests_page():
    return render_template("admin/requests.html")


@admin_bp.route("/dashboard/supervision")
@require_role(ROLE_ADMIN)
def supervision_page():
    return render_template("admin/supervision.html")


@admin_bp.route("/dashboard/alertes")
@require_role(ROLE_ADMIN)
def alerts_page():
    return render_template("admin/alerts.html")


@admin_bp.route("/dashboard/documents")
@require_role(ROLE_ADMIN)
def documents_page():
    return render_template("admin/documents.html")


@admin_bp.route("/dashboard/journal")
@require_role(ROLE_ADMIN)
def audit_page():
    return render_template("admin/audit.html")


# ============================================================================
# Dashboard : statistiques
# ============================================================================

@admin_bp.route("/api/admin/stats")
@require_role(ROLE_ADMIN)
def api_stats():
    pelerins_actifs = User.query.filter_by(role=ROLE_PILGRIM, active=True).count()
    benevoles_actifs = Volunteer.query.filter(Volunteer.status != "indisponible").count()
    benevoles_disponibles = Volunteer.query.filter_by(status="disponible").count()
    demandes_en_attente = AssistanceRequest.query.filter_by(status="EN_ATTENTE").count()
    demandes_en_cours = AssistanceRequest.query.filter(
        AssistanceRequest.status.in_(["ACCEPTEE", "EN_ROUTE", "EN_INTERVENTION"])
    ).count()
    demandes_resolues = AssistanceRequest.query.filter_by(status="RESOLUE").count()
    dahiras_enregistrees = Dahira.query.count()

    dernieres_demandes = (
        AssistanceRequest.query.order_by(AssistanceRequest.created_at.desc()).limit(8).all()
    )

    repartition_types = {}
    repartition_zones = {}
    for demande in AssistanceRequest.query.all():
        repartition_types[demande.type] = repartition_types.get(demande.type, 0) + 1
        zone = (demande.location_text or "Zone non précisée").strip() or "Zone non précisée"
        repartition_zones[zone] = repartition_zones.get(zone, 0) + 1

    # "Zones actives" : on retient les 5 zones les plus citées dans les demandes
    zones_actives = sorted(repartition_zones.items(), key=lambda x: x[1], reverse=True)[:5]

    return jsonify(
        {
            "indicateurs": {
                "pelerins_actifs": pelerins_actifs,
                "benevoles_actifs": benevoles_actifs,
                "benevoles_disponibles": benevoles_disponibles,
                "demandes_en_attente": demandes_en_attente,
                "demandes_en_cours": demandes_en_cours,
                "demandes_resolues": demandes_resolues,
                "dahiras_enregistrees": dahiras_enregistrees,
            },
            "dernieres_demandes": [d.to_dict() for d in dernieres_demandes],
            "repartition_types": repartition_types,
            "zones_actives": [{"zone": z, "count": c} for z, c in zones_actives],
        }
    )


# ============================================================================
# Carte de supervision : demandes actives + bénévoles disponibles
# ============================================================================

@admin_bp.route("/api/admin/supervision")
@require_role(ROLE_ADMIN)
def api_supervision():
    demandes = AssistanceRequest.query.filter(
        AssistanceRequest.status.in_(["EN_ATTENTE", "ACCEPTEE", "EN_ROUTE", "EN_INTERVENTION"])
    ).all()
    volunteers = Volunteer.query.all()

    return jsonify(
        {
            "demandes": [d.to_dict() for d in demandes],
            "benevoles": [v.to_dict() for v in volunteers],
        }
    )


# ============================================================================
# Gestion des utilisateurs et des rôles
# ============================================================================

@admin_bp.route("/api/admin/users")
@require_role(ROLE_ADMIN)
def api_list_users():
    users = User.query.order_by(User.created_at.desc()).all()
    return jsonify([u.to_dict() for u in users])


@admin_bp.route("/api/admin/users", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_create_user():
    data = request.get_json(silent=True) or {}
    required = ("name", "email", "password", "role")
    if not all(data.get(f) for f in required):
        return jsonify({"error": "Champs requis manquants."}), 400

    if data["role"] not in ROLE_LABELS_FR:
        return jsonify({"error": "Rôle invalide."}), 400

    if User.query.filter_by(email=data["email"].strip().lower()).first():
        return jsonify({"error": "Cet e-mail est déjà utilisé."}), 400

    user = User(
        name=data["name"].strip(),
        email=data["email"].strip().lower(),
        role=data["role"],
        dahira_id=data.get("dahira_id") or None,
    )
    user.set_password(data["password"])
    db.session.add(user)
    db.session.flush()

    # Crée automatiquement le profil bénévole associé
    if user.role == ROLE_VOLUNTEER:
        db.session.add(Volunteer(user_id=user.id, status="disponible", zone=data.get("zone", "")))

    db.session.commit()
    log_action("user.create", "user", user.id, f"Création de {user.email} ({user.role})")
    return jsonify(user.to_dict()), 201


@admin_bp.route("/api/admin/users/<int:user_id>", methods=["PATCH"])
@require_role(ROLE_ADMIN)
def api_update_user(user_id):
    user = User.query.get_or_404(user_id)
    data = request.get_json(silent=True) or {}

    if "name" in data:
        user.name = data["name"].strip()
    if "role" in data:
        if data["role"] not in ROLE_LABELS_FR:
            return jsonify({"error": "Rôle invalide."}), 400
        old_role = user.role
        user.role = data["role"]
        if old_role != ROLE_VOLUNTEER and user.role == ROLE_VOLUNTEER and not user.volunteer_profile:
            db.session.add(Volunteer(user_id=user.id, status="disponible"))
    if "active" in data:
        user.active = bool(data["active"])
    if "dahira_id" in data:
        user.dahira_id = data["dahira_id"] or None
    if data.get("password"):
        user.set_password(data["password"])

    db.session.commit()
    log_action("user.update", "user", user.id, f"Mise à jour de {user.email}")
    return jsonify(user.to_dict())


@admin_bp.route("/api/admin/users/<int:user_id>", methods=["DELETE"])
@require_role(ROLE_ADMIN)
def api_delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == session.get("user_id"):
        return jsonify({"error": "Impossible de supprimer son propre compte."}), 400

    email = user.email
    db.session.delete(user)
    db.session.commit()
    log_action("user.delete", "user", user_id, f"Suppression de {email}")
    return jsonify({"deleted": True})


# ============================================================================
# Gestion des dahiras
# ============================================================================

@admin_bp.route("/api/admin/dahiras")
@require_role(ROLE_ADMIN)
def api_list_dahiras():
    dahiras = Dahira.query.order_by(Dahira.name).all()
    return jsonify([d.to_dict() for d in dahiras])


@admin_bp.route("/api/admin/dahiras", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_create_dahira():
    data = request.get_json(silent=True) or {}
    if not data.get("name"):
        return jsonify({"error": "Le nom est requis."}), 400

    dahira = Dahira(
        name=data["name"].strip(),
        description=data.get("description", ""),
        location_name=data.get("location_name", ""),
        contact_name=data.get("contact_name", ""),
        contact_phone=data.get("contact_phone", ""),
    )
    db.session.add(dahira)
    db.session.commit()
    log_action("dahira.create", "dahira", dahira.id, dahira.name)
    return jsonify(dahira.to_dict()), 201


@admin_bp.route("/api/admin/dahiras/<int:dahira_id>", methods=["PATCH"])
@require_role(ROLE_ADMIN)
def api_update_dahira(dahira_id):
    dahira = Dahira.query.get_or_404(dahira_id)
    data = request.get_json(silent=True) or {}

    for field in ("name", "description", "location_name", "contact_name", "contact_phone"):
        if field in data:
            setattr(dahira, field, data[field])

    db.session.commit()
    log_action("dahira.update", "dahira", dahira.id, dahira.name)
    return jsonify(dahira.to_dict())


@admin_bp.route("/api/admin/dahiras/<int:dahira_id>", methods=["DELETE"])
@require_role(ROLE_ADMIN)
def api_delete_dahira(dahira_id):
    dahira = Dahira.query.get_or_404(dahira_id)
    name = dahira.name
    db.session.delete(dahira)
    db.session.commit()
    log_action("dahira.delete", "dahira", dahira_id, name)
    return jsonify({"deleted": True})


# ============================================================================
# Gestion des lieux (compatible avec routes/carte.py déjà existant pour la
# lecture publique — ici les opérations d'écriture réservées à l'admin)
# ============================================================================

@admin_bp.route("/api/admin/locations", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_create_location():
    data = request.get_json(silent=True) or {}
    required = ("name", "category", "latitude", "longitude")
    if not all(data.get(f) not in (None, "") for f in required):
        return jsonify({"error": "Champs requis manquants."}), 400

    lieu = Location(
        name=data["name"],
        category=data["category"],
        description=data.get("description", ""),
        latitude=float(data["latitude"]),
        longitude=float(data["longitude"]),
    )
    db.session.add(lieu)
    db.session.commit()
    log_action("location.create", "location", lieu.id, lieu.name)
    return jsonify(lieu.to_dict()), 201


@admin_bp.route("/api/admin/locations/<int:location_id>", methods=["PATCH"])
@require_role(ROLE_ADMIN)
def api_update_location(location_id):
    lieu = Location.query.get_or_404(location_id)
    data = request.get_json(silent=True) or {}

    for field in ("name", "category", "description"):
        if field in data:
            setattr(lieu, field, data[field])
    if "latitude" in data:
        lieu.latitude = float(data["latitude"])
    if "longitude" in data:
        lieu.longitude = float(data["longitude"])

    db.session.commit()
    log_action("location.update", "location", lieu.id, lieu.name)
    return jsonify(lieu.to_dict())


@admin_bp.route("/api/admin/locations/<int:location_id>", methods=["DELETE"])
@require_role(ROLE_ADMIN)
def api_delete_location(location_id):
    lieu = Location.query.get_or_404(location_id)
    name = lieu.name
    db.session.delete(lieu)
    db.session.commit()
    log_action("location.delete", "location", location_id, name)
    return jsonify({"deleted": True})


# ============================================================================
# Gestion du programme (complète les routes publiques de routes/programme.py)
# ============================================================================

@admin_bp.route("/api/admin/events/<int:event_id>", methods=["PATCH"])
@require_role(ROLE_ADMIN)
def api_update_event(event_id):
    event = Event.query.get_or_404(event_id)
    data = request.get_json(silent=True) or {}

    for field in ("title", "date", "time", "location_name", "description"):
        if field in data:
            setattr(event, field, data[field])

    db.session.commit()
    log_action("event.update", "event", event.id, event.title)
    return jsonify(event.to_dict())


# ============================================================================
# Gestion des demandes d'assistance : priorité, affectation, suivi, clôture
# ============================================================================

@admin_bp.route("/api/admin/requests")
@require_role(ROLE_ADMIN)
def api_list_requests():
    status_filter = request.args.get("status")
    query = AssistanceRequest.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    demandes = query.order_by(AssistanceRequest.created_at.desc()).all()
    return jsonify([d.to_dict() for d in demandes])


@admin_bp.route("/api/admin/requests/<int:request_id>/suggestions")
@require_role(ROLE_ADMIN)
def api_request_suggestions(request_id):
    """Suggère les bénévoles disponibles les plus proches (affectation intelligente)."""
    demande = AssistanceRequest.query.get_or_404(request_id)
    candidates = find_nearby_volunteers(demande, limit=5)
    return jsonify(
        [
            {
                "volunteer": c["volunteer"].to_dict(),
                "distance_km": c["distance_km"],
            }
            for c in candidates
        ]
    )


@admin_bp.route("/api/admin/requests/<int:request_id>/assign", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_assign_request(request_id):
    """Permet à l'administrateur de modifier/forcer l'affectation."""
    demande = AssistanceRequest.query.get_or_404(request_id)
    data = request.get_json(silent=True) or {}
    volunteer_id = data.get("volunteer_id")

    volunteer = Volunteer.query.get_or_404(volunteer_id) if volunteer_id else None

    demande.volunteer_id = volunteer.id if volunteer else None
    if volunteer:
        demande.distance_km = haversine_km(
            demande.latitude, demande.longitude, volunteer.latitude, volunteer.longitude
        )
    else:
        demande.distance_km = None

    db.session.commit()
    log_action(
        "request.assign",
        "assistance_request",
        demande.id,
        f"Affectation manuelle -> {volunteer.user.name if volunteer and volunteer.user else 'aucun'}",
    )
    return jsonify(demande.to_dict())


@admin_bp.route("/api/admin/requests/<int:request_id>/priority", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_update_priority(request_id):
    demande = AssistanceRequest.query.get_or_404(request_id)
    data = request.get_json(silent=True) or {}
    priority = data.get("priority")

    if priority not in ("basse", "normale", "haute", "urgente"):
        return jsonify({"error": "Priorité invalide."}), 400

    demande.priority = priority
    db.session.commit()
    log_action("request.priority", "assistance_request", demande.id, f"Priorité -> {priority}")
    return jsonify(demande.to_dict())


@admin_bp.route("/api/admin/requests/<int:request_id>/close", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_close_request(request_id):
    demande = AssistanceRequest.query.get_or_404(request_id)
    data = request.get_json(silent=True) or {}

    demande.status = "RESOLUE"
    demande.closure_note = data.get("note", "")
    demande.closed_at = datetime.utcnow()

    if demande.volunteer:
        demande.volunteer.status = "disponible"

    db.session.commit()
    log_action("request.close", "assistance_request", demande.id, demande.closure_note)
    return jsonify(demande.to_dict())


@admin_bp.route("/api/admin/requests/<int:request_id>/cancel", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_cancel_request(request_id):
    demande = AssistanceRequest.query.get_or_404(request_id)
    demande.status = "ANNULEE"
    if demande.volunteer:
        demande.volunteer.status = "disponible"
    db.session.commit()
    log_action("request.cancel", "assistance_request", demande.id, "")
    return jsonify(demande.to_dict())


@admin_bp.route("/api/admin/incidents")
@require_role(ROLE_ADMIN)
def api_list_incidents():
    incidents = Incident.query.order_by(Incident.created_at.desc()).limit(30).all()
    return jsonify([i.to_dict() for i in incidents])


# ============================================================================
# Système d'alertes / informations importantes
# ============================================================================

@admin_bp.route("/api/admin/alerts")
@require_role(ROLE_ADMIN)
def api_list_alerts_admin():
    alerts = Alert.query.order_by(Alert.created_at.desc()).all()
    return jsonify([a.to_dict() for a in alerts])


@admin_bp.route("/api/admin/alerts", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_create_alert():
    data = request.get_json(silent=True) or {}
    if not data.get("title"):
        return jsonify({"error": "Le titre est requis."}), 400

    alert = Alert(
        title=data["title"].strip(),
        message=data.get("message", ""),
        level=data.get("level", "info"),
        active=True,
        created_by=session.get("name", ""),
    )
    db.session.add(alert)
    db.session.commit()
    log_action("alert.create", "alert", alert.id, alert.title)
    return jsonify(alert.to_dict()), 201


@admin_bp.route("/api/admin/alerts/<int:alert_id>", methods=["PATCH"])
@require_role(ROLE_ADMIN)
def api_update_alert(alert_id):
    alert = Alert.query.get_or_404(alert_id)
    data = request.get_json(silent=True) or {}

    for field in ("title", "message", "level"):
        if field in data:
            setattr(alert, field, data[field])
    if "active" in data:
        alert.active = bool(data["active"])

    db.session.commit()
    log_action("alert.update", "alert", alert.id, alert.title)
    return jsonify(alert.to_dict())


@admin_bp.route("/api/admin/alerts/<int:alert_id>", methods=["DELETE"])
@require_role(ROLE_ADMIN)
def api_delete_alert(alert_id):
    alert = Alert.query.get_or_404(alert_id)
    title = alert.title
    db.session.delete(alert)
    db.session.commit()
    log_action("alert.delete", "alert", alert_id, title)
    return jsonify({"deleted": True})


# ============================================================================
# Gestion de la base documentaire du RAG
# ============================================================================

def _rag_service():
    from services.rag.rag_service import RAGService
    return RAGService()


@admin_bp.route("/api/admin/documents")
@require_role(ROLE_ADMIN)
def api_list_documents():
    documents = DocumentSource.query.order_by(DocumentSource.created_at.desc()).all()
    return jsonify([d.to_dict() for d in documents])


@admin_bp.route("/api/admin/documents", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_upload_document():
    """
    Upload d'un document source pour le RAG. Le fichier est stocké sur
    disque puis référencé en base avec le statut 'a_valider' : il n'est
    indexé dans ChromaDB qu'après validation explicite par un
    administrateur (voir /validate ci-dessous), conformément au principe
    « ne pas présenter comme certaines des informations non vérifiées ».
    """
    if "file" not in request.files:
        return jsonify({"error": "Aucun fichier fourni."}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "Nom de fichier vide."}), 400

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_DOC_EXTENSIONS:
        return jsonify({"error": f"Format non supporté ({ext})."}), 400

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    safe_name = secure_filename(file.filename)
    # Préfixe horodaté pour éviter les collisions de noms
    stored_name = f"{int(datetime.utcnow().timestamp())}_{safe_name}"
    full_path = os.path.join(UPLOAD_DIR, stored_name)
    file.save(full_path)

    doc = DocumentSource(
        filename=safe_name,
        title=request.form.get("title", safe_name),
        source_path=full_path,
        category=request.form.get("category", "general"),
        official=request.form.get("official", "false") == "true",
        status="a_valider",
        uploaded_by=session.get("name", ""),
    )
    db.session.add(doc)
    db.session.commit()
    log_action("document.upload", "document", doc.id, doc.filename)
    return jsonify(doc.to_dict()), 201


@admin_bp.route("/api/admin/documents/<int:doc_id>/validate", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_validate_document(doc_id):
    """Valide un document : il est alors réellement indexé dans le RAG."""
    doc = DocumentSource.query.get_or_404(doc_id)

    try:
        rag = _rag_service()
        chunks_count = rag.ingest_document(
            doc.source_path,
            official=doc.official,
            validated_by=session.get("name", ""),
        )
    except Exception as exc:
        return jsonify({"error": f"Échec de l'indexation : {exc}"}), 500

    doc.status = "valide"
    doc.chunks_count = chunks_count
    doc.validated_by = session.get("name", "")
    doc.validated_at = datetime.utcnow()
    db.session.commit()
    log_action("document.validate", "document", doc.id, f"{chunks_count} chunks indexés")
    return jsonify(doc.to_dict())


@admin_bp.route("/api/admin/documents/<int:doc_id>/reject", methods=["POST"])
@require_role(ROLE_ADMIN)
def api_reject_document(doc_id):
    doc = DocumentSource.query.get_or_404(doc_id)
    doc.status = "rejete"
    db.session.commit()
    log_action("document.reject", "document", doc.id, doc.filename)
    return jsonify(doc.to_dict())


@admin_bp.route("/api/admin/documents/<int:doc_id>", methods=["DELETE"])
@require_role(ROLE_ADMIN)
def api_delete_document(doc_id):
    """Supprime le document : retiré du disque ET du RAG s'il était indexé."""
    doc = DocumentSource.query.get_or_404(doc_id)

    if doc.status == "valide":
        try:
            rag = _rag_service()
            rag._store.delete_by_source(doc.source_path)  # nettoyage vectoriel
        except Exception:
            pass  # la suppression du fichier/enregistrement reste prioritaire

    if os.path.exists(doc.source_path):
        try:
            os.remove(doc.source_path)
        except OSError:
            pass

    filename = doc.filename
    db.session.delete(doc)
    db.session.commit()
    log_action("document.delete", "document", doc_id, filename)
    return jsonify({"deleted": True})


# ============================================================================
# Journal d'audit
# ============================================================================

@admin_bp.route("/api/admin/audit")
@require_role(ROLE_ADMIN)
def api_audit_log():
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(200).all()
    return jsonify([l.to_dict() for l in logs])
