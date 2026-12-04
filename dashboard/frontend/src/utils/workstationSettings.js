/**
 * Validated, user-scoped workstation display preferences (non-sensitive UI settings only).
 * Never stores authentication tokens, medical records, or secrets.
 */

export const DEFAULT_WORKSTATION_SETTINGS = {
  crosshairVisible: true,
  sliceStep: 5,
  defaultOpacity: 75,
};

const STORAGE_PREFIX = 'neuro_resonence_prefs_';

function getStorageKey(userId) {
  const safeId = userId ? String(userId).replace(/[^a-zA-Z0-9_-]/g, '_') : 'guest';
  return `${STORAGE_PREFIX}${safeId}`;
}

export function validateWorkstationSettings(raw) {
  if (!raw || typeof raw !== 'object') {
    return { ...DEFAULT_WORKSTATION_SETTINGS };
  }
  const crosshairVisible =
    typeof raw.crosshairVisible === 'boolean'
      ? raw.crosshairVisible
      : DEFAULT_WORKSTATION_SETTINGS.crosshairVisible;

  const parsedStep = Number.parseInt(raw.sliceStep, 10);
  const sliceStep =
    Number.isFinite(parsedStep) && parsedStep >= 1 && parsedStep <= 10
      ? parsedStep
      : DEFAULT_WORKSTATION_SETTINGS.sliceStep;

  const parsedOpacity = Number.parseInt(raw.defaultOpacity, 10);
  const defaultOpacity =
    Number.isFinite(parsedOpacity) && parsedOpacity >= 10 && parsedOpacity <= 100
      ? parsedOpacity
      : DEFAULT_WORKSTATION_SETTINGS.defaultOpacity;

  return { crosshairVisible, sliceStep, defaultOpacity };
}

export function loadWorkstationSettings(userId) {
  if (typeof window === 'undefined' || !window.localStorage) {
    return { ...DEFAULT_WORKSTATION_SETTINGS };
  }
  try {
    const raw = window.localStorage.getItem(getStorageKey(userId));
    if (!raw) return { ...DEFAULT_WORKSTATION_SETTINGS };
    return validateWorkstationSettings(JSON.parse(raw));
  } catch {
    return { ...DEFAULT_WORKSTATION_SETTINGS };
  }
}

export function saveWorkstationSettings(userId, settings) {
  const validated = validateWorkstationSettings(settings);
  if (typeof window !== 'undefined' && window.localStorage) {
    try {
      window.localStorage.setItem(getStorageKey(userId), JSON.stringify(validated));
    } catch {
      // Ignore storage quota errors
    }
  }
  return validated;
}

export function resetWorkstationSettings(userId) {
  const defaults = { ...DEFAULT_WORKSTATION_SETTINGS };
  if (typeof window !== 'undefined' && window.localStorage) {
    try {
      window.localStorage.removeItem(getStorageKey(userId));
    } catch {
      // Ignore storage errors
    }
  }
  return defaults;
}
