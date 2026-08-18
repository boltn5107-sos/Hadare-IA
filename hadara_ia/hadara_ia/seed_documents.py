#!/usr/bin/env python3
"""
Amorce la base documentaire du RAG avec les documents fournis dans
data/documents/official/ (validés, marqués comme sources officielles)
ET data/documents/community/ (sources publiques non officielles) :
les enregistre dans la table DocumentSource ET les indexe dans
ChromaDB via services/rag.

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

BASE_DIR = os.path.dirname(__file__)
OFFICIAL_DIR = os.path.join(BASE_DIR, "data", "documents", "official")
COMMUNITY_DIR = os.path.join(BASE_DIR, "data", "documents", "community")

app = create_app()

with app.app_context():
    try:
        from services.rag.rag_service import RAGService
    except ImportError as exc:
        print(f"[seed_documents] Dépendances RAG manquantes : {exc}")
        print("Installez-les avec : pip install -r requirements_rag.txt")
        sys.exit(1)

    rag = RAGService()

    total_chunks = 0

    for dir_path, is_official, label in [
        (OFFICIAL_DIR, True, "officiel"),
        (COMMUNITY_DIR, False, "communautaire"),
    ]:
        if not os.path.isdir(dir_path):
            print(f"[seed_documents] Dossier introuvable : {dir_path}")
            continue

        files = sorted(
            f for f in os.listdir(dir_path)
            if f.lower().endswith((".md", ".markdown", ".txt", ".pdf", ".html", ".htm"))
               and not f.startswith(".")
        )

        if not files:
            print(f"[seed_documents] Aucun document dans {label}/")
            continue

        for filename in files:
            full_path = os.path.join(dir_path, filename)

            existing = DocumentSource.query.filter_by(source_path=full_path).first()
            if existing:
                print(f"[seed_documents] Déjà indexé, ignoré : {filename}")
                continue

            print(f"[seed_documents] Indexation de {filename} (source {label})…")
            try:
                chunks_count = rag.ingest_document(
                    full_path,
                    official=is_official,
                    validated_by="Comité d'organisation (données de démonstration)" if is_official else "source publique",
                )
            except Exception as exc:
                print(f"[seed_documents] Échec de l'indexation de {filename} : {exc}")
                continue

            doc = DocumentSource(
                filename=filename,
                title=filename.rsplit(".", 1)[0].replace("_", " ").capitalize(),
                source_path=full_path,
                category="hadara" if is_official else "general",
                official=is_official,
                status="valide",
                chunks_count=chunks_count,
                uploaded_by="seed_documents.py",
                validated_by="Comité d'organisation (données de démonstration)" if is_official else "source publique",
                validated_at=datetime.utcnow(),
            )
            db.session.add(doc)
            print(f"[seed_documents]   -> {chunks_count} chunks indexés.")
            total_chunks += chunks_count

    db.session.commit()
    print(f"\n[seed_documents] Terminé. {rag.document_count()} chunks au total dans la base vectorielle.")
    print(f"[seed_documents] {total_chunks} nouveaux chunks ajoutés lors de cette session.")
