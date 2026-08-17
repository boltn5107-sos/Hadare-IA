"""
Modèles de données Hadara IA (SQLAlchemy) — cf. cahier des charges §16
et extension "Administration / Bénévoles / Affectation intelligente".

Un seul fichier pour le MVP hackathon (simplicité) ; peut être éclaté
en models/user.py, models/location.py, etc. lors de l'évolution du projet.

--------------------------------------------------------------------------
Note sur les rôles (ADMIN / VOLUNTEER / PILGRIM / DAHIRA_MANAGER) :
les 4 rôles demandés sont représentés en interne par les valeurs
ci-dessous (déjà utilisées dans le reste du code, conservées pour ne
rien casser) :

    ADMIN          -> "admin"
    VOLUNTEER      -> "benevole"
    PILGRIM        -> "pelerin"
    DAHIRA_MANAGER -> "dahira_manager"

Voir la constante ROLES plus bas pour le mapping complet, utilisé par
le contrôle d'accès (services/permissions.py).
--------------------------------------------------------------------------
"""

from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

# --- Rôles -----------------------------------------------------------------
ROLE_ADMIN = "admin"
ROLE_VOLUNTEER = "benevole"
ROLE_PILGRIM = "pelerin"
ROLE_DAHIRA_MANAGER = "dahira_manager"

ROLES = {
    ROLE_ADMIN: "ADMIN",
    ROLE_VOLUNTEER: "VOLUNTEER",
    ROLE_PILGRIM: "PILGRIM",
    ROLE_DAHIRA_MANAGER: "DAHIRA_MANAGER",
}
ROLE_LABELS_FR = {
    ROLE_ADMIN: "Administrateur",
    ROLE_VOLUNTEER: "Bénévole",
    ROLE_PILGRIM: "Pèlerin",
    ROLE_DAHIRA_MANAGER: "Responsable de dahira",
}


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default=ROLE_PILGRIM)
    active = db.Column(db.Boolean, default=True)  # permet une désactivation sans suppression
    dahira_id = db.Column(db.Integer, db.ForeignKey("dahiras.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    volunteer_profile = db.relationship(
        "Volunteer", backref="user", uselist=False, cascade="all, delete-orphan"
    )
    requests = db.relationship("AssistanceRequest", backref="requester", lazy=True)

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "role_label": ROLE_LABELS_FR.get(self.role, self.role),
            "active": self.active,
            "dahira_id": self.dahira_id,
            "created_at": self.created_at.strftime("%d/%m/%Y") if self.created_at else None,
        }


class Location(db.Model):
    __tablename__ = "locations"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(40), nullable=False)
    # mosquee | dahira | assistance | eau | restauration | medical | important
    description = db.Column(db.Text, default="")
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "description": self.description,
            "latitude": self.latitude,
            "longitude": self.longitude,
        }


class Event(db.Model):
    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    date = db.Column(db.String(20), nullable=False)  # "2026-08-20"
    time = db.Column(db.String(10), nullable=False)  # "18:00"
    location_name = db.Column(db.String(160), default="")
    description = db.Column(db.Text, default="")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "date": self.date,
            "time": self.time,
            "location_name": self.location_name,
            "description": self.description,
        }


VOLUNTEER_STATUSES = ["disponible", "indisponible", "en_mission"]


class Volunteer(db.Model):
    __tablename__ = "volunteers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    status = db.Column(db.String(20), default="disponible")  # disponible | indisponible | en_mission
    zone = db.Column(db.String(120), default="")
    phone = db.Column(db.String(30), default="")
    latitude = db.Column(db.Float, nullable=True)   # position actuelle (démo : mise à jour manuelle/simulée)
    longitude = db.Column(db.Float, nullable=True)
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.user.name if self.user else None,
            "status": self.status,
            "zone": self.zone,
            "phone": self.phone,
            "latitude": self.latitude,
            "longitude": self.longitude,
        }


