(function () {
  const messagesEl = document.getElementById('chatMessages');
  const formEl = document.getElementById('chatForm');
  const inputEl = document.getElementById('chatInput');
  const suggestionsEl = document.getElementById('chatSuggestions');
  const sendBtn = document.getElementById('sendBtn');
  const sendText = sendBtn ? sendBtn.querySelector('.send-text') : null;

  /* ------------------------------------------------------------------ */
  /* Typewriter configuration                                           */
  /* ------------------------------------------------------------------ */
  const TYPE_SPEED        = 12;   /* ms per character */
  const TYPE_CHUNK_SIZE   = 3;    /* characters typed per frame */
  const TYPE_START_DELAY  = 400;  /* ms before typing begins */

  let isTyping = false;
  let abortTyping = false;

  /* ------------------------------------------------------------------ */
  /* Helpers                                                            */
  /* ------------------------------------------------------------------ */
  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  /** Convert markdown-like syntax into clean HTML. */
  function formatText(raw) {
    let text = escapeHtml(raw);

    // --- Headers: ### / ## / # title → strong ---
    text = text.replace(/^#{1,3}\s+(.+)$/gm, '<strong>$1</strong>');

    // --- Bold: **text** ---
    text = text.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');

    // --- Italic: *text* (single *) ---
    text = text.replace(/(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)/g, '<em>$1</em>');

    // --- Horizontal rule: --- or *** or ___ (3+) ---
    text = text.replace(/^[\-\*\_]{3,}\s*$/gm, '<hr>');

    // --- Unordered list: - item or * item ---
    text = text.replace(/^\s*[\-\*]\s+(.+)$/gm, '<li>$1</li>');

    // --- Ordered list: 1. item ---
    text = text.replace(/^\s*\d+\.\s+(.+)$/gm, '<li>$1</li>');

    // --- Wrap consecutive <li> in <ul> ---
    text = text.replace(/((?:<li>.*?<\/li>\s*)+)/g, '<ul class="msg-list">$1</ul>');

    // --- Stray bold markers stuck together ---
    text = text.replace(/<\/strong>\s*<strong>/g, ' ');

    // --- Line breaks ---
    text = text.replace(/\n/g, '<br>');

    // --- Clean orphaned <br> next to block elements ---
    text = text.replace(/<br>\s*(<hr>|<ul|<\/ul>)/g, '$1');
    text = text.replace(/(<hr>|<ul>|<\/ul>)\s*<br>/g, '$1');

    // --- Remove trailing/leading stray * or # left unmatched ---
    text = text.replace(/\s*([*#])\s*(<br>|$)/g, '$2');

    return text;
  }

  /* ------------------------------------------------------------------ */
  /* Message rendering                                                  */
  /* ------------------------------------------------------------------ */
  function addUserMessage(text) {
    const el = document.createElement('div');
    el.className = 'msg msg-user';
    el.innerHTML = `
      <div class="msg-avatar msg-avatar--user">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
          <circle cx="12" cy="7" r="4"/>
        </svg>
      </div>
      <div class="msg-body">
        <div class="msg-content">${escapeHtml(text)}</div>
      </div>
    `;
    messagesEl.appendChild(el);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function addTypingIndicator() {
    const el = document.createElement('div');
    el.className = 'msg msg-assistant msg--typing';
    el.id = 'typingIndicator';
    el.innerHTML = `
      <div class="msg-avatar msg-avatar--assistant">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M12 2a7 7 0 0 1 7 7c0 2.38-1.19 4.47-3 5.74V17a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2v-2.26C6.19 13.47 5 11.38 5 9a7 7 0 0 1 7-7z"/>
          <path d="M9 22v-1"/><path d="M15 22v-1"/>
          <path d="M9 9h.01"/><path d="M15 9h.01"/>
        </svg>
      </div>
      <div class="msg-body">
        <div class="msg-name">Hadara IA</div>
        <div class="msg-content">
          <span class="typing-dots"><span></span><span></span><span></span></span>
        </div>
      </div>
    `;
    messagesEl.appendChild(el);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return el;
  }

  function removeTypingIndicator() {
    const el = document.getElementById('typingIndicator');
    if (el) el.remove();
  }

  /**
   * Build a structured assistant message element (without typing).
   */
  function buildAssistantMessageEl(answer, sources, elapsedMs) {
    const el = document.createElement('div');
    el.className = 'msg msg-assistant msg--structured';

    let sourcesHtml = '';
    if (sources && sources.length) {
      const items = sources.map((s) => {
        const officialTag = s.official
          ? '<span class="badge badge-official">officielle</span>'
          : '';
        const title = escapeHtml(s.title || s.source || 'document');
        return `<li class="source-item">${title} ${officialTag}</li>`;
      }).join('');
      sourcesHtml = `
        <div class="msg-sources">
          <div class="sources-header">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
              <polyline points="14 2 14 8 20 8"/>
            </svg>
            Sources documentaires
          </div>
          <ul class="sources-list">${items}</ul>
        </div>
      `;
    }

    const timeLabel = elapsedMs
      ? `<span class="msg-time">${elapsedMs} ms</span>`
      : '';

    el.innerHTML = `
      <div class="msg-avatar msg-avatar--assistant">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M12 2a7 7 0 0 1 7 7c0 2.38-1.19 4.47-3 5.74V17a2 2 0 0 1-2 2h-4a2 2 0 0 1-2-2v-2.26C6.19 13.47 5 11.38 5 9a7 7 0 0 1 7-7z"/>
          <path d="M9 22v-1"/><path d="M15 22v-1"/>
          <path d="M9 9h.01"/><path d="M15 9h.01"/>
        </svg>
      </div>
      <div class="msg-body">
        <div class="msg-header">
          <span class="msg-name">Hadara IA</span>
          ${timeLabel}
        </div>
        <div class="msg-content" id="msgContent"></div>
        ${sourcesHtml}
      </div>
    `;

    return el;
  }

  /* ------------------------------------------------------------------ */
  /* Typewriter effect                                                  */
  /* ------------------------------------------------------------------ */
  function typewriterEffect(containerEl, fullHtml, callback) {
    /* We type plain text, then replace with formatted HTML at the end.
       To avoid HTML injection during typing, we type raw text first. */
    const rawText = containerEl.getAttribute('data-raw-text') || '';

    isTyping = true;
    abortTyping = false;
    containerEl.setAttribute('data-typing-active', 'true');
    containerEl.removeAttribute('data-typing-done');

    let idx = 0;
    const totalChars = rawText.length;

    function finishTyping() {
      containerEl.innerHTML = formatText(rawText);
      containerEl.setAttribute('data-typing-done', 'true');
      containerEl.removeAttribute('data-typing-active');
      isTyping = false;
      if (callback) callback();
    }

    function typeNextChunk() {
      if (abortTyping) {
        finishTyping();
        return;
      }

      idx = Math.min(idx + TYPE_CHUNK_SIZE, totalChars);
      const visible = rawText.substring(0, idx);
      containerEl.innerHTML = formatText(visible);

      /* Keep scroll pinned to bottom */
      messagesEl.scrollTop = messagesEl.scrollHeight;

      if (idx < totalChars) {
        setTimeout(typeNextChunk, TYPE_SPEED);
      } else {
        finishTyping();
      }
    }

    setTimeout(typeNextChunk, TYPE_START_DELAY);
  }

  /* ------------------------------------------------------------------ */
  /* Main ask flow                                                      */
  /* ------------------------------------------------------------------ */
  let firstInteraction = true;

  async function askQuestion(question) {
    if (!question || isTyping) return;

    /* Hide suggestions after first question */
    if (firstInteraction) {
      suggestionsEl.style.display = 'none';
      firstInteraction = false;
    }

    addUserMessage(question);
    inputEl.value = '';
    inputEl.focus();

    /* Show typing indicator while waiting for API */
    addTypingIndicator();
    setSendEnabled(false);

    try {
      const res = await fetch('/api/assistant', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      });
      const data = await res.json();

      removeTypingIndicator();

      if (!res.ok) {
        addErrorMessage(data.error || "Une erreur est survenue.");
        return;
      }

      /* Build structured message */
      const el = buildAssistantMessageEl(
        data.answer,
        data.sources || [],
        data.elapsed_ms
      );
      messagesEl.appendChild(el);

      /* Store raw text for typewriter */
      const contentEl = el.querySelector('.msg-content');
      contentEl.setAttribute('data-raw-text', data.answer || '');

      /* Run typewriter effect */
      typewriterEffect(contentEl, data.answer, () => {
        setSendEnabled(true);
      });

    } catch (err) {
      removeTypingIndicator();
      addErrorMessage("Impossible de contacter l'assistant. Merci de réessayer.");
      setSendEnabled(true);
    }
  }

  function addErrorMessage(text) {
    const el = document.createElement('div');
    el.className = 'msg msg-assistant msg--error';
    el.innerHTML = `
      <div class="msg-avatar msg-avatar--error">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <circle cx="12" cy="12" r="10"/>
          <line x1="12" y1="8" x2="12" y2="12"/>
          <line x1="12" y1="16" x2="12.01" y2="16"/>
        </svg>
      </div>
      <div class="msg-body">
        <div class="msg-name">Erreur</div>
        <div class="msg-content">${escapeHtml(text)}</div>
      </div>
    `;
    messagesEl.appendChild(el);
    messagesEl.scrollTop = messagesEl.scrollHeight;
  }

  function setSendEnabled(enabled) {
    if (!sendBtn) return;
    sendBtn.disabled = !enabled;
    if (sendText) sendText.textContent = enabled ? 'Envoyer' : 'Recherche…';
  }

  /* ------------------------------------------------------------------ */
  /* Skip typing on click                                               */
  /* ------------------------------------------------------------------ */
  messagesEl.addEventListener('click', (e) => {
    if (isTyping && !e.target.closest('.msg-sources')) {
      abortTyping = true;
    }
  });

  /* ------------------------------------------------------------------ */
  /* Events                                                             */
  /* ------------------------------------------------------------------ */
  formEl.addEventListener('submit', (e) => {
    e.preventDefault();
    askQuestion(inputEl.value.trim());
  });

  suggestionsEl.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-question]');
    if (btn) askQuestion(btn.dataset.question);
  });

  /* Enter key (without shift) sends message */
  inputEl.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      formEl.dispatchEvent(new Event('submit'));
    }
  });

  if (window.HADARA_INITIAL_QUESTION) {
    askQuestion(window.HADARA_INITIAL_QUESTION);
  }
})();
