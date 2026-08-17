(function () {
  const tbody = document.querySelector('#auditTable tbody');

  async function load() {
    let logs;
    try {
      logs = await apiFetch('/api/admin/audit');
    } catch (e) {
      toast(e.message, true);
      return;
    }

    if (!logs.length) {
      tbody.innerHTML = `<tr><td colspan="6"><div class="empty-state">Aucune action enregistrée.</div></td></tr>`;
      return;
    }

    tbody.innerHTML = logs
      .map((l) => `
        <tr>
          <td>${escapeHtml(l.created_at)}</td>
          <td>${escapeHtml(l.actor_name)}</td>
          <td>${escapeHtml(l.actor_role)}</td>
          <td><code>${escapeHtml(l.action)}</code></td>
          <td>${escapeHtml(l.target_type)}${l.target_id ? ' #' + escapeHtml(l.target_id) : ''}</td>
          <td>${escapeHtml(l.details)}</td>
        </tr>`)
      .join('');
  }

  load();
})();
