"""
Utilitaires géographiques : distance à vol d'oiseau (haversine) et
estimation de temps de trajet, utilisés par l'affectation intelligente
des bénévoles et par l'espace bénévole.

Le tracé d'itinéraire visuel (la ligne dessinée sur la carte) est
calculé et affiché côté client (static/js/routing.js), directement sur
la carte Leaflet de l'application — aucun lien ou service externe n'est
généré côté serveur, conformément au principe « tout se fait dans
l'application ».
"""

import math


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance à vol d'oiseau entre deux points GPS, en kilomètres."""
    if None in (lat1, lon1, lat2, lon2):
        return None

    R = 6371.0  # rayon terrestre moyen en km
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(R * c, 2)


def estimate_walking_minutes(distance_km: float, speed_kmh: float = 4.5) -> int:
    """Estimation grossière du temps de trajet à pied, pour affichage indicatif."""
    if distance_km is None:
        return None
    return max(1, round((distance_km / speed_kmh) * 60))
