"""
Stockage vectoriel.

Ce module définit une interface abstraite `VectorStoreBackend` afin que
le reste du RAG (retriever, rag_service) ne dépende jamais directement
de ChromaDB. Pour migrer vers PostgreSQL/pgvector ou Qdrant plus tard,
il suffit d'implémenter la même interface dans une nouvelle classe
(ex: PgVectorStore, QdrantStore) et de changer RAG_VECTOR_BACKEND
dans le .env — aucun autre fichier n'a besoin d'être modifié.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from .config import config


class VectorStoreBackend(ABC):
    """Interface commune à tous les backends de stockage vectoriel."""

    @abstractmethod
    def add(
        self,
        ids: List[str],
        texts: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict],
    ) -> None:
        ...

    @abstractmethod
    def query(
        self,
        query_embedding: List[float],
        top_k: int,
        where: Optional[Dict] = None,
    ) -> List[Dict]:
        """
        Retourne une liste de résultats triés par pertinence :
            [{"id", "text", "metadata", "score"}, ...]
        `score` est une similarité normalisée entre 0 et 1 (1 = identique).
        """
        ...

    @abstractmethod
    def count(self) -> int:
        ...

    @abstractmethod
    def delete_by_source(self, source: str) -> None:
        """Supprime tous les chunks liés à un document source donné
        (utile pour ré-ingérer un document mis à jour)."""
        ...


class ChromaVectorStore(VectorStoreBackend):
    """Implémentation par défaut, basée sur ChromaDB (persistant sur disque)."""

    def __init__(
        self,
        persist_dir: str = None,
        collection_name: str = None,
    ):
        try:
            import chromadb
        except ImportError as exc:
            raise ImportError(
                "chromadb est requis (pip install chromadb). "
                "Voir requirements_rag.txt"
            ) from exc

        self._persist_dir = persist_dir or config.chroma_persist_dir
        self._collection_name = collection_name or config.chroma_collection

        self._client = chromadb.PersistentClient(path=self._persist_dir)
        self._collection = self._get_or_recreate_collection()

    def _get_or_recreate_collection(self):
        """
        Récupère la collection existante ou en crée une nouvelle.
        Si la collection existe mais avec une dimension d'embedding
        incompatible (ex: 32 vs 1024 pour BGE-M3), on la supprime
        et on la recrée pour éviter l'erreur InvalidArgumentError.
        """
        import chromadb

        try:
            collection = self._client.get_collection(
                name=self._collection_name,
            )
            # Vérifier la dimension : on teste avec un petit vecteur factice
            # Si la collection est vide, pas de problème
            count = collection.count()
            if count == 0:
                return self._client.get_or_create_collection(
                    name=self._collection_name,
                    metadata={"hnsw:space": "cosine"},
                )

            # Tester la compatibilité de dimension avec un vecteur test
            # BGE-M3 = 1024 dimensions
            test_dim = 1024
            try:
                collection.query(
                    query_embeddings=[[0.0] * test_dim],
                    n_results=1,
                )
                return collection
            except Exception:
                # Dimension incompatible — on supprime et recrée
                print(f"[vector_store] Dimension incompatible détectée pour "
                      f"'{self._collection_name}'. Suppression et recréation…")
                self._client.delete_collection(name=self._collection_name)
                return self._client.get_or_create_collection(
                    name=self._collection_name,
                    metadata={"hnsw:space": "cosine"},
                )

        except Exception:
            # Collection n'existe pas encore — la créer
            return self._client.get_or_create_collection(
                name=self._collection_name,
                metadata={"hnsw:space": "cosine"},
            )

    def add(self, ids, texts, embeddings, metadatas) -> None:
        # Chroma exige des metadatas "scalaires" (pas de None/bool imbriqué
        # complexe) — on s'assure ici que tout est bien sérialisable.
        clean_metadatas = [
            {k: v for k, v in m.items() if v is not None} for m in metadatas
        ]
        self._collection.upsert(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=clean_metadatas,
        )

    def query(self, query_embedding, top_k, where=None) -> List[Dict]:
        result = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where,
        )

        output = []
        ids = result.get("ids", [[]])[0]
        docs = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]

        for _id, doc, meta, dist in zip(ids, docs, metadatas, distances):
            # Chroma retourne une distance cosine (0 = identique). On la
            # convertit en score de similarité 0..1 pour simplifier l'usage.
            similarity = max(0.0, 1.0 - dist)
            output.append(
                {"id": _id, "text": doc, "metadata": meta, "score": similarity}
            )

        return output

    def count(self) -> int:
        return self._collection.count()

    def delete_by_source(self, source: str) -> None:
        self._collection.delete(where={"source": source})


# ---------------------------------------------------------------------------
# Placeholders de migration (non implémentés dans le MVP hackathon,
# volontairement laissés en commentaire pour montrer le chemin d'évolution
# mentionné au §13/§14 du cahier des charges : SQLite -> PostgreSQL,
# et vector store -> pgvector / Qdrant).
# ---------------------------------------------------------------------------
#
# class PgVectorStore(VectorStoreBackend):
#     """Migration future : PostgreSQL + extension pgvector.
#     Utiliser psycopg2 / SQLAlchemy avec une colonne `embedding vector(1024)`
#     (BGE-M3 produit des vecteurs de dimension 1024) et un index ivfflat.
#     """
#     def __init__(self, dsn: str = None):
#         self._dsn = dsn or config.postgres_dsn
#         ...
#
# class QdrantStore(VectorStoreBackend):
#     """Migration future : Qdrant (via qdrant-client), utile si le volume
#     de documents augmente fortement ou si un déploiement multi-instance
#     est nécessaire."""
#     def __init__(self, url: str = None):
#         self._url = url or config.qdrant_url
#         ...


def get_vector_store() -> VectorStoreBackend:
    """Factory : retourne le backend configuré via RAG_VECTOR_BACKEND."""
    backend = config.vector_backend.lower()

    if backend == "chroma":
        return ChromaVectorStore()

    raise NotImplementedError(
        f"Backend vectoriel '{backend}' non implémenté dans ce MVP. "
        "Backends prévus pour une V2 : 'pgvector', 'qdrant'."
    )
