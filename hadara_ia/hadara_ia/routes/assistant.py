import logging

from flask import Blueprint, jsonify, render_template, request, current_app

log = logging.getLogger(__name__)

assistant_bp = Blueprint("assistant", __name__)

_rag_service = None


def get_rag_service():
    """Instanciation paresseuse : le modèle d'embedding n'est chargé
    qu'au premier appel réel à l'assistant, pas au démarrage de l'app."""
    global _rag_service
    if _rag_service is None:
        from services.rag.rag_service import RAGService
        _rag_service = RAGService()
    return _rag_service


@assistant_bp.route("/assistant")
def assistant_page():
    suggestions = [
        "Où se trouve la Grande Mosquée ?",
        "Où trouver un point d'assistance ?",
        "Quel est le programme du Gamou ?",
        "Je veux découvrir la Hadara.",
        "Que sont les dahiras ?",
        "Comment se déplacer pendant le Gamou ?",
        "Où se trouve un point d'eau ?",
        "Quelles sont les consignes de sécurité ?",
    ]

    # Vérifier si des documents sont indexés (pour afficher un hint)
    doc_count = 0
    try:
        rag = get_rag_service()
        doc_count = rag.document_count()
    except Exception:
        pass

    return render_template(
        "assistant.html",
        suggestions=suggestions,
        doc_count=doc_count,
    )


@assistant_bp.route("/api/assistant", methods=["POST"])
def ask_assistant():
    payload = request.get_json(silent=True) or {}
    question = (payload.get("question") or "").strip()

    if not question:
        return jsonify({"error": "La question est vide."}), 400

    max_len = current_app.config.get("ASSISTANT_MAX_QUESTION_LENGTH", 500)
    if len(question) > max_len:
        return jsonify({"error": f"Question trop longue ({max_len} caractères max)."}), 400

    try:
        rag = get_rag_service()
        result = rag.answer(question)
        return jsonify(result)
    except Exception as exc:
        log.exception("Erreur assistant RAG")
        # Même en cas d'erreur critique, on retourne un message utile
        return jsonify(
            {
                "question": question,
                "answer": (
                    "Le service assistant rencontre un problème technique. "
                    "Merci de réessayer ou de t'adresser à un bénévole sur place."
                ),
                "sources": [],
                "error": str(exc) if current_app.debug else None,
            }
        ), 200


@assistant_bp.route("/api/assistant/status")
def assistant_status():
    """Diagnostic : vérifie l'état du RAG (nombre de docs, ChromaDB OK)."""
    try:
        rag = get_rag_service()
        count = rag.document_count()
        return jsonify({
            "status": "ok",
            "chromadb_chunks": count,
            "message": f"{count} chunks disponibles dans la base documentaire.",
        })
    except Exception as exc:
        return jsonify({
            "status": "error",
            "chromadb_chunks": 0,
            "message": f"Erreur : {exc}",
        }), 500
