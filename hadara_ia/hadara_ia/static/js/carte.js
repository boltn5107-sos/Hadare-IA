(function () {
  const searchInput = document.getElementById('placeSearch');
  const suggestionsEl = document.getElementById('placeSuggestions');
  const statusEl = document.getElementById('locationStatus');
  const routeInfoEl = document.getElementById('routeInfo');
  const btnClearRoute = document.getElementById('btnClearRoute');

  const map = L.map('map').setView([14.9500, -16.8167], 15); // Tivaouane approx.

  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap contributors',
    maxZoom: 19,
  }).addTo(map);

  const categoryColors = {
    mosquee: '#075E54',
    dahira: '#0B8068',
    assistance: '#C9A227',
    eau: '#0B7285',
    restauration: '#B7791F',
    medical: '#9B2C2C',
    important: '#1F2933',
  };

  const routeLayer = L.layerGroup().addTo(map);
  let markers = [];
  let allLieux = [];
  let userMarker = null;
  let userPos = null; // { lat, lng } — jamais envoyé au serveur depuis cette page

  function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str || '';
    return div.innerHTML;
  }

  function clearMarkers() {
    markers.forEach((m) => map.removeLayer(m));
    markers = [];
  }

  function markerIcon(category) {
    const color = categoryColors[category] || '#075E54';
    return L.divIcon({
      className: '',
      html: `<div style="width:16px;height:16px;border-radius:50%;background:${color};border:2px solid #FFFFFF;box-shadow:0 1px 4px rgba(0,0,0,0.3);"></div>`,
      iconSize: [16, 16],
      iconAnchor: [8, 8],
    });
  }

  function clearRoute() {
    routeLayer.clearLayers();
    routeInfoEl.style.display = 'none';
    routeInfoEl.textContent = '';
  }

  async function showRouteTo(lieu) {
    if (!userPos) {
      statusEl.textContent = "Activez la localisation pour afficher un itinéraire depuis votre position.";
      return;
    }
    routeInfoEl.style.display = 'block';
    routeInfoEl.textContent = 'Calcul de l\'itinéraire…';

    const result = await drawRouteOnMap(
      map,
      { lat: userPos.lat, lng: userPos.lng },
      { lat: lieu.latitude, lng: lieu.longitude },
      routeLayer
    );

    routeInfoEl.textContent = result.isEstimate
      ? `Trajet estimé à vol d'oiseau vers ${lieu.name} : ${result.distanceKm} km (~${result.durationMin} min à pied)`
      : `Itinéraire vers ${lieu.name} : ${result.distanceKm} km (~${result.durationMin} min à pied)`;
  }

  function popupHtml(lieu) {
    const btn = userPos
      ? `<button type="button" class="btn btn-primary btn-sm" data-route-to="${lieu.id}" style="margin-top:6px;">Voir l'itinéraire</button>`
      : `<p style="margin:6px 0 0; font-size:0.76rem; color: var(--color-ink-60);">Activez la localisation pour voir l'itinéraire.</p>`;
    return `<h4>${escapeHtml(lieu.name)}</h4><p style="margin:0 0 6px;font-size:0.82rem;color:#1F2933;">${escapeHtml(lieu.description || '')}</p>${btn}`;
  }

  function renderMarkers(lieux) {
    clearMarkers();
    lieux.forEach((lieu) => {
      const marker = L.marker([lieu.latitude, lieu.longitude], { icon: markerIcon(lieu.category) }).addTo(map);
      marker.bindPopup(popupHtml(lieu));
      marker.on('popupopen', () => {
        const btn = document.querySelector(`[data-route-to="${lieu.id}"]`);
        if (btn) btn.addEventListener('click', () => showRouteTo(lieu));
      });
      markers.push(marker);
    });
  }

  async function loadLieux(category) {
    const url = category ? `/api/lieux?category=${encodeURIComponent(category)}` : '/api/lieux';
    const res = await fetch(url);
    allLieux = await res.json();
    renderMarkers(allLieux);

    if (allLieux.length && !userPos) {
      const group = L.featureGroup(markers);
      map.fitBounds(group.getBounds().pad(0.2));
    }
  }

  // --------------------------------------------------------------------
  // Géolocalisation automatique (aucune saisie manuelle demandée)
  // --------------------------------------------------------------------
  async function initGeolocation() {
    statusEl.textContent = 'Localisation en cours…';
    const pos = await getCurrentPosition();

    if (!pos.granted) {
      const messages = {
        denied: "Localisation refusée : vous pouvez toujours consulter la carte, mais aucun itinéraire ne pourra être calculé.",
        unavailable: "Position indisponible pour le moment.",
        unsupported: "Votre navigateur ne prend pas en charge la géolocalisation.",
      };
      statusEl.textContent = messages[pos.reason] || '';
      return;
    }

    userPos = { lat: pos.latitude, lng: pos.longitude };
    statusEl.textContent = 'Votre position a été détectée.';

    if (userMarker) map.removeLayer(userMarker);
    userMarker = L.marker([userPos.lat, userPos.lng], { icon: userLocationIcon() })
      .addTo(map)
      .bindPopup('Vous êtes ici');

    map.setView([userPos.lat, userPos.lng], 16);
  }

  // --------------------------------------------------------------------
  // Recherche de lieu (parmi les lieux enregistrés) + suggestions
  // --------------------------------------------------------------------
  function renderSuggestions(matches) {
    if (!matches.length) {
      suggestionsEl.style.display = 'none';
      suggestionsEl.innerHTML = '';
      return;
    }
    suggestionsEl.style.display = 'flex';
    suggestionsEl.style.flexDirection = 'column';
    suggestionsEl.innerHTML = matches
      .slice(0, 6)
      .map((l) => `
        <div class="category-item" data-suggest="${l.id}">
          <span>${escapeHtml(l.name)}</span>
          <span style="font-size:0.72rem; color: var(--color-ink-60);">${escapeHtml(l.category)}</span>
        </div>`)
      .join('');
  }

  searchInput.addEventListener('input', () => {
    const q = searchInput.value.trim().toLowerCase();
    if (!q) { renderSuggestions([]); return; }
    const matches = allLieux.filter((l) => l.name.toLowerCase().includes(q));
    renderSuggestions(matches);
  });

  suggestionsEl.addEventListener('click', (e) => {
    const id = e.target.closest('[data-suggest]')?.dataset.suggest;
    if (!id) return;
    const lieu = allLieux.find((l) => l.id == id);
    if (!lieu) return;

    searchInput.value = lieu.name;
    renderSuggestions([]);

    const marker = markers.find((m) => m.getLatLng().lat === lieu.latitude && m.getLatLng().lng === lieu.longitude);
    if (marker) marker.openPopup();
    map.setView([lieu.latitude, lieu.longitude], 17);

    if (userPos) showRouteTo(lieu);
  });

  btnClearRoute.addEventListener('click', clearRoute);

  document.querySelectorAll('.category-item[data-category]').forEach((item) => {
    item.addEventListener('click', () => {
      document.querySelectorAll('#categoryList .category-item').forEach((i) => i.classList.remove('active'));
      item.classList.add('active');
      clearRoute();
      loadLieux(item.dataset.category);
    });
  });

  initGeolocation();
  loadLieux('');
})();