class Dahira(db.Model):
    __tablename__ = "dahiras"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, default="")
    location_name = db.Column(db.String(160), default="")
    contact_name = db.Column(db.String(160), default="")
    contact_phone = db.Column(db.String(30), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    managers = db.relationship("User", backref="dahira", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "location_name": self.location_name,
            "contact_name": self.contact_name,
            "contact_phone": self.contact_phone,
        }


# Statuts possibles d'une demande d'assistance (fusion §7 du cahier des
# charges + flux bénévole demandé : ACCEPTÉ -> EN ROUTE -> EN INTERVENTION -> RÉSOLUE)
REQUEST_STATUSES = [
    "EN_ATTENTE",
    "ACCEPTEE",
    "EN_ROUTE",
    "EN_INTERVENTION",
    "RESOLUE",
    "ANNULEE",
]

REQUEST_STATUS_LABELS = {
    "EN_ATTENTE": "En attente",
    "ACCEPTEE": "Acceptée",
    "EN_ROUTE": "En route",
    "EN_INTERVENTION": "En intervention",
    "RESOLUE": "Résolue",
    "ANNULEE": "Annulée",
}

PRIORITIES = ["basse", "normale", "haute", "urgente"]


class AssistanceRequest(db.Model):
    __tablename__ = "assistance_requests"

    id = db.Column(db.Integer, primary_key=True)
    requester_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    requester_name = db.Column(db.String(160), default="Pèlerin anonyme")
    type = db.Column(db.String(60), nullable=False)  # medical | orientation | perte | securite | autre
    description = db.Column(db.Text, default="")
    location_text = db.Column(db.String(200), default="")
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    priority = db.Column(db.String(20), default="normale")  # basse | normale | haute | urgente
    status = db.Column(db.String(20), default="EN_ATTENTE")
    volunteer_id = db.Column(db.Integer, db.ForeignKey("volunteers.id"), nullable=True)
    distance_km = db.Column(db.Float, nullable=True)  # calculée à l'affectation
    closure_note = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    closed_at = db.Column(db.DateTime, nullable=True)

    volunteer = db.relationship("Volunteer", backref="assigned_requests")
    incidents = db.relationship("Incident", backref="request", lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "requester_id": self.requester_id,
            "requester_name": self.requester_name,
            "type": self.type,
            "description": self.description,
            "location_text": self.location_text,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "priority": self.priority,
            "status": self.status,
            "status_label": REQUEST_STATUS_LABELS.get(self.status, self.status),
            "volunteer_id": self.volunteer_id,
            "volunteer": self.volunteer.user.name if self.volunteer and self.volunteer.user else None,
            "distance_km": self.distance_km,
            "closure_note": self.closure_note,
            "created_at": self.created_at.strftime("%d/%m/%Y %H:%M") if self.created_at else None,
            "updated_at": self.updated_at.strftime("%d/%m/%Y %H:%M") if self.updated_at else None,
        }


class Incident(db.Model):
    """Signalement d'un problème sur le terrain par un bénévole."""

    __tablename__ = "incidents"

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("assistance_requests.id"), nullable=False)
    volunteer_id = db.Column(db.Integer, db.ForeignKey("volunteers.id"), nullable=False)
    description = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    volunteer = db.relationship("Volunteer")

    def to_dict(self):
        return {
            "id": self.id,
            "request_id": self.request_id,
            "volunteer": self.volunteer.user.name if self.volunteer and self.volunteer.user else None,
            "description": self.description,
            "created_at": self.created_at.strftime("%d/%m/%Y %H:%M") if self.created_at else None,
        }


ALERT_LEVELS = ["info", "attention", "urgent"]


class Alert(db.Model):
    """Système d'alertes / informations importantes (bandeau global)."""

    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, default="")
    level = db.Column(db.String(20), default="info")  # info | attention | urgent
    active = db.Column(db.Boolean, default=True)
    created_by = db.Column(db.String(160), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "level": self.level,
            "active": self.active,
            "created_at": self.created_at.strftime("%d/%m/%Y %H:%M") if self.created_at else None,
        }


DOCUMENT_STATUSES = ["a_valider", "valide", "rejete"]


class DocumentSource(db.Model):
    """
    Suivi administratif des documents ingérés dans le RAG (§ Gestion de la
    base documentaire). L'ingestion vectorielle elle-même est déléguée au
    module services/rag ; cette table permet à l'administrateur de savoir
    quels fichiers existent, qui les a validés, et de piloter leur cycle
    de vie (ajout, validation, modification, suppression).
    """

    __tablename__ = "document_sources"

    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    title = db.Column(db.String(200), default="")
    source_path = db.Column(db.String(500), nullable=False)
    category = db.Column(db.String(60), default="general")  # hadara | gamou | tivaouane | pratique | general
    official = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(20), default="a_valider")  # a_valider | valide | rejete
    chunks_count = db.Column(db.Integer, default=0)
    uploaded_by = db.Column(db.String(160), default="")
    validated_by = db.Column(db.String(160), default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    validated_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "filename": self.filename,
            "title": self.title or self.filename,
            "category": self.category,
            "official": self.official,
            "status": self.status,
            "chunks_count": self.chunks_count,
            "uploaded_by": self.uploaded_by,
            "validated_by": self.validated_by,
            "created_at": self.created_at.strftime("%d/%m/%Y %H:%M") if self.created_at else None,
        }


class AuditLog(db.Model):
    """Journalisation des actions administratives importantes (§15)."""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    actor_name = db.Column(db.String(160), default="")
    actor_role = db.Column(db.String(30), default="")
    action = db.Column(db.String(120), nullable=False)  # ex: "user.create", "request.assign"
    target_type = db.Column(db.String(60), default="")
    target_id = db.Column(db.String(60), default="")
    details = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "actor_name": self.actor_name,
            "actor_role": self.actor_role,
            "action": self.action,
            "target_type": self.target_type,
            "target_id": self.target_id,
            "details": self.details,
            "created_at": self.created_at.strftime("%d/%m/%Y %H:%M:%S") if self.created_at else None,
        }
