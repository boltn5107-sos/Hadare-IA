document.addEventListener('DOMContentLoaded', () => {
  const toggle = document.getElementById('navToggle');
  const links = document.getElementById('navLinks');

  if (toggle && links) {
    toggle.addEventListener('click', () => {
      links.classList.toggle('nav-links-open');
    });

    // Ferme le menu mobile après un clic sur un lien
    links.querySelectorAll('a').forEach((a) => {
      a.addEventListener('click', () => links.classList.remove('nav-links-open'));
    });
  }

  document.querySelectorAll('.flash').forEach((el) => {
    setTimeout(() => { el.style.display = 'none'; }, 6000);
  });

  loadAlertBanner();
});

function escapeHtmlGlobal(str) {
  const div = document.createElement('div');
  div.textContent = str || '';
  return div.innerHTML;
}

async function loadAlertBanner() {
  const banner = document.getElementById('alertBanner');
  if (!banner) return;

  try {
    const res = await fetch('/api/alertes');
    if (!res.ok) return;
    const alerts = await res.json();
    if (!alerts.length) return;

    const dismissed = JSON.parse(sessionStorage.getItem('hadara_dismissed_alerts') || '[]');
    const visible = alerts.filter((a) => !dismissed.includes(a.id));
    if (!visible.length) return;

    const top = visible[0];
    const levelClass = { info: 'alert-info', attention: 'alert-attention', urgent: 'alert-urgent' }[top.level] || 'alert-info';

    banner.className = `alert-banner ${levelClass}`;
    banner.innerHTML = `
      <div class="container alert-banner-inner">
        <span><strong>${escapeHtmlGlobal(top.title)}</strong>${top.message ? ' — ' + escapeHtmlGlobal(top.message) : ''}</span>
        <button type="button" aria-label="Fermer">&times;</button>
      </div>`;
    banner.hidden = false;

    banner.querySelector('button').addEventListener('click', () => {
      dismissed.push(top.id);
      sessionStorage.setItem('hadara_dismissed_alerts', JSON.stringify(dismissed));
      banner.hidden = true;
    });
  } catch (err) {
    // Silencieux : le bandeau d'alertes n'est pas critique pour l'usage de l'app.
  }
}
