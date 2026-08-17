(function () {
  const statGrid = document.getElementById('statGrid');
  const zonesEl = document.getElementById('zonesActives');
  const tbody = document.querySelector('#requestsTable tbody');

  const statusBadge = {
    EN_ATTENTE: 'badge-attente',
    ACCEPTEE: 'badge-acceptee',
    EN_ROUTE: 'badge-en_route',
    EN_INTERVENTION: 'badge-en_intervention',
    RESOLUE: 'badge-resolue',
    ANNULEE: 'badge-annulee',
  };

  async function load() {
    let data;
    try {
      data = await apiFetch('/api/admin/stats');
    } catch (e) {
      return;
    }

    const ind = data.indicateurs;
    const labels = [
      ['pelerins_actifs', 'Pèlerins actifs'],
      ['benevoles_actifs', 'Bénévoles actifs'],
      ['demandes_en_attente', 'Demandes en attente'],
      ['demandes_en_cours', 'Interventions en cours'],
      ['demandes_resolues', 'Demandes résolues'],
      ['dahiras_enregistrees', 'Dahiras enregistrées'],
    ];

    statGrid.innerHTML = labels
      .map(([key, label]) => `
        <div class="stat-card">
          <div class="value">${ind[key]}</div>
          <div class="label">${label}</div>
        </div>`)
      .join('');

    zonesEl.innerHTML = data.zones_actives.length
      ? data.zones_actives.map((z) => `
        <div class="card">
          <strong style="display:block; color: var(--color-green-deep);">${escapeHtml(z.zone)}</strong>
          <span style="font-size:0.82rem; color: var(--color-ink-60);">${z.count} demande(s)</span>
        </div>`).join('')
      : '<p style="color: var(--color-ink-60);">Pas assez de données pour identifier des zones actives.</p>';

    tbody.innerHTML = data.dernieres_demandes
      .map((d) => `
        <tr>
          <td>${escapeHtml(d.requester_name)}</td>
          <td>${escapeHtml(d.type)}</td>
          <td><span class="badge badge-priorite-${d.priority}">${escapeHtml(d.priority)}</span></td>
          <td><span class="badge ${statusBadge[d.status] || 'badge-attente'}">${escapeHtml(d.status_label)}</span></td>
          <td>${escapeHtml(d.volunteer || '—')}</td>
          <td>${escapeHtml(d.created_at || '—')}</td>
        </tr>`)
      .join('');
  }

  load();
  setInterval(load, 15000);
})();
