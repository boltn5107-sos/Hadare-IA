(function () {
  const listEl = document.getElementById('eventsList');
  const tabsEl = document.getElementById('dateTabs');

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
  }

  function renderEvents(events) {
    if (!events.length) {
      listEl.innerHTML = '<p style="color: var(--color-ink-60);">Aucun événement pour cette date.</p>';
      return;
    }

    listEl.innerHTML = events
      .map(
        (e) => `
      <div class="event-card">
        <div class="event-time">${escapeHtml(e.time)}<small>${escapeHtml(e.date)}</small></div>
        <div>
          <h3 style="margin-bottom:4px;">${escapeHtml(e.title)}</h3>
          <p style="margin:0 0 4px; font-size:0.85rem; color: var(--color-ink-60);">${escapeHtml(e.location_name || '')}</p>
          <p style="margin:0; font-size:0.9rem;">${escapeHtml(e.description || '')}</p>
        </div>
      </div>`
      )
      .join('');
  }

  async function loadEvents(date) {
    listEl.innerHTML = '<p style="color: var(--color-ink-60);">Chargement…</p>';
    const url = date ? `/api/evenements?date=${encodeURIComponent(date)}` : '/api/evenements';
    const res = await fetch(url);
    const events = await res.json();
    renderEvents(events);
  }

  tabsEl.addEventListener('click', (e) => {
    const tab = e.target.closest('.date-tab');
    if (!tab) return;
    tabsEl.querySelectorAll('.date-tab').forEach((t) => t.classList.remove('active'));
    tab.classList.add('active');
    loadEvents(tab.dataset.date);
  });

  loadEvents('');
})();
