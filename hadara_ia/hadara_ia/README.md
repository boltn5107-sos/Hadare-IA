# Hadara IA — Prototype MVP (Hackathon CEZAT 2026)

Plateforme web d'accompagnement des pèlerins à Tivaouane : assistant IA
(RAG), carte interactive, programme, demandes d'assistance, espace
bénévole et dashboard administrateur.

## Installation

```bash
python -m venv venv
source venv/bin/activate   # Windows : venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# éditer .env : renseigner LLM_API_KEY (voir section "Assistant IA / RAG")

python seed.py               # crée la base et les données de démonstration
python seed_documents.py      # indexe les documents RAG de démonstration (optionnel mais recommandé)
python app.py                  # démarre le serveur sur http://localhost:5000
```

## Comptes de démonstration (créés par seed.py)

| Rôle                  | Email                  | Mot de passe  |
|-----------------------|-------------------------|---------------|
| Admin                 | admin@hadara.sn          | admin123      |
| Bénévole 1            | benevole@hadara.sn        | benevole123   |
| Bénévole 2            | benevole2@hadara.sn        | benevole123   |
| Responsable de dahira | dahira@hadara.sn            | dahira123     |

Le pèlerin n'a pas besoin de compte pour utiliser l'application.

## Rôles et permissions

4 rôles (ADMIN / VOLUNTEER / PILGRIM / DAHIRA_MANAGER), stockés en
interne comme `admin` / `benevole` / `pelerin` / `dahira_manager`
(voir `models/__init__.py`, constante `ROLES`). Le contrôle d'accès est
centralisé dans `services/permissions.py` (`@require_role`).

## Espace administrateur (`/dashboard/*`)

| Écran                     | Route                    |
|----------------------------|---------------------------|
| Vue d'ensemble              | `/dashboard`               |
| Utilisateurs & rôles         | `/dashboard/utilisateurs`   |
| Dahiras                       | `/dashboard/dahiras`         |
| Lieux & points d'intérêt       | `/dashboard/lieux`            |
| Programme                       | `/dashboard/programme`         |
| Demandes d'assistance             | `/dashboard/demandes`           |
| Carte de supervision               | `/dashboard/supervision`         |
| Alertes                             | `/dashboard/alertes`              |
| Documents RAG                        | `/dashboard/documents`             |
| Journal d'audit                       | `/dashboard/journal`                |

## Espace bénévole (`/benevole`)

Profil (disponible/indisponible), missions proposées (accepter/refuser),
missions en cours avec distance/itinéraire OSM et progression de statut
`ACCEPTEE → EN_ROUTE → EN_INTERVENTION → RESOLUE`, signalement
d'incident, historique (`/benevole/historique`), alertes.

## Affectation intelligente

À la création d'une demande (position GPS optionnelle, capturée côté
navigateur), `services/assignment.py` propose automatiquement le
bénévole disponible le plus proche (distance haversine). L'administrateur
peut modifier cette affectation à tout moment depuis `/dashboard/demandes`.

## Les 7 écrans publics/pèlerin (§12 du cahier des charges)

| Écran               | Route          |
|----------------------|----------------|
| Accueil               | `/`            |
| Assistant IA            | `/assistant`   |
| Carte                     | `/carte`       |
| Programme                  | `/programme`   |
| Assistance                   | `/assistance`  |
| Espace bénévole                | `/benevole` (connexion requise) |
| Dashboard administrateur          | `/dashboard` (connexion requise) |

## Géolocalisation et itinéraires — tout se passe dans l'application

- La position du pèlerin (page `/assistance`) et celle du bénévole
  (espace `/benevole`) sont **capturées automatiquement** via l'API
  Geolocation du navigateur — jamais saisies à la main.
- Elle n'est envoyée au serveur **que lorsque c'est réellement
  nécessaire** : création d'une demande d'assistance (affectation
  intelligente) ou mise à jour de la position d'un bénévole en service.
  La navigation sur `/carte` n'envoie jamais la position au serveur :
  tout le calcul de distance/itinéraire s'y fait côté navigateur.
