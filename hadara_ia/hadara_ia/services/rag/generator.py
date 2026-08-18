"""
Génération de la réponse finale.

PHILOSOPHIE :
    La base documentaire (ChromaDB) est la source PRIMAIRE de réponses.
    Le LLM (Anthropic/OpenAI) est un OUTIL COMPLÉMENTAIRE optionnel qui
    reformule les passages récupérés pour les rendre plus lisibles.

    → Même sans LLM, l'assistant répond avec les extraits ChromaDB.
    → Même hors-ligne, l'assistant fonctionne tant que les documents
      sont indexés dans ChromaDB.

Règle essentielle (cahier des charges §4.2) :
    « L'IA ne doit pas présenter comme certaines des informations
      qu'elle ne possède pas. »
"""

import logging
import re
from typing import Dict, List, Optional

from .config import config

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """Tu es Hadara IA, l'assistant officiel des pèlerins à Tivaouane.

RÈGLES STRICTES :
1. Réponds UNIQUEMENT à partir des passages fournis dans le contexte ci-dessous.
2. Si le contexte ne permet pas de répondre avec certitude, dis clairement
   que tu ne disposes pas de cette information — ne l'invente jamais.
3. Réponds toujours en français, de façon claire, respectueuse et concise.
4. Indique les sources utilisées.
5. Priorise les informations provenant de sources officielles/validées.
"""


def _build_context_block(passages: List[Dict]) -> str:
    blocks = []
    for i, p in enumerate(passages, start=1):
        meta = p["metadata"]
        title = meta.get("title", meta.get("source", f"document {i}"))
        official_tag = " [SOURCE OFFICIELLE]" if meta.get("official") else ""
        blocks.append(f"[Passage {i} — {title}{official_tag}]\n{p['text']}")
    return "\n\n".join(blocks)


def build_prompt(question: str, passages: List[Dict]) -> str:
    context_block = _build_context_block(passages)
    return (
        f"Contexte disponible :\n\n{context_block}\n\n"
        f"---\n\nQuestion du pèlerin : {question}\n\n"
        "Réponds en te basant uniquement sur le contexte ci-dessus."
    )


# ── Appels LLM (optionnels, peuvent échouer) ──────────────────────────


def _call_anthropic(prompt: str) -> str:
    import anthropic
    if not config.llm_api_key:
        raise RuntimeError("LLM_API_KEY manquant")
    client = anthropic.Anthropic(api_key=config.llm_api_key)
    response = client.messages.create(
        model=config.llm_model,
        max_tokens=config.llm_max_tokens,
        temperature=config.llm_temperature,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(
        block.text for block in response.content
        if getattr(block, "type", "") == "text"
    )


def _call_openai_compatible(prompt: str) -> str:
    from openai import OpenAI
    if not config.llm_api_key:
        raise RuntimeError("LLM_API_KEY manquant")
    client = OpenAI(api_key=config.llm_api_key)
    response = client.chat.completions.create(
        model=config.llm_model,
        temperature=config.llm_temperature,
        max_tokens=config.llm_max_tokens,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    )
    return response.choices[0].message.content


def _try_llm(prompt: str) -> Optional[str]:
    """Tente d'appeler le LLM. Retourne la réponse ou None si échec."""
    if not config.llm_api_key:
        return None
    try:
        provider = config.llm_provider.lower()
        if provider == "anthropic":
            return _call_anthropic(prompt)
        elif provider in ("openai", "openai_compatible"):
            return _call_openai_compatible(prompt)
    except Exception as exc:
        log.warning("Appel LLM échoué (%s), repli sur ChromaDB.", exc)
        return None
    return None


# ── Réponse depuis ChromaDB (TOUJOURS disponible) ─────────────────────


def _strip_md(text: str) -> str:
    """Enlève les artefacts markdown des extraits pour un rendu propre."""
    text = re.sub(r'^#{1,3}\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
    text = re.sub(r'\*(.+?)\*', r'\1', text)
    text = re.sub(r'^\s*[-*]\s+', '• ', text, flags=re.MULTILINE)
    text = re.sub(r'_{3,}', '', text)
    return text.strip()


def _build_answer_from_passages(question: str, passages: List[Dict]) -> str:
    """
    Construit une réponse lisible à partir des passages récupérés
    dans ChromaDB. C'est la source primaire — fonctionne hors-ligne.
    """
    if not passages:
        return (
            "Je n'ai pas trouvé d'information fiable à ce sujet dans "
            "ma base documentaire. Je préfère ne pas répondre plutôt "
            "que de te donner une information incertaine — "
            "n'hésite pas à demander à un bénévole sur place."
        )

    blocks = []
    for i, p in enumerate(passages, start=1):
        meta = p["metadata"]
        title = meta.get("title", "document")
        official_tag = " (source officielle)" if meta.get("official") else ""
        text = _strip_md(p["text"])
        # Garder un extrait suffisamment long pour être utile
        if len(text) > 400:
            text = text[:400] + "..."
        blocks.append(f"**{title}**{official_tag}\n{text}")

    sources_list = []
    seen = set()
    for p in passages:
        title = p["metadata"].get("title", "document")
        if title not in seen:
            seen.add(title)
            sources_list.append(title)

    sources_str = ", ".join(sources_list) if sources_list else ""

    answer = (
        "Voici ce que j'ai trouvé dans ma base documentaire :\n\n"
        + "\n\n".join(blocks)
    )
    if sources_str:
        answer += f"\n\nSources : {sources_str}"
    return answer


# ── Point d'entrée principal ──────────────────────────────────────────


def generate_answer(question: str, passages: List[Dict]) -> str:
    """
    Génère la réponse.

    ORDRE DE PRIORITÉ :
      1. Passages ChromaDB → toujours utilisé comme base de la réponse
      2. LLM → essayé pour reformuler ; si échec, on garde la réponse DB
      3. Aucun passage → message honnête "je ne sais pas"
    """
    # Étape 1 : Construire la réponse depuis ChromaDB (TOUJOURS)
    db_answer = _build_answer_from_passages(question, passages)

    # Si aucun passage, pas la peine d'appeler le LLM
    if not passages:
        return db_answer

    # Étape 2 : Essayer d'améliorer avec le LLM (optionnel)
    llm_answer = _try_llm(build_prompt(question, passages))
    if llm_answer:
        return llm_answer

    # Étape 3 : Retourner la réponse ChromaDB
    return db_answer
