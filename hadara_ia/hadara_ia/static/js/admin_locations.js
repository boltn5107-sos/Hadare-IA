(function () {
  const listEl = document.getElementById('locationsList');
  const searchInput = document.getElementById('searchInput');
  const btnAdd = document.getElementById('btnAdd');

  const CATEGORIES = [
    { key: 'mosquee', label: 'Mosquée' },
    { key: 'dahira', label: 'Dahira' },
    { key: 'assistance', label: "Point d'assistance" },
    { key: 'eau', label: "Point d'eau" },
    { key: 'restauration', label: 'Restauration' },
    { key: 'medical', label: 'Poste médical' },
    { key: 'important', label: 'Lieu important' },
  ];

  const map = L.map('map').setView([14.9500, -16.8167], 15);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap contributors',
  }).addTo(map);

  let all = [];
  let markers = [];
  let pendingCoords = null;

  function clearMarkers() {
    markers.forEach((m) => map.removeLayer(m));
    markers = [];
  }

  function renderMarkers(items) {
    clearMarkers();
    items.forEach((lieu) => {
      const marker = L.marker([lieu.latitude, lieu.longitude]).addTo(map);
      marker.bindPopup(`<strong>${escapeHtml(lieu.name)}</strong><br>${escapeHtml(lieu.category)}`);
      markers.push(marker);
    });
  }

  function renderList() {
    const q = (searchInput.value || '').toLowerCase();
    const filtered = all.filter((l) => !q || l.name.toLowerCase().includes(q));

    listEl.innerHTML = filtered.length
      ? filtered.map((l) => `
        <div class="category-item" style="cursor:default;">
          <div>
            <strong style="display:block;">${escapeHtml(l.name)}</strong>
            <span style="font-size:0.76rem; color: var(--color-ink-60);">${escapeHtml(l.category)}</span>
          </div>
          <div style="display:flex; gap:4px;">
            <button class="btn btn-ghost btn-sm" data-edit="${l.id}">✎</button>
            <button class="btn btn-ghost btn-sm" data-delete="${l.id}" style="color:#9B2C2C;">✕</button>
          </div>
        </div>`).join('')
      : '<p style="color: var(--color-ink-60); font-size:0.85rem;">Aucun lieu.</p>';

    renderMarkers(filtered);
  }

  async function load() {
    try {
      all = await apiFetch('/api/lieux');
      renderList();
    } catch (e) {
      toast(e.message, true);
    }
  }

  function categoryOptions(selected) {
    return CATEGORIES.map((c) => `<option value="${c.key}" ${c.key === selected ? 'selected' : ''}>${c.label}</option>`).join('');
  }

  function form(lieu, coords) {
    const l = lieu || {};
    const lat = lieu ? l.latitude : (coords ? coords.lat : '');
    const lng = lieu ? l.longitude : (coords ? coords.lng : '');
    return `
      <h3>${lieu ? 'Modifier le lieu' : 'Nouveau lieu'}</h3>
      <form id="locationForm">
        <div class="field"><label>Nom</label><input name="name" required value="${escapeHtml(l.name || '')}"></div>
        <div class="field"><label>Catégorie</label><select name="category">${categoryOptions(l.category)}</select></div>
        <div class="field"><label>Description</label><textarea name="description">${escapeHtml(l.description || '')}</textarea></div>
        <div style="display:flex; gap:10px;">
          <div class="field" style="flex:1;"><label>Latitude</label><input name="latitude" type="number" step="any" required value="${lat}"></div>
          <div class="field" style="flex:1;"><label>Longitude</label><input name="longitude" type="number" step="any" required value="${lng}"></div>
        </div>
        <p style="font-size:0.78rem; color: var(--color-ink-60); margin-top:-10px;">Astuce : cliquez sur la carte avant d'ouvrir ce formulaire pour pré-remplir les coordonnées.</p>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancel">Annuler</button>
          <button type="submit" class="btn btn-primary">${lieu ? 'Enregistrer' : 'Créer'}</button>
        </div>
      </form>`;
  }

  function openFormModal(lieu) {
    const overlay = openModal(form(lieu, pendingCoords));
    pendingCoords = null;
    overlay.querySelector('#btnCancel').addEventListener('click', closeModal);
    overlay.querySelector('#locationForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const payload = Object.fromEntries(new FormData(e.target).entries());
      try {
        if (lieu) {
          await apiFetch(`/api/admin/locations/${lieu.id}`, { method: 'PATCH', body: JSON.stringify(payload) });
        } else {
          await apiFetch('/api/admin/locations', { method: 'POST', body: JSON.stringify(payload) });
        }
        toast('Lieu enregistré.');
        closeModal();
        load();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }

  map.on('click', (e) => {
    pendingCoords = e.latlng;
    toast(`Coordonnées sélectionnées : ${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)}`);
  });

  btnAdd.addEventListener('click', () => openFormModal(null));
  searchInput.addEventListener('input', renderList);

  listEl.addEventListener('click', async (e) => {
    const editId = e.target.dataset.edit;
    const deleteId = e.target.dataset.delete;

    if (editId) openFormModal(all.find((l) => l.id == editId));

    if (deleteId) {
      if (!confirm('Supprimer ce lieu ?')) return;
      try {
        await apiFetch(`/api/admin/locations/${deleteId}`, { method: 'DELETE' });
        toast('Lieu supprimé.');
        load();
      } catch (err) {
        toast(err.message, true);
      }
    }
  });

  load();
})();
