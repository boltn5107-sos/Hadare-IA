"""
Génération de la réponse finale via le LLM configuré dans .env.

Règle essentielle (cahier des charges §4.2) :
    « L'IA ne doit pas présenter comme certaines des informations
      qu'elle ne possède pas. »

Le prompt système impose donc au LLM de :
  1. répondre UNIQUEMENT à partir des passages fournis en contexte ;
  2. dire explicitement qu'il ne sait pas si le contexte ne contient
     pas la réponse (jamais d'invention) ;
  3. toujours indiquer les sources utilisées.

Aucune clé API n'est en dur ici : `config.llm_api_key` provient de .env
(voir config.py / .env.example).
"""

from typing import Dict, List, Optional

from .config import config

SYSTEM_PROMPT = """Tu es Hadara IA, l'assistant officiel des pèlerins à Tivaouane.

RÈGLES STRICTES :
1. Réponds UNIQUEMENT à partir des passages fournis dans le contexte ci-dessous.
2. Si le contexte ne permet pas de répondre avec certitude, dis clairement
   que tu ne disposes pas de cette information — ne l'invente jamais,
   en particulier pour tout sujet religieux ou institutionnel lié à la
   Hadara, aux dahiras ou au Gamou.
3. Réponds toujours en français, de façon claire, respectueuse et concise.
4. À la fin de ta réponse, indique les sources utilisées sous la forme :
   "Sources : [titre1], [titre2]".
5. Priorise et signale explicitement les informations provenant de
   sources officielles/validées lorsque c'est pertinent.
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
        "Réponds en respectant strictement les règles définies dans le "
        "système, en te basant uniquement sur le contexte ci-dessus."
    )


def _call_anthropic(prompt: str) -> str:
    try:
        import anthropic
    except ImportError as exc:
        raise ImportError(
            "Le package 'anthropic' est requis pour LLM_PROVIDER=anthropic "
            "(pip install anthropic)"
        ) from exc

    if not config.llm_api_key:
        raise RuntimeError(
            "LLM_API_KEY manquant dans .env — aucune clé API ne doit être "
            "codée en dur dans le code source."
        )

    client = anthropic.Anthropic(api_key=config.llm_api_key)
    response = client.messages.create(
        model=config.llm_model,
        max_tokens=config.llm_max_tokens,
        temperature=config.llm_temperature,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(
        block.text for block in response.content if getattr(block, "type", "") == "text"
    )


def _call_openai_compatible(prompt: str) -> str:
    """
    Fallback générique pour tout fournisseur exposant une API compatible
    OpenAI (utile si LLM_PROVIDER=openai ou un LLM auto-hébergé).
    """
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise ImportError(
            "Le package 'openai' est requis pour LLM_PROVIDER=openai "
            "(pip install openai)"
        ) from exc

    if not config.llm_api_key:
        raise RuntimeError("LLM_API_KEY manquant dans .env")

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


def generate_answer(question: str, passages: List[Dict]) -> str:
    """
    Génère la réponse finale à partir des passages récupérés.
    Si aucun passage pertinent n'a été trouvé, retourne directement un
    message honnête sans appeler le LLM inutilement.
    """
    if not passages:
        if config.refuse_if_no_context:
            return (
                "Je n'ai pas trouvé d'information fiable à ce sujet dans "
                "ma base documentaire actuelle. Je préfère ne pas répondre "
                "plutôt que de te donner une information incertaine — "
                "n'hésite pas à demander à un bénévole sur place."
            )

    prompt = build_prompt(question, passages)

    if config.llm_provider.lower() == "anthropic":
        return _call_anthropic(prompt)
    elif config.llm_provider.lower() in ("openai", "openai_compatible"):
        return _call_openai_compatible(prompt)

    raise NotImplementedError(
        f"LLM_PROVIDER='{config.llm_provider}' non supporté. "
        "Valeurs supportées dans ce MVP : 'anthropic', 'openai'."
    )
