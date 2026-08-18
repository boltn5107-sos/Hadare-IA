"""
Récupération (retrieval) des passages pertinents pour une question donnée.

Priorise les sources officielles/validées concernant Tivaouane, la Hadara
et le Gamou : un chunk marqué `official=True` reçoit un bonus de score
(config.official_source_boost) pour remonter dans le classement, sans
pour autant exclure totalement les sources non officielles si elles sont
nettement plus pertinentes.
"""

from typing import Dict, List, Optional

from .config import config
from .embeddings import embedding_service
from .vector_store import get_vector_store


class Retriever:
    def __init__(self, vector_store=None, embedder=None):
        self._store = vector_store or get_vector_store()
        self._embedder = embedder or embedding_service

    def retrieve(
        self,
        query: str,
        top_k: int = None,
        where: Optional[Dict] = None,
    ) -> List[Dict]:
        """
        Retourne les passages les plus pertinents, triés par score
        décroissant, après application du bonus "source officielle".

        Chaque résultat : {"id", "text", "metadata", "score"}
        """
        top_k = top_k or config.top_k

        # On sur-échantillonne légèrement (top_k * 2) pour laisser de la
        # marge au re-classement par bonus de source officielle.
        query_embedding = self._embedder.embed_query(query)
        raw_results = self._store.query(
            query_embedding=query_embedding,
            top_k=max(top_k * 3, 15),
            where=where,
        )

        for result in raw_results:
            is_official = bool(result["metadata"].get("official"))
            boost = config.official_source_boost if is_official else 0.0
            result["adjusted_score"] = min(1.0, result["score"] + boost)

        raw_results.sort(key=lambda r: r["adjusted_score"], reverse=True)

        # Pour les questions générales, on est plus souple sur le seuil
        filtered = [
            r for r in raw_results if r["score"] >= config.min_similarity * 0.7
        ]

        return filtered[:top_k]


def get_retriever() -> Retriever:
    return Retriever()
