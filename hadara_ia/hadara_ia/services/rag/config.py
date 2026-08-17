"""
Configuration du module RAG.

Toutes les valeurs sensibles (clés API) sont lues UNIQUEMENT depuis les
variables d'environnement / le fichier .env — jamais codées en dur.
Voir .env.example à la racine du projet pour la liste des variables.
"""

import os
from dataclasses import dataclass, field
from typing import Optional

try:
    from dotenv import load_dotenv
    load_dotenv()  # charge le fichier .env s'il existe (no-op sinon)
except ImportError:
    # python-dotenv est listé dans requirements_rag.txt ; si absent on
    # continue avec les seules variables d'environnement déjà exportées.
    pass


def _get_bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


def _get_int(name: str, default: int) -> int:
    val = os.getenv(name)
    try:
        return int(val) if val is not None else default
    except ValueError:
        return default


@dataclass(frozen=True)
class RAGConfig:
    # --- Vector store (ChromaDB par défaut) ---------------------------
    vector_backend: str = os.getenv("RAG_VECTOR_BACKEND", "chroma")
    chroma_persist_dir: str = os.getenv("RAG_CHROMA_DIR", "database/chroma")
    chroma_collection: str = os.getenv("RAG_COLLECTION_NAME", "hadara_documents")

    # Placeholders pour une migration future — voir vector_store.py
    postgres_dsn: Optional[str] = os.getenv("RAG_POSTGRES_DSN")
    qdrant_url: Optional[str] = os.getenv("RAG_QDRANT_URL")

    # --- Embeddings -----------------------------------------------------
    embedding_model: str = os.getenv("RAG_EMBEDDING_MODEL", "BAAI/bge-m3")
    embedding_device: str = os.getenv("RAG_EMBEDDING_DEVICE", "cpu")

    # --- Découpage (chunking) -------------------------------------------
    chunk_size: int = _get_int("RAG_CHUNK_SIZE", 800)          # caractères
    chunk_overlap: int = _get_int("RAG_CHUNK_OVERLAP", 120)    # caractères

    # --- Recherche ------------------------------------------------------
    top_k: int = _get_int("RAG_TOP_K", 5)
    # Score minimal de similarité pour qu'un passage soit retenu (0-1).
    min_similarity: float = float(os.getenv("RAG_MIN_SIMILARITY", "0.25"))
    # Bonus de score accordé aux sources marquées "officielles/validées"
    official_source_boost: float = float(os.getenv("RAG_OFFICIAL_BOOST", "0.08"))

    # --- LLM (le modèle réellement utilisé est celui défini dans .env) --
    llm_provider: str = os.getenv("LLM_PROVIDER", "anthropic")
    llm_model: str = os.getenv("LLM_MODEL", "claude-sonnet-5")
    llm_api_key: Optional[str] = os.getenv("LLM_API_KEY")
    llm_max_tokens: int = _get_int("LLM_MAX_TOKENS", 800)
    llm_temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.2"))

    # --- Comportement anti-hallucination ---------------------------------
    # Si aucun passage pertinent n'est trouvé, l'assistant doit le dire
    # clairement plutôt que d'inventer une réponse (cf. cahier des charges §4.2).
    refuse_if_no_context: bool = _get_bool("RAG_REFUSE_IF_NO_CONTEXT", True)

    debug: bool = _get_bool("RAG_DEBUG", False)


config = RAGConfig()
