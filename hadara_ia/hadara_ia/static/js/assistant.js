(function () {
  const messagesEl = document.getElementById('chatMessages');
  const formEl = document.getElementById('chatForm');
  const inputEl = document.getElementById('chatInput');
  const suggestionsEl = document.getElementById('chatSuggestions');

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  function addUserMessage(text) {
    const el = document.createElement('div');
    el.className = 'msg msg-user';
    el.textContent = text;
    messagesEl.appendChild(el);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function addTypingIndicator() {
    const el = document.createElement('div');
    el.className = 'msg msg-assistant';
    el.id = 'typingIndicator';
    el.innerHTML = '<span class="typing-dots"><span></span><span></span><span></span></span>';
    messagesEl.appendChild(el);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function removeTypingIndicator() {
    const el = document.getElementById('typingIndicator');
    if (el) el.remove();
  }

  function addAssistantMessage(answer, sources) {
    const el = document.createElement('div');
    el.className = 'msg msg-assistant';

    let html = escapeHtml(answer).replace(/\n/g, '<br>');

    if (sources && sources.length) {
      html += '<div class="msg-sources">Sources : ';
      html += sources
        .map((s) => {
          const officialTag = s.official ? '<span class="badge badge-official">officielle</span>' : '';
          return `${escapeHtml(s.title || s.source || 'document')}${officialTag}`;
        })
        .join(', ');
      html += '</div>';
    }

    el.innerHTML = html;
    messagesEl.appendChild(el);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  async function askQuestion(question) {
    if (!question) return;

    addUserMessage(question);
    addTypingIndicator();
    inputEl.value = '';

    try {
      const res = await fetch('/api/assistant', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      });
      const data = await res.json();

      removeTypingIndicator();

      if (!res.ok) {
        addAssistantMessage(data.error || "Une erreur est survenue.", []);
        return;
      }

      addAssistantMessage(data.answer, data.sources || []);
    } catch (err) {
      removeTypingIndicator();
      addAssistantMessage("Impossible de contacter l'assistant pour le moment. Merci de réessayer.", []);
    }
  }

  formEl.addEventListener('submit', (e) => {
    e.preventDefault();
    askQuestion(inputEl.value.trim());
  });

  suggestionsEl.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-question]');
    if (btn) askQuestion(btn.dataset.question);
  });

  if (window.HADARA_INITIAL_QUESTION) {
    askQuestion(window.HADARA_INITIAL_QUESTION);
  }
})();
