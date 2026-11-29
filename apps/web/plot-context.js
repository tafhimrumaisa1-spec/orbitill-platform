// Shared, versioned browser context. Geometry must first be validated by TerraLens.
export const PLOT_CONTEXT_KEY = 'orbitill.plot-context.v1';

export function contextFromSelection(selection, name = '') {
  if (!selection || selection.status !== 'ok' || !selection.geometry ||
      !['Polygon', 'MultiPolygon'].includes(selection.geometry.type) ||
      !Array.isArray(selection.centroid) || !Number.isFinite(selection.areaHectares ?? selection.area_hectares)) {
    throw new Error('A successfully validated field polygon is required.');
  }
  return {
    schemaVersion: 1,
    id: selection.selectionId ?? selection.selection_id,
    name: String(name).trim().slice(0, 120) || 'My plot',
    geometry: selection.geometry,
    centroid: selection.centroid,
    bbox: selection.bbox,
    areaHectares: selection.areaHectares ?? selection.area_hectares,
    countryCode: selection.countryCode ?? selection.country_code ?? null,
    regionId: selection.regionId ?? selection.region_id ?? null,
    boundaryDescription: 'User-drawn; not a surveyed boundary',
    savedAt: new Date().toISOString()
  };
}

export function savePlotContext(context, storage = localStorage) {
  if (context?.schemaVersion !== 1 || !context.geometry) throw new Error('Invalid plot context.');
  storage.setItem(PLOT_CONTEXT_KEY, JSON.stringify(context));
}

export function loadPlotContext(storage = localStorage) {
  try {
    const value = JSON.parse(storage.getItem(PLOT_CONTEXT_KEY));
    return value?.schemaVersion === 1 && value.geometry ? value : null;
  } catch { return null; }
}

export function deletePlotContext(storage = localStorage) {
  storage.removeItem(PLOT_CONTEXT_KEY);
}
