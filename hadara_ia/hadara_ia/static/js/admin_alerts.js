(function () {
  const listEl = document.getElementById('alertsList');
  const btnAdd = document.getElementById('btnAdd');

  const levelBadge = { info: 'badge-cours', attention: 'badge-attente', urgent: 'badge-danger' };
  const levelLabel = { info: 'Information', attention: 'Attention', urgent: 'Urgent' };

  let all = [];

  function render() {
    if (!all.length) {
      listEl.innerHTML = `<div class="empty-state">Aucune alerte pour le moment.</div>`;
      return;
    }

    listEl.innerHTML = all
      .map((a) => `
        <div class="card" style="margin-bottom:12px;">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:12px; flex-wrap:wrap;">
            <div>
              <span class="badge ${levelBadge[a.level] || 'badge-cours'}">${levelLabel[a.level] || a.level}</span>
              ${!a.active ? '<span class="badge badge-neutral" style="margin-left:6px;">Inactive</span>' : ''}
              <h3 style="margin:8px 0 4px;">${escapeHtml(a.title)}</h3>
              <p style="margin:0; font-size:0.9rem; color: var(--color-ink-60);">${escapeHtml(a.message || '')}</p>
              <p style="margin:6px 0 0; font-size:0.76rem; color: var(--color-ink-35);">${escapeHtml(a.created_at || '')}</p>
            </div>
            <div style="display:flex; gap:6px; flex-shrink:0;">
              <button class="btn btn-outline btn-sm" data-toggle="${a.id}">${a.active ? 'Désactiver' : 'Activer'}</button>
              <button class="btn btn-ghost btn-sm" data-delete="${a.id}" style="color:#9B2C2C;">Supprimer</button>
            </div>
          </div>
        </div>`)
      .join('');
  }

  async function load() {
    try {
      all = await apiFetch('/api/admin/alerts');
      render();
    } catch (e) {
      toast(e.message, true);
    }
  }

  function form() {
    return `
      <h3>Nouvelle alerte</h3>
      <form id="alertForm">
        <div class="field"><label>Titre</label><input name="title" required></div>
        <div class="field"><label>Message</label><textarea name="message" placeholder="Détails à afficher…"></textarea></div>
        <div class="field">
          <label>Niveau</label>
          <select name="level">
            <option value="info">Information</option>
            <option value="attention">Attention</option>
            <option value="urgent">Urgent</option>
          </select>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancel">Annuler</button>
          <button type="submit" class="btn btn-primary">Publier</button>
        </div>
      </form>`;
  }

  btnAdd.addEventListener('click', () => {
    const overlay = openModal(form());
    overlay.querySelector('#btnCancel').addEventListener('click', closeModal);
    overlay.querySelector('#alertForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const payload = Object.fromEntries(new FormData(e.target).entries());
      try {
        await apiFetch('/api/admin/alerts', { method: 'POST', body: JSON.stringify(payload) });
        toast('Alerte publiée.');
        closeModal();
        load();
      } catch (err) {
        toast(err.message, true);
      }
    });
  });

  listEl.addEventListener('click', async (e) => {
    const toggleId = e.target.dataset.toggle;
    const deleteId = e.target.dataset.delete;

    if (toggleId) {
      const alert = all.find((a) => a.id == toggleId);
      try {
        await apiFetch(`/api/admin/alerts/${toggleId}`, {
          method: 'PATCH',
          body: JSON.stringify({ active: !alert.active }),
        });
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }

    if (deleteId) {
      if (!confirm('Supprimer cette alerte ?')) return;
      try {
        await apiFetch(`/api/admin/alerts/${deleteId}`, { method: 'DELETE' });
        toast('Alerte supprimée.');
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }
  });

  load();
})();
