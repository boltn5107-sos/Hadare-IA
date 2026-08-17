(function () {
  const grid = document.getElementById('dahirasGrid');
  const searchInput = document.getElementById('searchInput');
  const btnAdd = document.getElementById('btnAdd');

  let all = [];

  function render() {
    const q = (searchInput.value || '').toLowerCase();
    const filtered = all.filter((d) => !q || d.name.toLowerCase().includes(q));

    if (!filtered.length) {
      grid.innerHTML = `<div class="empty-state">Aucune dahira trouvée.</div>`;
      return;
    }

    grid.innerHTML = filtered
      .map((d) => `
        <div class="card">
          <h3 style="margin-bottom:4px;">${escapeHtml(d.name)}</h3>
          <p style="font-size:0.85rem; color: var(--color-ink-60); margin-bottom:8px;">${escapeHtml(d.description || 'Pas de description.')}</p>
          <p style="font-size:0.8rem; margin:0;"><strong>Lieu :</strong> ${escapeHtml(d.location_name || '—')}</p>
          <p style="font-size:0.8rem; margin:0 0 12px;"><strong>Contact :</strong> ${escapeHtml(d.contact_name || '—')} ${d.contact_phone ? '(' + escapeHtml(d.contact_phone) + ')' : ''}</p>
          <div style="display:flex; gap:6px;">
            <button class="btn btn-outline btn-sm" data-edit="${d.id}">Modifier</button>
            <button class="btn btn-ghost btn-sm" data-delete="${d.id}" style="color:#9B2C2C;">Supprimer</button>
          </div>
        </div>`)
      .join('');
  }

  async function load() {
    try {
      all = await apiFetch('/api/admin/dahiras');
      render();
    } catch (e) {
      toast(e.message, true);
    }
  }

  function form(dahira) {
    const d = dahira || {};
    return `
      <h3>${dahira ? 'Modifier la dahira' : 'Nouvelle dahira'}</h3>
      <form id="dahiraForm">
        <div class="field"><label>Nom</label><input name="name" required value="${escapeHtml(d.name || '')}"></div>
        <div class="field"><label>Description</label><textarea name="description">${escapeHtml(d.description || '')}</textarea></div>
        <div class="field"><label>Lieu</label><input name="location_name" value="${escapeHtml(d.location_name || '')}"></div>
        <div class="field"><label>Contact (nom)</label><input name="contact_name" value="${escapeHtml(d.contact_name || '')}"></div>
        <div class="field"><label>Contact (téléphone)</label><input name="contact_phone" value="${escapeHtml(d.contact_phone || '')}"></div>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancel">Annuler</button>
          <button type="submit" class="btn btn-primary">${dahira ? 'Enregistrer' : 'Créer'}</button>
        </div>
      </form>`;
  }

  function openFormModal(dahira) {
    const overlay = openModal(form(dahira));
    overlay.querySelector('#btnCancel').addEventListener('click', closeModal);
    overlay.querySelector('#dahiraForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const payload = Object.fromEntries(new FormData(e.target).entries());
      try {
        if (dahira) {
          await apiFetch(`/api/admin/dahiras/${dahira.id}`, { method: 'PATCH', body: JSON.stringify(payload) });
        } else {
          await apiFetch('/api/admin/dahiras', { method: 'POST', body: JSON.stringify(payload) });
        }
        toast('Dahira enregistrée.');
        closeModal();
        load();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }

  btnAdd.addEventListener('click', () => openFormModal(null));
  searchInput.addEventListener('input', render);

  grid.addEventListener('click', async (e) => {
    const editId = e.target.dataset.edit;
    const deleteId = e.target.dataset.delete;

    if (editId) openFormModal(all.find((d) => d.id == editId));

    if (deleteId) {
      if (!confirm('Supprimer cette dahira ?')) return;
      try {
        await apiFetch(`/api/admin/dahiras/${deleteId}`, { method: 'DELETE' });
        toast('Dahira supprimée.');
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }
  });

  load();
})();
