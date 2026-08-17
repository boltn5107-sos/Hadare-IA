#!/usr/bin/env python3
"""
Amorce la base documentaire du RAG avec les documents officiels fournis
dans data/documents/official/ : les enregistre dans la table
DocumentSource (validés, marqués comme sources officielles) ET les
indexe réellement dans ChromaDB via services/rag.

À exécuter après seed.py, une fois les dépendances RAG installées
(requirements_rag.txt) :

    python seed_documents.py

Nécessite un LLM_API_KEY valide dans .env uniquement si vous testez
ensuite l'assistant ; l'indexation elle-même ne fait pas appel au LLM
(seuls les embeddings BGE-M3 sont utilisés).
"""

import os
import sys
from datetime import datetime

from app import create_app
from models import DocumentSource, db

OFFICIAL_DIR = os.path.join(os.path.dirname(__file__), "data", "documents", "official")

app = create_app()

with app.app_context():
    try:
        from services.rag.rag_service import RAGService
    except ImportError as exc:
        print(f"[seed_documents] Dépendances RAG manquantes : {exc}")
        print("Installez-les avec : pip install -r requirements_rag.txt")
        sys.exit(1)

    rag = RAGService()

    if not os.path.isdir(OFFICIAL_DIR):
        print(f"[seed_documents] Dossier introuvable : {OFFICIAL_DIR}")
        sys.exit(1)

    files = sorted(
        f for f in os.listdir(OFFICIAL_DIR)
        if f.lower().endswith((".md", ".markdown", ".txt", ".pdf", ".html", ".htm"))
    )

    if not files:
        print("[seed_documents] Aucun document trouvé dans data/documents/official/.")
        sys.exit(0)

    for filename in files:
        full_path = os.path.join(OFFICIAL_DIR, filename)

        existing = DocumentSource.query.filter_by(source_path=full_path).first()
        if existing:
            print(f"[seed_documents] Déjà indexé, ignoré : {filename}")
            continue

        print(f"[seed_documents] Indexation de {filename}…")
        try:
            chunks_count = rag.ingest_document(
                full_path,
                official=True,
                validated_by="Comité d'organisation (données de démonstration)",
            )
        except Exception as exc:
            print(f"[seed_documents] Échec de l'indexation de {filename} : {exc}")
            continue

        doc = DocumentSource(
            filename=filename,
            title=filename.rsplit(".", 1)[0].replace("_", " ").capitalize(),
            source_path=full_path,
            category="hadara",
            official=True,
            status="valide",
            chunks_count=chunks_count,
            uploaded_by="seed_documents.py",
            validated_by="Comité d'organisation (données de démonstration)",
            validated_at=datetime.utcnow(),
        )
        db.session.add(doc)
        print(f"[seed_documents]   -> {chunks_count} chunks indexés.")

    db.session.commit()
    print(f"[seed_documents] Terminé. {rag.document_count()} chunks au total dans la base vectorielle.")
