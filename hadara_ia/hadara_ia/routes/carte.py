from flask import Blueprint, jsonify, render_template, request

from models import Location, db

carte_bp = Blueprint("carte", __name__)

CATEGORIES = [
    {"key": "mosquee", "label": "Mosquées", "icon": "mosque"},
    {"key": "dahira", "label": "Dahiras", "icon": "users"},
    {"key": "assistance", "label": "Points d'assistance", "icon": "life-buoy"},
    {"key": "eau", "label": "Points d'eau", "icon": "droplet"},
    {"key": "restauration", "label": "Restauration", "icon": "utensils"},
    {"key": "medical", "label": "Postes médicaux", "icon": "cross"},
    {"key": "important", "label": "Lieux importants", "icon": "star"},
]


@carte_bp.route("/carte")
def carte_page():
    return render_template("carte.html", categories=CATEGORIES)


@carte_bp.route("/api/lieux")
def api_lieux():
    category = request.args.get("category")
    query = Location.query
    if category:
        query = query.filter_by(category=category)
    lieux = query.all()
    return jsonify([l.to_dict() for l in lieux])


# Les opérations d'écriture (créer / modifier / supprimer un lieu) sont
# centralisées et protégées par rôle dans routes/admin.py
# (POST/PATCH/DELETE /api/admin/locations).
