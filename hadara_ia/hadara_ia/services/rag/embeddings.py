"""
Génération d'embeddings avec BGE-M3 (multilingue — utile pour le
français, l'arabe et à terme le wolof, cf. §17 P2 du cahier des charges).

BGE-M3 (BAAI/bge-m3) est chargé une seule fois (singleton) via
sentence-transformers pour éviter de recharger le modèle à chaque appel.
"""

from functools import lru_cache
from typing import List

from .config import config


@lru_cache(maxsize=1)
def _get_model():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise ImportError(
            "sentence-transformers est requis pour les embeddings "
            "(pip install sentence-transformers). Voir requirements_rag.txt"
        ) from exc

    return SentenceTransformer(config.embedding_model, device=config.embedding_device)


class EmbeddingService:
    """
    Interface simple d'embedding, volontairement découplée de ChromaDB
    pour pouvoir être réutilisée telle quelle si le vector store change
    (pgvector, Qdrant...).
    """

    def __init__(self, model_name: str = None):
        self.model_name = model_name or config.embedding_model

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embeddings pour des passages à indexer."""
        model = _get_model()
        # BGE-M3 gère nativement les textes longs/multilingues sans
        # préfixe d'instruction obligatoire (contrairement à bge-small/large).
        vectors = model.encode(
            texts,
            batch_size=16,
            normalize_embeddings=True,
            show_progress_bar=config.debug,
        )
        return vectors.tolist()

    def embed_query(self, text: str) -> List[float]:
        """Embedding pour une question utilisateur."""
        model = _get_model()
        vector = model.encode(
            [text],
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return vector[0].tolist()


embedding_service = EmbeddingService()
