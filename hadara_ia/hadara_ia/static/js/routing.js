/*
 * Utilitaires géolocalisation + itinéraire, partagés par carte.js et
 * benevole.js. Tout se passe DANS l'application :
 *  - la position est récupérée via l'API navigateur Geolocation ;
 *  - l'itinéraire est calculé via une requête réseau en arrière-plan
 *    (service de routage OSRM, public et sans clé API) puis dessiné
 *    directement sur la carte Leaflet — aucune navigation externe,
 *    aucun onglet ouvert.
 *  - Si le service de routage est injoignable, on trace un repli en
 *    ligne droite (distance à vol d'oiseau) avec estimation temps
 *    à pied, pour que la fonctionnalité reste utilisable partout.
 */

/**
 * Demande la position actuelle de l'utilisateur au navigateur.
 * Ne stocke rien côté serveur : à l'appelant de décider si la
 * position doit être envoyée à l'API (uniquement quand c'est
 * réellement nécessaire, ex: création d'une demande d'assistance,
 * mise à jour de la position d'un bénévole en mission).
 */
function getCurrentPosition(options) {
  const opts = Object.assign({ enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 }, options || {});
  return new Promise((resolve) => {
    if (!navigator.geolocation) {
      resolve({ granted: false, reason: 'unsupported' });
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve({
        granted: true,
        latitude: pos.coords.latitude,
        longitude: pos.coords.longitude,
        accuracy: pos.coords.accuracy,
      }),
      (err) => resolve({ granted: false, reason: err.code === 1 ? 'denied' : 'unavailable' }),
      opts
    );
  });
}

function haversineKm(lat1, lon1, lat2, lon2) {
  const R = 6371;
  const dLat = (lat2 - lat1) * Math.PI / 180;
  const dLon = (lon2 - lon1) * Math.PI / 180;
  const a = Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

/**
 * Estimation simple du temps de marche à partir de la distance.
 * Vitesse moyenne piéton : ~4.5 km/h en ville, ~3.5 km/h en zone
 * dense/pèlerinage.
 */
function estimateWalkingMin(distanceKm) {
  const speedKmh = distanceKm > 5 ? 4.5 : 3.5;
  return Math.max(1, Math.round((distanceKm / speedKmh) * 60));
}

/**
 * Récupère un tracé d'itinéraire piéton via OSRM (service public, sans
 * clé API). Retourne { coords: [[lat,lon], ...], distanceKm, durationMin }
 * ou null en cas d'échec (réseau, service indisponible, hors couverture).
 *
 * Essaie d'abord le serveur OSRM public ; si échec, tente une API
 * alternatif (Valhalla Mapbox) pour améliorer la couverture.
 */
async function fetchWalkingRoute(fromLat, fromLon, toLat, toLon) {
  // Essai 1 : OSRM public (bonne couvertureEurope/Afrique urbain)
  const osrmUrl = `https://router.project-osrm.org/route/v1/foot/${fromLon},${fromLat};${toLon},${toLat}?overview=full&geometries=geojson`;
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 6000);
    const res = await fetch(osrmUrl, { signal: controller.signal });
    clearTimeout(timeout);
    if (res.ok) {
      const data = await res.json();
      const route = data.routes && data.routes[0];
      if (route && route.geometry) {
        return {
          coords: route.geometry.coordinates.map(([lon, lat]) => [lat, lon]),
          distanceKm: Math.round((route.distance / 1000) * 10) / 10,
          durationMin: Math.round(route.duration / 60),
        };
      }
    }
  } catch (_) { /* on passe à la suite */ }

  // Essai 2 : OSRM avec steps (parfois plus fiable pour certaines zones)
  const osrmUrl2 = `https://router.project-osrm.org/route/v1/foot/${fromLon},${fromLat};${toLon},${toLat}?overview=false&steps=true`;
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 5000);
    const res = await fetch(osrmUrl2, { signal: controller.signal });
    clearTimeout(timeout);
    if (res.ok) {
      const data = await res.json();
      const route = data.routes && data.routes[0];
      if (route) {
        // Reconstruire les coords à partir des steps
        const coords = [];
        for (const leg of (route.legs || [])) {
          for (const step of (leg.steps || [])) {
            if (step.geometry && step.geometry.coordinates) {
              for (const c of step.geometry.coordinates) {
                coords.push([c[1], c[0]]);
              }
            }
          }
        }
        if (coords.length > 0) {
          return {
            coords,
            distanceKm: Math.round((route.distance / 1000) * 10) / 10,
            durationMin: Math.round(route.duration / 60),
          };
        }
      }
    }
  } catch (_) { /* on passe au repli */ }

  return null; // on basculera sur le repli en ligne droite
}

/**
 * Dessine un itinéraire entre deux points directement sur une carte
 * Leaflet existante (aucune sortie de l'application). Essaie d'abord un
 * vrai tracé piéton (OSRM) ; si indisponible, trace une ligne droite en
 * pointillés avec la distance à vol d'oiseau.
 *
 * Retourne { distanceKm, durationMin, isEstimate } pour affichage.
 */
async function drawRouteOnMap(map, fromLatLng, toLatLng, layerGroup) {
  layerGroup.clearLayers();

  const route = await fetchWalkingRoute(fromLatLng.lat, fromLatLng.lng, toLatLng.lat, toLatLng.lng);

  if (route) {
    L.polyline(route.coords, { color: '#075E54', weight: 5, opacity: 0.85 }).addTo(layerGroup);
    map.fitBounds(L.latLngBounds(route.coords), { padding: [40, 40] });
    return { distanceKm: route.distanceKm, durationMin: route.durationMin, isEstimate: false };
  }

  // Repli : ligne droite pointillée + distance à vol d'oiseau
  const straight = [[fromLatLng.lat, fromLatLng.lng], [toLatLng.lat, toLatLng.lng]];
  L.polyline(straight, { color: '#C9A227', weight: 4, opacity: 0.9, dashArray: '8 8' }).addTo(layerGroup);
  map.fitBounds(L.latLngBounds(straight), { padding: [50, 50] });

  const distanceKm = Math.round(haversineKm(fromLatLng.lat, fromLatLng.lng, toLatLng.lat, toLatLng.lng) * 10) / 10;
  return { distanceKm, durationMin: estimateWalkingMin(distanceKm), isEstimate: true };
}

function userLocationIcon() {
  return L.divIcon({
    className: '',
    html: `<div style="width:18px;height:18px;border-radius:50%;background:#0B7285;border:3px solid #FFFFFF;box-shadow:0 0 0 4px rgba(11,114,133,0.25);"></div>`,
    iconSize: [18, 18],
    iconAnchor: [9, 9],
  });
}
