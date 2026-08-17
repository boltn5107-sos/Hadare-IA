(function () {
  const statusIndicator = document.getElementById('statusIndicator');
  const profileCard = document.getElementById('profileCard');
  const positionStatusEl = document.getElementById('positionStatus');
  const colProposees = document.getElementById('colProposees');
  const colEnCours = document.getElementById('colEnCours');
  const alertsEl = document.getElementById('volunteerAlerts');

  const statusStepLabel = { ACCEPTEE: 'En route', EN_ROUTE: 'En intervention', EN_INTERVENTION: 'Résolue' };
  const statusStepValue = { ACCEPTEE: 'EN_ROUTE', EN_ROUTE: 'EN_INTERVENTION', EN_INTERVENTION: 'RESOLUE' };
  const statusBadge = {
    ACCEPTEE: 'badge-acceptee',
    EN_ROUTE: 'badge-en_route',
    EN_INTERVENTION: 'badge-en_intervention',
  };

  let volunteerPos = null; // { lat, lng } — connue localement, envoyée au serveur
                            // uniquement parce que l'affectation intelligente
                            // et le calcul de distance en ont réellement besoin.

  // --------------------------------------------------------------------
  // Position du bénévole : capturée automatiquement, jamais saisie à la
  // main. Elle est transmise au serveur (PATCH /api/benevole/profil)
  // car c'est un cas où la position doit réellement être connue du
  // système (affectation intelligente, calcul de distance/itinéraire).
  // --------------------------------------------------------------------
  async function updateMyPosition(silent) {
    if (!silent) positionStatusEl.textContent = 'Localisation en cours…';

    const pos = await getCurrentPosition();
    if (!pos.granted) {
      const messages = {
        denied: "Localisation désactivée : les missions ne pourront pas être triées par distance.",
        unavailable: "Position indisponible pour le moment.",
        unsupported: "Géolocalisation non prise en charge par ce navigateur.",
      };
      positionStatusEl.textContent = messages[pos.reason] || '';
      return;
    }

    volunteerPos = { lat: pos.latitude, lng: pos.longitude };
    positionStatusEl.textContent = `Position à jour (mise à jour automatique).`;

    try {
      await apiFetch('/api/benevole/profil', {
        method: 'PATCH',
        body: JSON.stringify({ latitude: pos.latitude, longitude: pos.longitude }),
      });
    } catch (e) {
      // Non bloquant pour l'usage de l'espace bénévole
    }
  }

  // --------------------------------------------------------------------
  // Profil / disponibilité
  // --------------------------------------------------------------------
  async function loadProfile() {
    let profile;
    try {
      profile = await apiFetch('/api/benevole/profil');
    } catch (e) {
      return;
    }

    const labels = { disponible: 'Disponible', indisponible: 'Indisponible', en_mission: 'En mission' };
    statusIndicator.innerHTML = `<span class="dot dot-${profile.status}"></span>${labels[profile.status] || profile.status}`;

    profileCard.querySelectorAll('[data-set-status]').forEach((btn) => {
      btn.disabled = profile.status === 'en_mission';
    });

    if (profile.latitude != null && profile.longitude != null && !volunteerPos) {
      volunteerPos = { lat: profile.latitude, lng: profile.longitude };
    }
  }

  profileCard.addEventListener('click', async (e) => {
    const status = e.target.dataset.setStatus;
    if (!status) return;
    try {
      await apiFetch('/api/benevole/profil', { method: 'PATCH', body: JSON.stringify({ status }) });
      loadProfile();
    } catch (err) {
      toast(err.message, true);
    }
  });

  // --------------------------------------------------------------------
  // Alertes
  // --------------------------------------------------------------------
  async function loadAlerts() {
    let alerts;
    try {
      alerts = await apiFetch('/api/benevole/alertes');
    } catch (e) {
      return;
    }
    if (!alerts.length) { alertsEl.innerHTML = ''; return; }

    const levelClass = { info: 'alert-info', attention: 'alert-attention', urgent: 'alert-urgent' };
    alertsEl.innerHTML = alerts
      .slice(0, 3)
      .map((a) => `
        <div class="${levelClass[a.level] || 'alert-info'}" style="padding:10px 16px; border-radius:12px; margin-bottom:8px; font-size:0.85rem;">
          <strong>${escapeHtml(a.title)}</strong>${a.message ? ' — ' + escapeHtml(a.message) : ''}
        </div>`)
      .join('');
  }

  // --------------------------------------------------------------------
  // Missions
  // --------------------------------------------------------------------
  function missionCard(m, actionsHtml, showDistance) {
    return `
      <div class="mission-card" data-id="${m.id}">
        <p><strong>${escapeHtml(m.type)}</strong> ${m.status ? `<span class="badge ${statusBadge[m.status] || 'badge-attente'}" style="margin-left:4px;">${escapeHtml(m.status_label)}</span>` : ''}</p>
        <p>${escapeHtml(m.description)}</p>
        <p class="meta">${escapeHtml(m.location_text || '')} · priorité ${escapeHtml(m.priority)}
          ${showDistance && m.distance_km != null ? ` · ${m.distance_km} km (~${m.eta_minutes} min à pied)` : ''}
        </p>
        <div class="mission-actions">${actionsHtml}</div>
      </div>`;
  }

  async function loadMissions() {
    let data;
    try {
      data = await apiFetch('/api/benevole/missions');
    } catch (e) {
      return;
    }

    colProposees.innerHTML = data.proposees.length
      ? data.proposees.map((m) => missionCard(
          m,
          `<button class="btn btn-primary btn-sm" data-accept="${m.id}">Accepter</button>
           <button class="btn btn-ghost btn-sm" data-refuse="${m.id}">Refuser</button>
           ${m.latitude != null ? `<button class="btn btn-outline btn-sm" data-show-route="${m.id}" data-lat="${m.latitude}" data-lng="${m.longitude}">Itinéraire</button>` : ''}`,
          true
        )).join('')
      : '<p style="font-size:0.85rem; color: var(--color-ink-60);">Aucune mission proposée pour le moment.</p>';

    colEnCours.innerHTML = data.mes_missions.length
      ? data.mes_missions.map((m) => {
          const nextLabel = statusStepLabel[m.status];
          const nextValue = statusStepValue[m.status];
          const advanceBtn = nextValue
            ? `<button class="btn ${nextValue === 'RESOLUE' ? 'btn-gold' : 'btn-primary'} btn-sm" data-advance="${m.id}" data-next="${nextValue}">${nextLabel}</button>`
            : '';
          const routeBtn = m.latitude != null
            ? `<button class="btn btn-outline btn-sm" data-show-route="${m.id}" data-lat="${m.latitude}" data-lng="${m.longitude}">Itinéraire</button>`
            : '';
          return missionCard(
            m,
            `${advanceBtn}
             <button class="btn btn-ghost btn-sm" data-incident="${m.id}">Signaler un problème</button>
             ${routeBtn}`,
            true
          );
        }).join('')
      : '<p style="font-size:0.85rem; color: var(--color-ink-60);">Aucune mission en cours.</p>';
  }

  // --------------------------------------------------------------------
  // Itinéraire : tracé directement sur une mini-carte dans une modale
  // (aucune sortie de l'application, aucun onglet externe).
  // --------------------------------------------------------------------
  function openRouteModal(destLat, destLng) {
    if (!volunteerPos) {
      toast("Votre position n'est pas encore disponible. Autorisez la localisation.", true);
      return;
    }

    const overlay = openModal(`
      <h3>Itinéraire vers le demandeur</h3>
      <div id="routeModalInfo" style="font-size:0.85rem; color: var(--color-ink-60); margin-bottom:10px;">Calcul en cours…</div>
      <div id="routeModalMap" style="height:320px; border-radius:12px; overflow:hidden;"></div>
      <div class="modal-actions">
        <button type="button" class="btn btn-primary" id="btnCloseRoute">Fermer</button>
      </div>
    `);

    overlay.querySelector('#btnCloseRoute').addEventListener('click', closeModal);

    // Le conteneur doit être visible dans le DOM avant d'initialiser Leaflet
    setTimeout(async () => {
      const map = L.map('routeModalMap').setView([volunteerPos.lat, volunteerPos.lng], 15);
      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors',
      }).addTo(map);

      L.marker([volunteerPos.lat, volunteerPos.lng], { icon: userLocationIcon() })
        .addTo(map).bindPopup('Vous (bénévole)');
      L.marker([destLat, destLng]).addTo(map).bindPopup('Demandeur');

      const routeLayer = L.layerGroup().addTo(map);
      const result = await drawRouteOnMap(map, volunteerPos, { lat: destLat, lng: destLng }, routeLayer);

      const infoEl = document.getElementById('routeModalInfo');
      if (infoEl) {
        infoEl.textContent = result.isEstimate
          ? `Trajet estimé à vol d'oiseau : ${result.distanceKm} km (~${result.durationMin} min à pied)`
          : `Itinéraire : ${result.distanceKm} km (~${result.durationMin} min à pied)`;
      }
    }, 50);
  }

  function openIncidentModal(missionId) {
    const overlay = openModal(`
      <h3>Signaler un problème</h3>
      <form id="incidentForm">
        <div class="field">
          <label>Description du problème</label>
          <textarea name="description" required placeholder="Ex : adresse introuvable, situation nécessitant un renfort…"></textarea>
        </div>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancel">Annuler</button>
          <button type="submit" class="btn btn-primary">Envoyer le signalement</button>
        </div>
      </form>`);

    overlay.querySelector('#btnCancel').addEventListener('click', closeModal);
    overlay.querySelector('#incidentForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      const payload = Object.fromEntries(new FormData(e.target).entries());
      try {
        await apiFetch(`/api/benevole/missions/${missionId}/incident`, {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        toast('Problème signalé. Un administrateur en sera informé.');
        closeModal();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }

  document.body.addEventListener('click', async (e) => {
    const acceptId = e.target.dataset.accept;
    const refuseId = e.target.dataset.refuse;
    const advanceId = e.target.dataset.advance;
    const incidentId = e.target.dataset.incident;
    const routeId = e.target.dataset.showRoute;

    if (acceptId) {
      try {
        await apiFetch(`/api/benevole/missions/${acceptId}/accepter`, { method: 'POST' });
        toast('Mission acceptée.');
        loadMissions();
        loadProfile();
      } catch (err) { toast(err.message, true); }
    }

    if (refuseId) {
      try {
        await apiFetch(`/api/benevole/missions/${refuseId}/refuser`, { method: 'POST' });
        toast('Mission refusée.');
        loadMissions();
      } catch (err) { toast(err.message, true); }
    }

    if (advanceId) {
      const nextStatus = e.target.dataset.next;
      try {
        await apiFetch(`/api/benevole/missions/${advanceId}/statut`, {
          method: 'POST',
          body: JSON.stringify({ status: nextStatus }),
        });
        toast(nextStatus === 'RESOLUE' ? 'Mission clôturée. Merci !' : 'Statut mis à jour.');
        loadMissions();
        loadProfile();
      } catch (err) { toast(err.message, true); }
    }

    if (incidentId) openIncidentModal(incidentId);

    if (routeId) {
      const lat = parseFloat(e.target.dataset.lat);
      const lng = parseFloat(e.target.dataset.lng);
      openRouteModal(lat, lng);
    }
  });

  updateMyPosition(true).then(() => {
    loadProfile();
    loadMissions();
  });
  loadAlerts();

  // Actualise la position toutes les 2 minutes pendant que la page est ouverte
  setInterval(() => updateMyPosition(true), 120000);
  setInterval(loadMissions, 15000);
})();
