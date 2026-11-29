/**
 * Neuro Resonence AI — Session-Based Analysis & 3D Resource Cache
 * 
 * Provides high-performance in-memory caching and session reuse for:
 * 1. Volumetric tumor burden calculations (WT, TC, ET cm³, slice cross-sections, relative burden)
 * 2. Patient metadata (voxel spacing, dimensions, coordinate systems)
 * 3. 3D brain and tumor surface meshes & pre-computed vertex attributes
 * 4. Multiplanar slice previews (Axial, Coronal, Sagittal)
 * 5. Active session state & data isolation across MRI sessions
 * 
 * Strict Isolation Rules:
 * - Never reuse one patient's analysis results for another patient.
 * - Invalidate affected cache on new MRI upload, session change, or explicit re-run.
 * - Prevent stale async race conditions from overriding active patient session.
 */

class SessionCacheManager {
  constructor() {
    this.activePatientId = null;
    this.activeSessionId = null;
    this.burdenCache = new Map(); // key: `${patientId}_${segSource}_${threshold}` -> burdenData
    this.metadataCache = new Map(); // key: patientId -> metadata
    this.meshCache = new Map(); // key: `${patientId}_${segSource}` -> meshData
    this.sliceCache = new Map(); // key: `${patientId}_${modality}_${plane}_${sliceIdx}` -> sliceData
    this.sessionData = new Map(); // key: sessionId -> sessionInfo
    this.listeners = new Set();
  }

  // --- Session & Patient Context Management ---

  setActiveSession(sessionId, patientId = null) {
    if (this.activeSessionId !== sessionId) {
      this.activeSessionId = sessionId;
      if (patientId) {
        this.activePatientId = patientId;
      } else {
        this.activePatientId = sessionId;
      }
      this.notify('session_change', { sessionId: this.activeSessionId, patientId: this.activePatientId });
    }
  }

  setActivePatient(patientId) {
    if (this.activePatientId !== patientId) {
      this.activePatientId = patientId;
      this.notify('patient_change', { patientId });
    }
  }

  getActivePatient() {
    return this.activePatientId;
  }

  getActiveSession() {
    return this.activeSessionId;
  }

  // --- Volumetric Burden Cache ---

  _getBurdenKey(patientId, segSource = 'prediction', confidenceThreshold = 0.90) {
    const thresh = confidenceThreshold !== null && confidenceThreshold !== undefined
      ? Number(confidenceThreshold).toFixed(2)
      : 'all';
    return `${patientId}::${segSource}::${thresh}`;
  }

  getBurden(patientId, segSource = 'prediction', confidenceThreshold = 0.90) {
    if (!patientId) return null;
    const key = this._getBurdenKey(patientId, segSource, confidenceThreshold);
    return this.burdenCache.get(key) || null;
  }

  setBurden(patientId, segSource, confidenceThreshold, data) {
    if (!patientId || !data) return;
    const key = this._getBurdenKey(patientId, segSource, confidenceThreshold);
    this.burdenCache.set(key, {
      ...data,
      _cachedAt: Date.now(),
      _patientId: patientId,
    });
    this.notify('burden_updated', { patientId, segSource, data });
  }

  hasBurden(patientId, segSource = 'prediction', confidenceThreshold = 0.90) {
    return this.getBurden(patientId, segSource, confidenceThreshold) !== null;
  }

  // --- Patient Metadata Cache ---

  getMetadata(patientId) {
    if (!patientId) return null;
    return this.metadataCache.get(patientId) || null;
  }

  setMetadata(patientId, metadata) {
    if (!patientId || !metadata) return;
    this.metadataCache.set(patientId, {
      ...metadata,
      _cachedAt: Date.now(),
    });
    this.notify('metadata_updated', { patientId, metadata });
  }

  // --- 3D Mesh Cache ---

  _getMeshKey(patientId, segSource = 'prediction') {
    return `${patientId}::${segSource}`;
  }

  getMeshData(patientId, segSource = 'prediction') {
    if (!patientId) return null;
    const key = this._getMeshKey(patientId, segSource);
    return this.meshCache.get(key) || null;
  }

  setMeshData(patientId, segSource, meshData) {
    if (!patientId || !meshData) return;
    const key = this._getMeshKey(patientId, segSource);
    this.meshCache.set(key, {
      ...meshData,
      _cachedAt: Date.now(),
    });
    this.notify('mesh_updated', { patientId, segSource });
  }

  // --- Session Data Aggregation ---

  setSessionData(sessionId, data) {
    if (!sessionId) return;
    const existing = this.sessionData.get(sessionId) || {};
    this.sessionData.set(sessionId, {
      ...existing,
      ...data,
      _updatedAt: Date.now(),
    });
    this.setActiveSession(sessionId, data?.patientId || sessionId);
  }

  getSessionData(sessionId) {
    if (!sessionId) return null;
    return this.sessionData.get(sessionId) || null;
  }

  isSessionWarm(patientId) {
    if (!patientId) return false;
    return this.metadataCache.has(patientId) || this.burdenCache.has(this._getBurdenKey(patientId, 'prediction', 0.90));
  }

  // --- Invalidation & Cleanup ---

  clearPatientCache(patientId) {
    if (!patientId) return;
    // Remove burden entries for this patient
    for (const key of this.burdenCache.keys()) {
      if (key.startsWith(`${patientId}::`)) {
        this.burdenCache.delete(key);
      }
    }
    // Remove mesh entries
    for (const key of this.meshCache.keys()) {
      if (key.startsWith(`${patientId}::`)) {
        this.meshCache.delete(key);
      }
    }
    // Remove metadata & slices
    this.metadataCache.delete(patientId);
    for (const key of this.sliceCache.keys()) {
      if (key.startsWith(`${patientId}::`)) {
        this.sliceCache.delete(key);
      }
    }
    this.notify('patient_cleared', { patientId });
  }

  clearSession(sessionId) {
    if (!sessionId) return;
    this.sessionData.delete(sessionId);
    this.clearPatientCache(sessionId);
    if (this.activeSessionId === sessionId) {
      this.activeSessionId = null;
    }
  }

  clearAll() {
    this.burdenCache.clear();
    this.metadataCache.clear();
    this.meshCache.clear();
    this.sliceCache.clear();
    this.sessionData.clear();
    this.activePatientId = null;
    this.activeSessionId = null;
    this.notify('cache_cleared', {});
  }

  // --- Observer Pattern for Reactive Updates ---

  subscribe(callback) {
    if (typeof callback === 'function') {
      this.listeners.add(callback);
      return () => this.listeners.delete(callback);
    }
    return () => {};
  }

  notify(event, payload) {
    for (const listener of this.listeners) {
      try {
        listener(event, payload);
      } catch (err) {
        console.error('SessionCache listener error:', err);
      }
    }
  }
}

// Global Singleton Instance
export const sessionCache = new SessionCacheManager();
export default sessionCache;
