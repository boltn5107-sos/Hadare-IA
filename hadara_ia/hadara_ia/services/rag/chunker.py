"""
Découpage (chunking) des documents en passages exploitables par le RAG.

Stratégie simple, adaptée au hackathon :
- découpage par paragraphes/phrases pour ne pas couper au milieu d'une idée ;
- taille cible en caractères (config.chunk_size) ;
- chevauchement entre chunks (config.chunk_overlap) pour ne pas perdre
  de contexte à la frontière de deux chunks.
"""

import re
import hashlib
from typing import Dict, List

from .config import config

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _split_into_sentences(text: str) -> List[str]:
    # Découpe d'abord par paragraphes puis par phrases pour préserver
    # un minimum de structure sémantique.
    paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    sentences = []
    for para in paragraphs:
        sentences.extend(_SENTENCE_SPLIT_RE.split(para))
    return [s.strip() for s in sentences if s.strip()]


def chunk_text(
    text: str,
    chunk_size: int = None,
    chunk_overlap: int = None,
) -> List[str]:
    """Découpe un texte brut en une liste de chunks avec chevauchement."""
    chunk_size = chunk_size or config.chunk_size
    chunk_overlap = chunk_overlap or config.chunk_overlap

    sentences = _split_into_sentences(text)
    if not sentences:
        return []

    chunks: List[str] = []
    current = ""

    for sentence in sentences:
        candidate = f"{current} {sentence}".strip() if current else sentence

        if len(candidate) <= chunk_size:
            current = candidate
            continue

        if current:
            chunks.append(current)

        # Démarre le chunk suivant avec le chevauchement (fin du chunk précédent)
        overlap_text = current[-chunk_overlap:] if current else ""
        current = f"{overlap_text} {sentence}".strip()

        # Cas extrême : une seule phrase dépasse déjà chunk_size
        while len(current) > chunk_size:
            chunks.append(current[:chunk_size])
            current = current[chunk_size - chunk_overlap:]

    if current:
        chunks.append(current)

    return chunks


def chunk_document(document: Dict) -> List[Dict]:
    """
    Découpe un document {"content", "metadata"} en une liste de chunks
    prêts à être indexés, chacun avec un id stable et ses métadonnées.

    Retourne une liste de :
        {
            "id": "sha1(source)-0001",
            "text": "...",
            "metadata": {..., "chunk_index": 0, "chunk_count": N}
        }
    """
    content = document["content"]
    metadata = document["metadata"]
    source = metadata.get("source", "unknown")

    raw_chunks = chunk_text(content)
    chunk_count = len(raw_chunks)

    doc_hash = hashlib.sha1(source.encode("utf-8")).hexdigest()[:10]

    results = []
    for idx, chunk in enumerate(raw_chunks):
        chunk_id = f"{doc_hash}-{idx:04d}"
        chunk_metadata = dict(metadata)
        chunk_metadata["chunk_index"] = idx
        chunk_metadata["chunk_count"] = chunk_count
        results.append({"id": chunk_id, "text": chunk, "metadata": chunk_metadata})

    return results
