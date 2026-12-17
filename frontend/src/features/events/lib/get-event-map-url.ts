import type { EventRead } from "@/shared/api/generated/model";

const MAPS_SEARCH_URL = "https://www.google.com/maps/search/";
const OSM_EMBED_URL = "https://www.openstreetmap.org/export/embed.html";
const OSM_DELTA_LON = 0.006;
const OSM_DELTA_LAT = 0.0035;

/** Searches the written address in Google Maps. */
export function getEventMapUrl(event: Pick<EventRead, "address" | "city">): string {
  const query = [event.address, event.city].filter(Boolean).join(", ");
  const params = new URLSearchParams({ api: "1", query });
  return `${MAPS_SEARCH_URL}?${params.toString()}`;
}

/** Builds a lightweight OpenStreetMap embed URL centered on the event's coordinates. */
export function getEventOsmEmbedUrl(lat: number, lon: number): string {
  const bbox = `${lon - OSM_DELTA_LON},${lat - OSM_DELTA_LAT},${lon + OSM_DELTA_LON},${lat + OSM_DELTA_LAT}`;
  const params = new URLSearchParams({
    bbox,
    layer: "mapnik",
    marker: `${lat},${lon}`,
  });
  return `${OSM_EMBED_URL}?${params.toString()}`;
}
