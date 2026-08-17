"""
Chargement des documents sources pour le RAG.

Formats supportés : PDF, TXT, Markdown (.md), HTML (.html/.htm).

Chaque document chargé produit un dictionnaire :

    {
        "content": "texte brut extrait",
        "metadata": {
            "source": "chemin/ou/url",
            "title": "titre déduit",
            "source_type": "pdf" | "txt" | "md" | "html",
            "official": True/False,   # source officielle/validée ou non
            "validated_by": "..." ,    # optionnel
        }
    }

La distinction "official" sert au retriever pour prioriser les sources
officielles et validées sur Tivaouane / la Hadara / le Gamou
(cf. cahier des charges §4.2 et consigne RAG).
"""

import os
from pathlib import Path
from typing import Dict, List, Optional

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".markdown", ".html", ".htm"}


def _load_txt_or_md(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _load_html(path: Path) -> str:
    try:
        from bs4 import BeautifulSoup
    except ImportError as exc:
        raise ImportError(
            "beautifulsoup4 est requis pour charger les fichiers HTML "
            "(pip install beautifulsoup4)"
        ) from exc

    raw = path.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(raw, "html.parser")

    # Supprime scripts/styles pour ne garder que le texte utile
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()

    text = soup.get_text(separator="\n")
    # Compacte les lignes vides multiples
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def _load_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ImportError(
            "pypdf est requis pour charger les fichiers PDF (pip install pypdf)"
        ) from exc

    reader = PdfReader(str(path))
    pages_text = []
    for page in reader.pages:
        extracted = page.extract_text() or ""
        if extracted.strip():
            pages_text.append(extracted)
    return "\n\n".join(pages_text)


def load_document(
    path: str,
    official: bool = False,
    validated_by: Optional[str] = None,
    extra_metadata: Optional[Dict] = None,
) -> Dict:
    """
    Charge un seul fichier et retourne {"content": ..., "metadata": ...}.

    `official=True` doit être utilisé pour les documents provenant de
    sources officielles/validées (dahiras reconnues, communication
    officielle du comité d'organisation, textes validés sur la Hadara,
    programme officiel du Gamou, etc.).
    """
    p = Path(path)
    ext = p.suffix.lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Format non supporté : {ext} ({path})")

    if ext == ".pdf":
        content = _load_pdf(p)
        source_type = "pdf"
    elif ext in (".html", ".htm"):
        content = _load_html(p)
        source_type = "html"
    elif ext in (".md", ".markdown"):
        content = _load_txt_or_md(p)
        source_type = "md"
    else:
        content = _load_txt_or_md(p)
        source_type = "txt"

    metadata = {
        "source": str(p),
        "title": p.stem,
        "source_type": source_type,
        "official": bool(official),
    }
    if validated_by:
        metadata["validated_by"] = validated_by
    if extra_metadata:
        metadata.update(extra_metadata)

    return {"content": content, "metadata": metadata}


def load_directory(
    directory: str,
    official: bool = False,
    validated_by: Optional[str] = None,
) -> List[Dict]:
    """
    Charge récursivement tous les fichiers supportés d'un dossier.

    Convention recommandée pour marquer les sources officielles :
    placer les documents validés dans un sous-dossier `official/`
    (ex: data/documents/official/, data/documents/community/) et
    appeler load_directory séparément avec official=True / False.
    """
    directory_path = Path(directory)
    if not directory_path.is_dir():
        raise NotADirectoryError(f"{directory} n'est pas un dossier valide")

    documents = []
    for root, _dirs, files in os.walk(directory_path):
        for filename in files:
            file_path = Path(root) / filename
            if file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                try:
                    doc = load_document(
                        str(file_path),
                        official=official,
                        validated_by=validated_by,
                    )
                    if doc["content"].strip():
                        documents.append(doc)
                except (ImportError, ValueError) as exc:
                    print(f"[document_loader] Ignoré ({file_path}) : {exc}")

    return documents
