(function () {
  const summaryEl = document.getElementById('supervisionSummary');

  const map = L.map('map').setView([14.9500, -16.8167], 15);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap contributors',
  }).addTo(map);

  let markers = [];

  function clearMarkers() {
    markers.forEach((m) => map.removeLayer(m));
    markers = [];
  }

  function requestIcon(priority) {
    const color = priority === 'urgente' ? '#9B2C2C' : (priority === 'haute' ? '#B7791F' : '#075E54');
    return L.divIcon({
      className: '',
      html: `<div style="width:18px;height:18px;border-radius:4px;background:${color};border:2px solid #FFFFFF;box-shadow:0 1px 4px rgba(0,0,0,0.3); transform:rotate(45deg);"></div>`,
      iconSize: [18, 18],
      iconAnchor: [9, 9],
    });
  }

  function volunteerIcon(status) {
    const color = status === 'disponible' ? '#0B8068' : (status === 'en_mission' ? '#C9A227' : '#8B8B8B');
    return L.divIcon({
      className: '',
      html: `<div style="width:16px;height:16px;border-radius:50%;background:${color};border:2px solid #FFFFFF;box-shadow:0 1px 4px rgba(0,0,0,0.3);"></div>`,
      iconSize: [16, 16],
      iconAnchor: [8, 8],
    });
  }

  async function load() {
    let data;
    try {
      data = await apiFetch('/api/admin/supervision');
    } catch (e) {
      toast(e.message, true);
      return;
    }

    clearMarkers();

    data.demandes.forEach((d) => {
      if (d.latitude == null || d.longitude == null) return;
      const marker = L.marker([d.latitude, d.longitude], { icon: requestIcon(d.priority) }).addTo(map);
      marker.bindPopup(`
        <strong>${escapeHtml(d.requester_name)}</strong><br>
        ${escapeHtml(d.type)} — ${escapeHtml(d.status_label)}<br>
        Priorité : ${escapeHtml(d.priority)}<br>
        ${d.volunteer ? 'Bénévole : ' + escapeHtml(d.volunteer) : 'Non affecté'}
      `);
      markers.push(marker);
    });

    data.benevoles.forEach((v) => {
      if (v.latitude == null || v.longitude == null) return;
      const marker = L.marker([v.latitude, v.longitude], { icon: volunteerIcon(v.status) }).addTo(map);
      marker.bindPopup(`
        <strong>${escapeHtml(v.name || 'Bénévole')}</strong><br>
        Statut : ${escapeHtml(v.status)}<br>
        Zone : ${escapeHtml(v.zone || '—')}
      `);
      markers.push(marker);
    });

    const disponibles = data.benevoles.filter((v) => v.status === 'disponible').length;
    const enMission = data.benevoles.filter((v) => v.status === 'en_mission').length;
    const urgentes = data.demandes.filter((d) => d.priority === 'urgente').length;

    summaryEl.innerHTML = `
      <p style="margin:0 0 6px;">${data.demandes.length} demande(s) active(s), dont <strong>${urgentes} urgente(s)</strong>.</p>
      <p style="margin:0;">${disponibles} bénévole(s) disponible(s), ${enMission} en mission.</p>
    `;
  }

  load();
  setInterval(load, 15000);
})();
