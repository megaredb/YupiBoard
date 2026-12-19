const TILE_URL = "https://tile.openstreetmap.org";
const TILE_SIZE = 256;
/** Street level: a tile spans about 400 m at Ukraine's latitudes. */
const ZOOM = 16;
/** Enough tiles on each side of the point to fill the widest preview (1280 x 256 px). */
const COLUMNS_PER_SIDE = 3;
const ROWS_PER_SIDE = 1;

export interface MapTile {
  url: string;
  /** Position of the tile's top-left corner relative to the mapped point, in pixels. */
  offsetX: number;
  offsetY: number;
  /** Only wide previews reach this tile. */
  isOuter: boolean;
}

/** Lists the OpenStreetMap tiles around a point (Web Mercator projection). */
export function getMapTiles(lat: number, lon: number): MapTile[] {
  const tilesPerAxis = 2 ** ZOOM;
  const latRadians = (lat * Math.PI) / 180;
  const pointX = ((lon + 180) / 360) * tilesPerAxis;
  const pointY = ((1 - Math.asinh(Math.tan(latRadians)) / Math.PI) / 2) * tilesPerAxis;
  const firstX = Math.round(pointX) - COLUMNS_PER_SIDE;
  const firstY = Math.round(pointY) - ROWS_PER_SIDE;
  // Whole pixels, shared by all tiles, so that no seams show between them.
  const originX = Math.round((firstX - pointX) * TILE_SIZE);
  const originY = Math.round((firstY - pointY) * TILE_SIZE);
  const columnCount = COLUMNS_PER_SIDE * 2;

  return Array.from({ length: columnCount * ROWS_PER_SIDE * 2 }, (_, index) => {
    const column = index % columnCount;
    const row = Math.floor(index / columnCount);
    return {
      url: `${TILE_URL}/${ZOOM}/${firstX + column}/${firstY + row}.png`,
      offsetX: originX + column * TILE_SIZE,
      offsetY: originY + row * TILE_SIZE,
      isOuter: column === 0 || column === columnCount - 1,
    };
  });
}
