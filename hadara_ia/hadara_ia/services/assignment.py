"""
Affectation intelligente des demandes d'assistance aux bénévoles.

Algorithme (cf. spécification "AFFECTATION INTELLIGENTE") :
  1. récupérer la position du demandeur (AssistanceRequest.latitude/longitude) ;
  2. rechercher les bénévoles au statut "disponible" ;
  3. calculer la distance à vol d'oiseau vers chacun ;
  4. proposer en priorité le plus proche ;
  5. l'administrateur peut modifier l'affectation à tout moment (voir
     routes/admin.py -> api_assigner_demande).

Le bénévole proposé doit ensuite explicitement ACCEPTER la mission
(routes/benevole.py) — l'affectation automatique ne force donc pas le
statut de la demande, elle se contente de la proposer en priorité.
"""

from typing import List, Optional

from models import AssistanceRequest, Volunteer
from services.geo import haversine_km


def find_nearby_volunteers(request_obj: AssistanceRequest, limit: int = 5) -> List[dict]:
    """
    Retourne les bénévoles disponibles triés par distance croissante par
    rapport à la position du demandeur.

    [{"volunteer": Volunteer, "distance_km": float|None}, ...]
    """
    volunteers = Volunteer.query.filter_by(status="disponible").all()

    ranked = []
    for v in volunteers:
        distance = haversine_km(
            request_obj.latitude, request_obj.longitude, v.latitude, v.longitude
        )
        ranked.append({"volunteer": v, "distance_km": distance})

    # Les bénévoles sans position connue passent en fin de liste (distance
    # inconnue), plutôt que d'être exclus : mieux vaut proposer un bénévole
    # sans distance calculée que n'en proposer aucun.
    ranked.sort(key=lambda r: (r["distance_km"] is None, r["distance_km"] or 0))

    return ranked[:limit]


def auto_assign(request_obj: AssistanceRequest) -> Optional[Volunteer]:
    """
    Affecte automatiquement le bénévole disponible le plus proche à une
    demande. Ne modifie pas le statut de la demande (le bénévole doit
    encore accepter). Retourne le bénévole affecté, ou None si aucun
    bénévole disponible.
    """
    candidates = find_nearby_volunteers(request_obj, limit=1)
    if not candidates:
        return None

    best = candidates[0]
    request_obj.volunteer_id = best["volunteer"].id
    request_obj.distance_km = best["distance_km"]
    return best["volunteer"]
