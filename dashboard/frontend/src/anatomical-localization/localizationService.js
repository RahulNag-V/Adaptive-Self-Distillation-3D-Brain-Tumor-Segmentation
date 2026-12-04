/**
 * API client for Automatic Tumor Anatomical Localization.
 * Uses AbortController to prevent stale responses when switching cases.
 */

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

export async function fetchAnatomicalLocalization(
  patientId,
  { segSource = 'prediction', confidenceThreshold = null, signal } = {}
) {
  const params = new URLSearchParams({ seg_source: segSource });
  if (confidenceThreshold !== null && confidenceThreshold !== undefined) {
    params.set('confidence_threshold', String(confidenceThreshold));
  }
  const url = `${API_BASE_URL}/api/localization/${encodeURIComponent(patientId)}?${params.toString()}`;
  const resp = await fetch(url, { signal });
  if (!resp.ok) {
    let detail = `Failed to run anatomical localization (${resp.status})`;
    try {
      const errJson = await resp.json();
      if (errJson?.detail) detail = errJson.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return resp.json();
}

export async function fetchAnatomicalRegionMesh(patientId, regionId, { signal } = {}) {
  const url = `${API_BASE_URL}/api/localization/${encodeURIComponent(patientId)}/region-mesh/${encodeURIComponent(regionId)}`;
  const resp = await fetch(url, { signal });
  if (!resp.ok) {
    throw new Error(`Failed to load 3D anatomical mesh (${resp.status})`);
  }
  return resp.json();
}

export function getAnatomicalSliceOverlayUrl(
  patientId,
  { plane, index, regionIds = [], highlightedRegionId = null, opacity = 0.45 }
) {
  if (!patientId || !plane) return null;
  const params = new URLSearchParams({
    plane,
    index: String(index),
    opacity: String(opacity),
  });
  if (Array.isArray(regionIds) && regionIds.length > 0) {
    params.set('region_ids', regionIds.join(','));
  }
  if (highlightedRegionId !== null && highlightedRegionId !== undefined) {
    params.set('highlighted_region_id', String(highlightedRegionId));
  }
  return `${API_BASE_URL}/api/localization/${encodeURIComponent(patientId)}/slice-overlay?${params.toString()}`;
}
