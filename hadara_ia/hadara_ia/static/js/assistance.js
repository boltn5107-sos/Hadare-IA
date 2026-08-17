(function () {
  const formEl = document.getElementById('assistanceForm');
  const resultEl = document.getElementById('assistanceResult');
  const positionDot = document.getElementById('positionDot');
  const positionText = document.getElementById('positionStatusText');

  const statusLabels = {
    EN_ATTENTE: { label: 'En attente', badge: 'badge-attente' },
    ACCEPTEE: { label: 'Acceptée', badge: 'badge-acceptee' },
    EN_ROUTE: { label: 'Bénévole en route', badge: 'badge-en_route' },
    EN_INTERVENTION: { label: 'En intervention', badge: 'badge-en_intervention' },
    RESOLUE: { label: 'Résolue', badge: 'badge-resolue' },
    ANNULEE: { label: 'Annulée', badge: 'badge-annulee' },
  };

  let currentPosition = null; // { latitude, longitude } | null

  // La position est capturée automatiquement dès l'arrivée sur la page :
  // le pèlerin n'a jamais à la saisir lui-même. Elle n'est envoyée au
  // serveur qu'au moment de l'envoi de la demande (nécessaire pour que
  // l'affectation intelligente puisse proposer le bénévole le plus proche).
  async function detectPosition() {
    const pos = await getCurrentPosition();

    if (!pos.granted) {
      positionDot.className = 'dot dot-indisponible';
      const messages = {
        denied: "Localisation non autorisée — vous pouvez tout de même envoyer votre demande.",
        unavailable: "Position indisponible pour le moment.",
        unsupported: "Géolocalisation non prise en charge par ce navigateur.",
      };
      positionText.textContent = messages[pos.reason] || "Position non détectée.";
      return;
    }

    currentPosition = { latitude: pos.latitude, longitude: pos.longitude };
    positionDot.className = 'dot dot-disponible';
    positionText.textContent = 'Votre position a été détectée automatiquement.';
  }

  function renderStatus(demande) {
    const s = statusLabels[demande.status] || statusLabels.EN_ATTENTE;
    resultEl.innerHTML = `
      <div class="card">
        <span class="badge ${s.badge}">${s.label}</span>
        <h3 style="margin:10px 0 4px;">Demande #${demande.id} envoyée</h3>
        <p style="margin:0; color: var(--color-ink-60);">
          ${demande.volunteer
            ? `Un bénévole (${demande.volunteer}) va être notifié de votre demande.`
            : "Un bénévole va prendre connaissance de votre demande dès que possible."}
          Vous pouvez suivre son statut sur cette page.
        </p>
      </div>`;
  }

  formEl.addEventListener('submit', async (e) => {
    e.preventDefault();

    const type = formEl.querySelector('input[name="type"]:checked').value;
    const priority = formEl.querySelector('input[name="priority"]:checked').value;
    const description = formEl.querySelector('#description').value.trim();
    const location_text = formEl.querySelector('#location_text').value.trim();

    if (!description) return;

    const submitBtn = formEl.querySelector('button[type="submit"]');
    submitBtn.disabled = true;
    submitBtn.textContent = 'Envoi en cours…';

    try {
      const res = await fetch('/api/assistance', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          type,
          priority,
          description,
          location_text,
          latitude: currentPosition ? currentPosition.latitude : null,
          longitude: currentPosition ? currentPosition.longitude : null,
        }),
      });
      const data = await res.json();

      if (!res.ok) {
        resultEl.innerHTML = `<div class="flash flash-error">${data.error || 'Erreur lors de l\'envoi.'}</div>`;
      } else {
        renderStatus(data);
        formEl.reset();
      }
    } catch (err) {
      resultEl.innerHTML = '<div class="flash flash-error">Impossible d\'envoyer la demande. Réessayez.</div>';
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Envoyer la demande';
    }
  });

  detectPosition();
})();
