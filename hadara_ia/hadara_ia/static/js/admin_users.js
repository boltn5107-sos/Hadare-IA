(function () {
  const tbody = document.querySelector('#usersTable tbody');
  const searchInput = document.getElementById('searchInput');
  const roleFilter = document.getElementById('roleFilter');
  const btnAdd = document.getElementById('btnAddUser');
  const roles = window.HADARA_ROLES || {};

  let allUsers = [];

  function roleOptions(selected) {
    return Object.entries(roles)
      .map(([key, label]) => `<option value="${key}" ${key === selected ? 'selected' : ''}>${escapeHtml(label)}</option>`)
      .join('');
  }

  function render() {
    const q = (searchInput.value || '').toLowerCase();
    const roleQ = roleFilter.value;

    const filtered = allUsers.filter((u) => {
      const matchesQ = !q || u.name.toLowerCase().includes(q) || u.email.toLowerCase().includes(q);
      const matchesRole = !roleQ || u.role === roleQ;
      return matchesQ && matchesRole;
    });

    if (!filtered.length) {
      tbody.innerHTML = `<tr><td colspan="6"><div class="empty-state">Aucun utilisateur trouvé.</div></td></tr>`;
      return;
    }

    tbody.innerHTML = filtered
      .map((u) => `
        <tr>
          <td>${escapeHtml(u.name)}</td>
          <td>${escapeHtml(u.email)}</td>
          <td><span class="badge badge-neutral">${escapeHtml(u.role_label)}</span></td>
          <td><span class="badge ${u.active ? 'badge-success' : 'badge-danger'}">${u.active ? 'Actif' : 'Désactivé'}</span></td>
          <td>${escapeHtml(u.created_at || '—')}</td>
          <td style="text-align:right; white-space:nowrap;">
            <button class="btn btn-ghost btn-sm" data-edit="${u.id}">Modifier</button>
            <button class="btn btn-ghost btn-sm" data-toggle="${u.id}">${u.active ? 'Désactiver' : 'Activer'}</button>
            <button class="btn btn-ghost btn-sm" data-delete="${u.id}" style="color:#9B2C2C;">Supprimer</button>
          </td>
        </tr>`)
      .join('');
  }

  async function load() {
    try {
      allUsers = await apiFetch('/api/admin/users');
      render();
    } catch (e) {
      toast(e.message, true);
    }
  }

  function userForm(user) {
    const isEdit = !!user;
    return `
      <h3>${isEdit ? 'Modifier l\'utilisateur' : 'Nouvel utilisateur'}</h3>
      <form id="userForm">
        <div class="field">
          <label>Nom complet</label>
          <input type="text" name="name" required value="${isEdit ? escapeHtml(user.name) : ''}">
        </div>
        <div class="field">
          <label>E-mail</label>
          <input type="email" name="email" required ${isEdit ? 'readonly' : ''} value="${isEdit ? escapeHtml(user.email) : ''}">
        </div>
        <div class="field">
          <label>Rôle</label>
          <select name="role">${roleOptions(isEdit ? user.role : 'pelerin')}</select>
        </div>
        <div class="field">
          <label>${isEdit ? 'Nouveau mot de passe (optionnel)' : 'Mot de passe'}</label>
          <input type="password" name="password" ${isEdit ? '' : 'required'} minlength="6">
        </div>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancel">Annuler</button>
          <button type="submit" class="btn btn-primary">${isEdit ? 'Enregistrer' : 'Créer'}</button>
        </div>
      </form>`;
  }

  function openUserModal(user) {
    const overlay = openModal(userForm(user));
    overlay.querySelector('#btnCancel').addEventListener('click', closeModal);

    overlay.querySelector('#userForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      const payload = Object.fromEntries(fd.entries());
      if (!payload.password) delete payload.password;

      try {
        if (user) {
          await apiFetch(`/api/admin/users/${user.id}`, { method: 'PATCH', body: JSON.stringify(payload) });
          toast('Utilisateur mis à jour.');
        } else {
          await apiFetch('/api/admin/users', { method: 'POST', body: JSON.stringify(payload) });
          toast('Utilisateur créé.');
        }
        closeModal();
        load();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }

  btnAdd.addEventListener('click', () => openUserModal(null));
  searchInput.addEventListener('input', render);
  roleFilter.addEventListener('change', render);

  tbody.addEventListener('click', async (e) => {
    const editId = e.target.dataset.edit;
    const toggleId = e.target.dataset.toggle;
    const deleteId = e.target.dataset.delete;

    if (editId) {
      const user = allUsers.find((u) => u.id == editId);
      openUserModal(user);
    }

    if (toggleId) {
      const user = allUsers.find((u) => u.id == toggleId);
      try {
        await apiFetch(`/api/admin/users/${toggleId}`, {
          method: 'PATCH',
          body: JSON.stringify({ active: !user.active }),
        });
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }

    if (deleteId) {
      if (!confirm('Supprimer définitivement cet utilisateur ?')) return;
      try {
        await apiFetch(`/api/admin/users/${deleteId}`, { method: 'DELETE' });
        toast('Utilisateur supprimé.');
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }
  });

  load();
})();
