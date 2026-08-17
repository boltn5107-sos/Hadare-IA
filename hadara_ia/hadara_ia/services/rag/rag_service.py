"""
RAGService — point d'entrée unique du module RAG pour le reste de
l'application Flask (routes/services de Hadara IA).

Exemple d'intégration dans une route Flask :

    from services.rag.rag_service import RAGService
    rag = RAGService()

    @app.route("/api/assistant", methods=["POST"])
    def assistant():
        question = request.json.get("question", "")
        result = rag.answer(question)
        return jsonify(result)
"""

import time
from typing import Dict, List, Optional

from .chunker import chunk_document
from .config import config
from .document_loader import load_directory, load_document
from .embeddings import embedding_service
from .generator import generate_answer
from .retriever import get_retriever
from .vector_store import get_vector_store


class RAGService:
    def __init__(self):
        self._store = get_vector_store()
        self._embedder = embedding_service
        self._retriever = get_retriever()

    # ------------------------------------------------------------------
    # Ingestion
    # ------------------------------------------------------------------
    def ingest_document(
        self,
        path: str,
        official: bool = False,
        validated_by: Optional[str] = None,
    ) -> int:
        """Ingère un seul fichier. Retourne le nombre de chunks indexés."""
        document = load_document(path, official=official, validated_by=validated_by)
        return self._ingest_loaded_documents([document])

    def ingest_path(
        self,
        directory: str,
        official: bool = False,
        validated_by: Optional[str] = None,
    ) -> int:
        """Ingère tous les documents supportés d'un dossier (récursif)."""
        documents = load_directory(directory, official=official, validated_by=validated_by)
        return self._ingest_loaded_documents(documents)

    def _ingest_loaded_documents(self, documents: List[Dict]) -> int:
        total_chunks = 0
        for document in documents:
            chunks = chunk_document(document)
            if not chunks:
                continue

            # Réindexation propre : on supprime les anciens chunks de ce
            # document avant d'ajouter les nouveaux (évite les doublons
            # si le document est ré-ingéré après mise à jour).
            source = document["metadata"].get("source")
            if source:
                self._store.delete_by_source(source)

            texts = [c["text"] for c in chunks]
            ids = [c["id"] for c in chunks]
            metadatas = [c["metadata"] for c in chunks]

            embeddings = self._embedder.embed_documents(texts)
            self._store.add(ids=ids, texts=texts, embeddings=embeddings, metadatas=metadatas)

            total_chunks += len(chunks)

        return total_chunks

    def reindex_document(self, path: str, official: bool = False) -> int:
        """Alias explicite pour ré-indexer un document mis à jour."""
        return self.ingest_document(path, official=official)

    # ------------------------------------------------------------------
    # Question / réponse
    # ------------------------------------------------------------------
    def answer(
        self,
        question: str,
        top_k: int = None,
        where: Optional[Dict] = None,
    ) -> Dict:
        """
        Retourne :
            {
                "question": str,
                "answer": str,
                "sources": [{"title", "source", "official", "score"}],
                "elapsed_ms": int,
            }
        """
        start = time.time()

        passages = self._retriever.retrieve(question, top_k=top_k, where=where)
        answer_text = generate_answer(question, passages)

        sources = [
            {
                "title": p["metadata"].get("title"),
                "source": p["metadata"].get("source"),
                "official": bool(p["metadata"].get("official")),
                "score": round(p.get("adjusted_score", p["score"]), 3),
            }
            for p in passages
        ]

        elapsed_ms = int((time.time() - start) * 1000)

        return {
            "question": question,
            "answer": answer_text,
            "sources": sources,
            "elapsed_ms": elapsed_ms,
        }

    # ------------------------------------------------------------------
    # Utilitaires
    # ------------------------------------------------------------------
    def document_count(self) -> int:
        return self._store.count()