- Les itinéraires sont **dessinés directement sur la carte Leaflet**
  (`static/js/routing.js`), via une requête en arrière-plan vers un
  service de routage public (OSRM, sans clé API) ; en cas
  d'indisponibilité, un repli en ligne droite (distance à vol d'oiseau)
  est tracé automatiquement. Aucune page ni onglet externe n'est ouvert.
- Sur `/carte` : un champ de recherche permet de taper le nom d'un lieu
  enregistré ; le sélectionner trace immédiatement l'itinéraire depuis
  la position actuelle de l'utilisateur.
- Dans l'espace bénévole : le bouton « Itinéraire » d'une mission ouvre
  une mini-carte in-app (modale) avec le tracé vers le demandeur.

## Base documentaire du RAG — amorçage

Deux documents de démonstration sont fournis dans
`data/documents/official/` (histoire de Tivaouane/Gamou/Hadara,
informations pratiques pour pèlerins). Pour les indexer réellement
dans ChromaDB :

```bash
python seed_documents.py
```

Ce script enregistre chaque document dans la table `DocumentSource`
(statut "validé", source officielle) ET l'indexe dans le vector store,
afin que l'assistant puisse répondre dès la démo à des questions comme
« Qui est El Hadji Malick Sy ? » ou « Que faire si je perds un objet ? ».
D'autres documents peuvent ensuite être ajoutés/validés depuis
`/dashboard/documents`.

## Assistant IA / RAG

Le module RAG complet se trouve dans `services/rag/` (ChromaDB + BGE-M3 +
LLM configuré via `.env`). Voir `services/rag/README_RAG.md` si présent,
ou directement les docstrings des fichiers du module.

Pour indexer des documents avant la démo :

```bash
python -m services.rag  # ou utiliser ingest.py si présent dans ton dossier
```

Si tu veux ingérer des documents, utilise directement dans un shell Python :

```python
from services.rag.rag_service import RAGService
rag = RAGService()
rag.ingest_path("data/documents/official", official=True,
                 validated_by="Comité d'organisation")
rag.ingest_path("data/documents/community")
```

## Structure du projet

```
hadara_ia/
├── app.py                 # Application factory Flask
├── config.py               # Configuration (lit .env)
├── seed.py                  # Données de démonstration
├── models/__init__.py         # User, Location, Event, Volunteer,
│                                 AssistanceRequest, Dahira
├── routes/                      # Un blueprint par écran
│   ├── main.py, auth.py, assistant.py, carte.py,
│   └── programme.py, assistance.py, benevole.py, admin.py
├── services/rag/                   # Module RAG (voir plus haut)
├── templates/                        # Jinja2 (base.html + 7 écrans + login/404)
├── static/css/style.css                # Design system (palette officielle §10)
├── static/js/                            # Un script par écran interactif
└── database/hadara.db                      # SQLite (générée par seed.py)
```

## Design

L'identité visuelle suit strictement la palette et les principes du
cahier des charges (§10-11) : vert profond dominant (#075E54), doré
utilisé avec parcimonie (#C9A227), fond ivoire (#F7F3E8), typographie
Fraunces (titres) / Inter (corps de texte), motif géométrique islamique
très discret (étoile à huit branches) utilisé uniquement en filigrane
dans les en-têtes.

## Sécurité minimale (§15)

- mots de passe hashés (Werkzeug) ;
- session Flask sécurisée (cookie HttpOnly, SameSite=Lax) ;
- contrôle d'accès par rôle centralisé (`services/permissions.py`) sur
  toutes les routes admin/bénévole/dahira ;
- validation des champs requis côté serveur sur chaque API ;
- ORM (SQLAlchemy) → protection contre les injections SQL ;
- limitation de la longueur des questions envoyées à l'assistant ;
- upload de documents restreint aux extensions autorisées
  (`ALLOWED_DOC_EXTENSIONS`), noms de fichiers assainis (`secure_filename`) ;
- journalisation des actions administratives importantes
  (`services/audit.py`, table `audit_logs`, page `/dashboard/journal`) ;
- secrets uniquement dans `.env`, jamais dans le code source.
