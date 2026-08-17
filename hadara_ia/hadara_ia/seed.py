#!/usr/bin/env python3
"""
Peuple la base SQLite avec des données de démonstration pour le hackathon :
comptes (4 rôles), lieux, événements, dahiras, bénévoles positionnés,
demandes d'assistance, alertes.

Usage :
    python seed.py
"""

from app import create_app
from models import (
    Alert,
    AssistanceRequest,
    Dahira,
    Event,
    Location,
    ROLE_ADMIN,
    ROLE_DAHIRA_MANAGER,
    ROLE_PILGRIM,
    ROLE_VOLUNTEER,
    User,
    Volunteer,
    db,
)

app = create_app()

with app.app_context():
    db.drop_all()
    db.create_all()

    # --- Dahiras ---------------------------------------------------------
    dahira_azhar = Dahira(
        name="Dahira Al Azhar", description="Dahira historique de Tivaouane.",
        location_name="Centre-ville", contact_name="Serigne Modou", contact_phone="+221 77 000 00 01",
    )
    dahira_moustarchidina = Dahira(
        name="Dahira Moustarchidina wal Moustarchidaty",
        description="Mouvement de jeunesse actif pendant le Gamou.",
        location_name="Quartier Nord", contact_name="Fatou Sy", contact_phone="+221 77 000 00 02",
    )
    db.session.add_all([dahira_azhar, dahira_moustarchidina])
    db.session.flush()

    # --- Comptes de démonstration (4 rôles) --------------------------------
    admin = User(name="Admin Comité", email="admin@hadara.sn", role=ROLE_ADMIN)
    admin.set_password("admin123")

    benevole1 = User(name="Awa Diop", email="benevole@hadara.sn", role=ROLE_VOLUNTEER)
    benevole1.set_password("benevole123")

    benevole2 = User(name="Ibrahima Ndiaye", email="benevole2@hadara.sn", role=ROLE_VOLUNTEER)
    benevole2.set_password("benevole123")

    pelerin = User(name="Modou Fall", email="pelerin@hadara.sn", role=ROLE_PILGRIM)
    pelerin.set_password("pelerin123")

    dahira_manager = User(
        name="Serigne Modou", email="dahira@hadara.sn", role=ROLE_DAHIRA_MANAGER,
        dahira_id=dahira_azhar.id,
    )
    dahira_manager.set_password("dahira123")

    db.session.add_all([admin, benevole1, benevole2, pelerin, dahira_manager])
    db.session.flush()

    # --- Profils bénévoles avec position GPS (pour l'affectation intelligente) --
    vol1 = Volunteer(
        user_id=benevole1.id, status="disponible", zone="Centre-ville",
        phone="+221 77 111 11 11", latitude=14.9505, longitude=-16.8170,
    )
    vol2 = Volunteer(
        user_id=benevole2.id, status="disponible", zone="Quartier Nord",
        phone="+221 77 222 22 22", latitude=14.9525, longitude=-16.8158,
    )
    db.session.add_all([vol1, vol2])

    # --- Lieux -------------------------------------------------------------
    lieux = [
        Location(name="Grande Mosquée de Tivaouane", category="mosquee",
                 description="Lieu central de la Hadara, cœur du Gamou.",
                 latitude=14.9508, longitude=-16.8172),
        Location(name="Dahira Al Azhar", category="dahira",
                 description="Dahira historique proche de la mosquée.",
                 latitude=14.9515, longitude=-16.8180),
        Location(name="Point d'assistance Nord", category="assistance",
                 description="Accueil, orientation et premiers secours.",
                 latitude=14.9522, longitude=-16.8160),
        Location(name="Point d'eau Marché Central", category="eau",
                 description="Fontaine publique et distribution d'eau.",
                 latitude=14.9495, longitude=-16.8155),
        Location(name="Restauration Place Serigne Babacar Sy", category="restauration",
                 description="Zone de restauration communautaire.",
                 latitude=14.9490, longitude=-16.8190),
        Location(name="Poste médical Sud", category="medical",
                 description="Premiers secours et orientation vers l'hôpital.",
                 latitude=14.9478, longitude=-16.8168),
        Location(name="Maison de la Hadara", category="important",
                 description="Espace de découverte et de transmission de la Hadara.",
                 latitude=14.9530, longitude=-16.8175),
    ]
    db.session.add_all(lieux)

    # --- Programme -----------------------------------------------------------
    events = [
        Event(title="Ouverture officielle du Gamou", date="2026-08-20", time="17:00",
              location_name="Grande Mosquée de Tivaouane",
              description="Cérémonie d'ouverture en présence du comité d'organisation."),
        Event(title="Séance de dhikr collectif", date="2026-08-20", time="21:00",
              location_name="Esplanade principale",
              description="Séance de rappel collectif animée par les dahiras."),
        Event(title="Conférence sur la Hadara", date="2026-08-21", time="10:00",
              location_name="Maison de la Hadara",
              description="Présentation de l'histoire et des enseignements de la Hadara."),
        Event(title="Nuit du Gamou", date="2026-08-21", time="22:00",
              location_name="Grande Mosquée de Tivaouane",
              description="Veillée principale du Gamou."),
        Event(title="Clôture et remerciements", date="2026-08-22", time="16:00",
              location_name="Esplanade principale",
              description="Cérémonie de clôture officielle."),
    ]
    db.session.add_all(events)

    db.session.flush()

    # --- Demandes d'assistance de démonstration (avec position GPS) -----------
    demandes = [
        AssistanceRequest(
            requester_id=pelerin.id, requester_name=pelerin.name,
            type="orientation", description="Je cherche le point d'eau le plus proche de la Grande Mosquée.",
            location_text="Près de la Grande Mosquée", latitude=14.9510, longitude=-16.8168,
            priority="normale", status="EN_ATTENTE",
        ),
        AssistanceRequest(
            requester_name="Pèlerin anonyme",
            type="medical", description="Une personne âgée se sent mal près du marché central.",
            location_text="Marché Central", latitude=14.9497, longitude=-16.8157,
            priority="urgente", status="EN_ATTENTE",
        ),
    ]
    db.session.add_all(demandes)

    # --- Alertes ---------------------------------------------------------------
    alerts = [
        Alert(title="Forte affluence attendue ce soir", level="attention",
              message="Prévoyez des délais supplémentaires pour vous déplacer vers la Grande Mosquée.",
              created_by=admin.name),
        Alert(title="Point d'eau Nord temporairement indisponible", level="info",
              message="Merci d'utiliser le point d'eau du Marché Central en attendant.",
              created_by=admin.name),
    ]
    db.session.add_all(alerts)

    db.session.commit()

    print("Base de données peuplée avec succès.")
    print("Comptes de démonstration :")
    print("  admin           -> admin@hadara.sn / admin123")
    print("  bénévole 1      -> benevole@hadara.sn / benevole123")
    print("  bénévole 2      -> benevole2@hadara.sn / benevole123")
    print("  responsable dahira -> dahira@hadara.sn / dahira123")
    print("  pèlerin         -> pelerin@hadara.sn / pelerin123 (compte non requis pour utiliser l'app)")
