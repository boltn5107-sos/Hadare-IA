"""
Module RAG (Retrieval-Augmented Generation) — Hadara IA
=========================================================

Ce package fournit un pipeline RAG simple et modulaire pour l'assistant
Hadara IA :

    document_loader.py  -> chargement de PDF / TXT / MD / HTML
    chunker.py           -> découpage des documents en chunks
    embeddings.py         -> génération d'embeddings (BGE-M3 multilingue)
    vector_store.py        -> stockage vectoriel (ChromaDB par défaut,
                               interface prête pour pgvector / Qdrant)
    retriever.py            -> recherche des passages pertinents
    generator.py              -> appel au LLM configuré via .env
    rag_service.py              -> orchestrateur haut niveau (ingest + answer)

Utilisation rapide :

    from services.rag.rag_service import RAGService

    rag = RAGService()
    rag.ingest_path("data/documents/")
    result = rag.answer("Où se trouve la Grande Mosquée ?")
    print(result["answer"])
    print(result["sources"])
"""

from .rag_service import RAGService  # noqa: F401
