(function () {
  const listEl = document.getElementById('requestsList');
  const searchInput = document.getElementById('searchInput');
  const statusFilter = document.getElementById('statusFilter');

  const statusBadge = {
    EN_ATTENTE: 'badge-attente',
    ACCEPTEE: 'badge-acceptee',
    EN_ROUTE: 'badge-en_route',
    EN_INTERVENTION: 'badge-en_intervention',
    RESOLUE: 'badge-resolue',
    ANNULEE: 'badge-annulee',
  };

  const priorityLabel = { basse: 'Basse', normale: 'Normale', haute: 'Haute', urgente: 'Urgente' };

  let all = [];

  function render() {
    const q = (searchInput.value || '').toLowerCase();
    const s = statusFilter.value;

    const filtered = all.filter((d) => {
      const matchesQ = !q
        || d.requester_name.toLowerCase().includes(q)
        || d.description.toLowerCase().includes(q)
        || (d.location_text || '').toLowerCase().includes(q);
      const matchesS = !s || d.status === s;
      return matchesQ && matchesS;
    });

    if (!filtered.length) {
      listEl.innerHTML = `<div class="empty-state">Aucune demande trouvée.</div>`;
      return;
    }

    listEl.innerHTML = filtered
      .map((d) => `
        <div class="card" style="margin-bottom:12px;" data-request-card="${d.id}">
          <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:10px; margin-bottom:8px;">
            <div>
              <span class="badge ${statusBadge[d.status] || 'badge-attente'}">${escapeHtml(d.status_label)}</span>
              <span class="badge badge-priorite-${d.priority}" style="margin-left:6px;">${priorityLabel[d.priority] || d.priority}</span>
            </div>
            <span style="font-size:0.78rem; color: var(--color-ink-60);">#${d.id} · ${escapeHtml(d.created_at || '')}</span>
          </div>

          <h3 style="margin-bottom:2px;">${escapeHtml(d.requester_name)} — ${escapeHtml(d.type)}</h3>
          <p style="margin:0 0 8px; font-size:0.92rem;">${escapeHtml(d.description)}</p>
          <p style="margin:0 0 12px; font-size:0.82rem; color: var(--color-ink-60);">
            ${escapeHtml(d.location_text || 'Localisation non précisée')}
            ${d.distance_km != null ? ` · ${d.distance_km} km du bénévole affecté` : ''}
          </p>

          <div style="display:flex; flex-wrap:wrap; gap:8px; align-items:center;">
            <select data-priority-select="${d.id}" style="padding:8px 10px; border-radius:8px; border:1px solid var(--color-border); font-size:0.82rem;">
              ${Object.entries(priorityLabel).map(([k, l]) => `<option value="${k}" ${k === d.priority ? 'selected' : ''}>${l}</option>`).join('')}
            </select>

            <span style="font-size:0.82rem; color: var(--color-ink-60);">
              Bénévole : <strong>${escapeHtml(d.volunteer || 'non affecté')}</strong>
            </span>
            <button class="btn btn-outline btn-sm" data-assign="${d.id}">Affecter / réaffecter</button>

            ${d.status !== 'RESOLUE' && d.status !== 'ANNULEE' ? `
              <button class="btn btn-gold btn-sm" data-close="${d.id}">Clôturer</button>
              <button class="btn btn-ghost btn-sm" data-cancel="${d.id}" style="color:#9B2C2C;">Annuler</button>
            ` : ''}
          </div>
        </div>`)
      .join('');
  }

  async function load() {
    try {
      all = await apiFetch('/api/admin/requests');
      render();
    } catch (e) {
      toast(e.message, true);
    }
  }

  async function openAssignModal(requestId) {
    let suggestions;
    try {
      suggestions = await apiFetch(`/api/admin/requests/${requestId}/suggestions`);
    } catch (e) {
      toast(e.message, true);
      return;
    }

    const optionsHtml = suggestions.length
      ? suggestions.map((s) => `
          <label style="display:flex; align-items:center; justify-content:space-between; padding:10px 12px; border:1px solid var(--color-border); border-radius:10px; margin-bottom:8px; cursor:pointer;">
            <span>
              <input type="radio" name="volunteer_id" value="${s.volunteer.id}" style="margin-right:8px;">
              ${escapeHtml(s.volunteer.name || 'Bénévole')} <span style="color: var(--color-ink-60); font-size:0.8rem;">(${escapeHtml(s.volunteer.zone || 'zone inconnue')})</span>
            </span>
            <span style="font-size:0.82rem; color: var(--color-green-deep); font-weight:600;">
              ${s.distance_km != null ? s.distance_km + ' km' : 'distance inconnue'}
            </span>
          </label>`).join('')
      : '<p style="color: var(--color-ink-60); font-size:0.88rem;">Aucun bénévole disponible pour le moment.</p>';

    const overlay = openModal(`
      <h3>Affecter un bénévole</h3>
      <p style="font-size:0.85rem; color: var(--color-ink-60); margin-bottom:14px;">
        Suggestions triées par proximité (le plus proche en premier).
      </p>
      <form id="assignForm">
        ${optionsHtml}
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancel">Annuler</button>
          <button type="button" class="btn btn-outline" id="btnUnassign">Retirer l'affectation</button>
          <button type="submit" class="btn btn-primary">Affecter</button>
        </div>
      </form>`);

    overlay.querySelector('#btnCancel').addEventListener('click', closeModal);

    overlay.querySelector('#btnUnassign').addEventListener('click', async () => {
      try {
        await apiFetch(`/api/admin/requests/${requestId}/assign`, {
          method: 'POST',
          body: JSON.stringify({ volunteer_id: null }),
        });
        toast('Affectation retirée.');
        closeModal();
        load();
      } catch (err) {
        toast(err.message, true);
      }
    });

    overlay.querySelector('#assignForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const selected = overlay.querySelector('input[name="volunteer_id"]:checked');
      if (!selected) { toast('Sélectionnez un bénévole.', true); return; }
      try {
        await apiFetch(`/api/admin/requests/${requestId}/assign`, {
          method: 'POST',
          body: JSON.stringify({ volunteer_id: parseInt(selected.value, 10) }),
        });
        toast('Bénévole affecté.');
        closeModal();
        load();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }

  function openCloseModal(requestId) {
    const overlay = openModal(`
      <h3>Clôturer la demande</h3>
      <form id="closeForm">
        <div class="field">
          <label>Note de clôture (optionnel)</label>
          <textarea name="note" placeholder="Résumé de l'intervention…"></textarea>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancel">Annuler</button>
          <button type="submit" class="btn btn-primary">Confirmer la clôture</button>
        </div>
      </form>`);

    overlay.querySelector('#btnCancel').addEventListener('click', closeModal);
    overlay.querySelector('#closeForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const payload = Object.fromEntries(new FormData(e.target).entries());
      try {
        await apiFetch(`/api/admin/requests/${requestId}/close`, { method: 'POST', body: JSON.stringify(payload) });
        toast('Demande clôturée.');
        closeModal();
        load();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }

  searchInput.addEventListener('input', render);
  statusFilter.addEventListener('change', render);

  listEl.addEventListener('click', async (e) => {
    const assignId = e.target.dataset.assign;
    const closeId = e.target.dataset.close;
    const cancelId = e.target.dataset.cancel;

    if (assignId) openAssignModal(assignId);
    if (closeId) openCloseModal(closeId);

    if (cancelId) {
      if (!confirm('Annuler cette demande ?')) return;
      try {
        await apiFetch(`/api/admin/requests/${cancelId}/cancel`, { method: 'POST' });
        toast('Demande annulée.');
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }
  });

  listEl.addEventListener('change', async (e) => {
    const priorityId = e.target.dataset.prioritySelect;
    if (priorityId) {
      try {
        await apiFetch(`/api/admin/requests/${priorityId}/priority`, {
          method: 'POST',
          body: JSON.stringify({ priority: e.target.value }),
        });
        toast('Priorité mise à jour.');
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }
  });

  load();
  setInterval(load, 20000);
})();
