(function () {
  const tbody = document.querySelector('#documentsTable tbody');
  const btnAdd = document.getElementById('btnAdd');

  const statusBadge = { a_valider: 'badge-attente', valide: 'badge-success', rejete: 'badge-danger' };
  const statusLabel = { a_valider: 'À valider', valide: 'Validé', rejete: 'Rejeté' };

  let all = [];

  function render() {
    if (!all.length) {
      tbody.innerHTML = `<tr><td colspan="7"><div class="empty-state">Aucun document dans la base.</div></td></tr>`;
      return;
    }

    tbody.innerHTML = all
      .map((d) => `
        <tr>
          <td>${escapeHtml(d.title)}</td>
          <td>${escapeHtml(d.category)}</td>
          <td>${d.official ? '<span class="badge badge-official">Officielle</span>' : '—'}</td>
          <td><span class="badge ${statusBadge[d.status] || 'badge-attente'}">${statusLabel[d.status] || d.status}</span></td>
          <td>${d.chunks_count || 0}</td>
          <td>${escapeHtml(d.uploaded_by || '—')}</td>
          <td style="text-align:right; white-space:nowrap;">
            ${d.status !== 'valide' ? `<button class="btn btn-outline btn-sm" data-validate="${d.id}">Valider</button>` : ''}
            ${d.status === 'a_valider' ? `<button class="btn btn-ghost btn-sm" data-reject="${d.id}">Rejeter</button>` : ''}
            <button class="btn btn-ghost btn-sm" data-delete="${d.id}" style="color:#9B2C2C;">Supprimer</button>
          </td>
        </tr>`)
      .join('');
  }

  async function load() {
    try {
      all = await apiFetch('/api/admin/documents');
      render();
    } catch (e) {
      toast(e.message, true);
    }
  }

  function form() {
    return `
      <h3>Ajouter un document</h3>
      <form id="docForm">
        <div class="field">
          <label>Fichier (PDF, TXT, MD, HTML)</label>
          <input type="file" name="file" accept=".pdf,.txt,.md,.markdown,.html,.htm" required>
        </div>
        <div class="field"><label>Titre</label><input name="title" placeholder="Nom affiché (optionnel)"></div>
        <div class="field">
          <label>Catégorie</label>
          <select name="category">
            <option value="hadara">Hadara</option>
            <option value="gamou">Gamou</option>
            <option value="tivaouane">Tivaouane</option>
            <option value="pratique">Information pratique</option>
            <option value="general" selected>Général</option>
          </select>
        </div>
        <div class="field">
          <label style="display:flex; align-items:center; gap:8px; font-weight:500;">
            <input type="checkbox" name="official" value="true" style="width:auto;">
            Source officielle / validée
          </label>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancel">Annuler</button>
          <button type="submit" class="btn btn-primary">Téléverser</button>
        </div>
      </form>`;
  }

  btnAdd.addEventListener('click', () => {
    const overlay = openModal(form());
    overlay.querySelector('#btnCancel').addEventListener('click', closeModal);
    overlay.querySelector('#docForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      if (!fd.get('official')) fd.set('official', 'false');

      const submitBtn = e.target.querySelector('button[type="submit"]');
      submitBtn.disabled = true;
      submitBtn.textContent = 'Envoi…';

      try {
        await apiFetch('/api/admin/documents', { method: 'POST', body: fd });
        toast('Document ajouté. Pensez à le valider pour l\'indexer.');
        closeModal();
        load();
      } catch (err) {
        toast(err.message, true);
        submitBtn.disabled = false;
        submitBtn.textContent = 'Téléverser';
      }
    });
  });

  tbody.addEventListener('click', async (e) => {
    const validateId = e.target.dataset.validate;
    const rejectId = e.target.dataset.reject;
    const deleteId = e.target.dataset.delete;

    if (validateId) {
      toast('Indexation en cours…');
      try {
        await apiFetch(`/api/admin/documents/${validateId}/validate`, { method: 'POST' });
        toast('Document validé et indexé.');
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }

    if (rejectId) {
      try {
        await apiFetch(`/api/admin/documents/${rejectId}/reject`, { method: 'POST' });
        toast('Document rejeté.');
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }

    if (deleteId) {
      if (!confirm('Supprimer définitivement ce document ?')) return;
      try {
        await apiFetch(`/api/admin/documents/${deleteId}`, { method: 'DELETE' });
        toast('Document supprimé.');
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }
  });

  load();
})();
