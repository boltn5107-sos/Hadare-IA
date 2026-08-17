(function () {
  const listEl = document.getElementById('eventsList');
  const searchInput = document.getElementById('searchInput');
  const btnAdd = document.getElementById('btnAdd');

  let all = [];

  function render() {
    const q = (searchInput.value || '').toLowerCase();
    const filtered = all.filter((e) => !q || e.title.toLowerCase().includes(q));

    if (!filtered.length) {
      listEl.innerHTML = `<div class="empty-state">Aucun événement.</div>`;
      return;
    }

    listEl.innerHTML = filtered
      .map((e) => `
        <div class="event-card">
          <div class="event-time">${escapeHtml(e.time)}<small>${escapeHtml(e.date)}</small></div>
          <div style="flex:1;">
            <h3 style="margin-bottom:4px;">${escapeHtml(e.title)}</h3>
            <p style="margin:0 0 4px; font-size:0.85rem; color: var(--color-ink-60);">${escapeHtml(e.location_name || '')}</p>
            <p style="margin:0; font-size:0.9rem;">${escapeHtml(e.description || '')}</p>
          </div>
          <div style="display:flex; flex-direction:column; gap:6px;">
            <button class="btn btn-outline btn-sm" data-edit="${e.id}">Modifier</button>
            <button class="btn btn-ghost btn-sm" data-delete="${e.id}" style="color:#9B2C2C;">Supprimer</button>
          </div>
        </div>`)
      .join('');
  }

  async function load() {
    try {
      all = await apiFetch('/api/evenements');
      render();
    } catch (e) {
      toast(e.message, true);
    }
  }

  function form(event) {
    const ev = event || {};
    return `
      <h3>${event ? "Modifier l'événement" : 'Nouvel événement'}</h3>
      <form id="eventForm">
        <div class="field"><label>Titre</label><input name="title" required value="${escapeHtml(ev.title || '')}"></div>
        <div style="display:flex; gap:10px;">
          <div class="field" style="flex:1;"><label>Date</label><input name="date" type="date" required value="${ev.date || ''}"></div>
          <div class="field" style="flex:1;"><label>Heure</label><input name="time" type="time" required value="${ev.time || ''}"></div>
        </div>
        <div class="field"><label>Lieu</label><input name="location_name" value="${escapeHtml(ev.location_name || '')}"></div>
        <div class="field"><label>Description</label><textarea name="description">${escapeHtml(ev.description || '')}</textarea></div>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancel">Annuler</button>
          <button type="submit" class="btn btn-primary">${event ? 'Enregistrer' : 'Créer'}</button>
        </div>
      </form>`;
  }

  function openFormModal(event) {
    const overlay = openModal(form(event));
    overlay.querySelector('#btnCancel').addEventListener('click', closeModal);
    overlay.querySelector('#eventForm').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const payload = Object.fromEntries(new FormData(ev.target).entries());
      try {
        if (event) {
          await apiFetch(`/api/admin/events/${event.id}`, { method: 'PATCH', body: JSON.stringify(payload) });
        } else {
          await apiFetch('/api/evenements', { method: 'POST', body: JSON.stringify(payload) });
        }
        toast('Événement enregistré.');
        closeModal();
        load();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }

  btnAdd.addEventListener('click', () => openFormModal(null));
  searchInput.addEventListener('input', render);

  listEl.addEventListener('click', async (e) => {
    const editId = e.target.dataset.edit;
    const deleteId = e.target.dataset.delete;

    if (editId) openFormModal(all.find((ev) => ev.id == editId));

    if (deleteId) {
      if (!confirm('Supprimer cet événement ?')) return;
      try {
        await apiFetch(`/api/evenements/${deleteId}`, { method: 'DELETE' });
        toast('Événement supprimé.');
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }
  });

  load();
})();
