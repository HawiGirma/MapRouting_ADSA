/* Map module: creates and owns the Leaflet map instance.
   Route drawing and marker logic will be added in Phase 8. */

let map = null;

/**
 * Initialize the Leaflet map centered near AASTU.
 * @param {number} lat - Center latitude.
 * @param {number} lng - Center longitude.
 */
function initMap(lat, lng) {
    if (map !== null) {
        return;
    }
    map = L.map("map").setView([lat, lng], 14);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);
}

/** Return the shared map instance, if initialized. */
function getMap() {
    return map;
}
