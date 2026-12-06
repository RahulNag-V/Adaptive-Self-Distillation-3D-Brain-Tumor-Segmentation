/**
 * NeuroSeg 3D - Segmentation API Service
 * Connects directly to FastAPI backend for upload, validation, and real inference.
 */

import { request, API_BASE_URL } from './client';
import sessionCache from '../utils/sessionCache';

/**
 * Checks server health status and model checkpoint readiness.
 * GET /api/health
 */
export async function checkHealth() {
  return request('/api/health');
}

/**
 * Checks deep readiness including checkpoint availability and CUDA/model status.
 * Returns parsed JSON even when HTTP 503 degraded so callers can inspect `error`.
 * GET /api/ready
 */
export async function checkReady() {
  const res = await fetch(`${API_BASE_URL}/api/ready`);
  let data = null;
  try {
    data = await res.json();
  } catch {
    data = { status: res.ok ? 'ready' : 'degraded', error: `HTTP ${res.status}` };
  }
  return { ok: res.ok, httpStatus: res.status, ...data };
}

/**
 * Uploads multimodal MRI scans (FLAIR, T1, T1ce, T2) and optional ground truth (seg).
 * POST /api/upload
 */
export async function uploadMRI(files, patientCaseId = null) {
  const formData = new FormData();
  if (files.flair) formData.append('flair', files.flair);
  if (files.t1) formData.append('t1', files.t1);
  if (files.t1ce) formData.append('t1ce', files.t1ce);
  if (files.t2) formData.append('t2', files.t2);
  if (files.seg) formData.append('seg', files.seg);
  if (files.ct) formData.append('ct', files.ct);
  if (patientCaseId && patientCaseId !== 'mri' && patientCaseId !== 'ct') {
    formData.append('patient_case_id', patientCaseId);
  }

  return request('/api/upload', {
    method: 'POST',
    body: formData,
  });
}

/**
 * Save patient information for a new MRI case before scan upload.
 * POST /api/cases/patient-info
 */
export async function savePatientCaseInfo(payload) {
  return request('/api/cases/patient-info', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

/**
 * Retrieve saved patient information for an authorized case.
 * GET /api/cases/{caseId}/patient-info
 */
export async function getPatientCaseInfo(caseId) {
  return request(`/api/cases/${encodeURIComponent(caseId)}/patient-info`, {
    method: 'GET',
  });
}

/**
 * Update saved patient information for an authorized case.
 * PUT /api/cases/{caseId}/patient-info
 */
export async function updatePatientCaseInfo(caseId, payload) {
  return request(`/api/cases/${encodeURIComponent(caseId)}/patient-info`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

/**
 * Delete saved patient information for an authorized case.
 * DELETE /api/cases/{caseId}/patient-info
 */
export async function deletePatientCaseInfo(caseId) {
  return request(`/api/cases/${encodeURIComponent(caseId)}/patient-info`, {
    method: 'DELETE',
  });
}

/**
 * Validates uploaded session files for NIfTI conformity, dimensional parity, and completeness.
 * POST /api/validate
 */
export async function validateMRI(sessionId) {
  return request('/api/validate', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      session_id: sessionId,
    }),
  });
}

/**
 * Preloads an existing validation case (e.g. BraTS2021_01069) from repository data
 * into an ephemeral session for testing.
 * POST /api/load-subject/{subject_id}
 */
export async function loadValidationSubject(subjectId = 'BraTS2021_01069') {
  return request(`/api/load-subject/${subjectId}`, {
    method: 'POST',
  });
}

/**
 * Triggers full-volume sliding-window inference using the trained Adaptive model.
 * POST /api/segment
 */
export async function runSegmentation(sessionId) {
  return request('/api/segment', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      session_id: sessionId,
    }),
  });
}

/**
 * Fetches completed segmentation results by session ID.
 * GET /api/results/{sessionId}
 */
export async function getSegmentationResult(sessionId) {
  return request(`/api/results/${sessionId}`);
}

/**
 * Helper to construct streaming URL for prediction or MRI NIfTI files.
 */
export function getSessionFileUrl(sessionId, filename) {
  return `${API_BASE_URL}/api/sessions/${sessionId}/file/${filename}`;
}

/**
 * Discovers and lists all BraTS 2021 subjects with available modalities and split tags.
 * GET /api/patients
 */
export async function getPatients() {
  return request('/api/patients');
}

/**
 * Retrieves spatial dimensions, voxel spacing, and tumor volumetrics for a patient.
 * GET /api/patients/{patient_id}
 */
export async function getPatientMetadata(patientId) {
  return request(`/api/patients/${patientId}`);
}

/**
 * Constructs direct URL for real-time 2D MRI and segmentation slice streaming.
 */
export function getSliceUrl({
  patientId,
  plane = 'axial',
  index = 75,
  modality = 'flair',
  segSource = 'ground_truth',
  showWt = true,
  showTc = true,
  showEt = true,
  opacity = 0.75,
  showOverlay = true,
  timestamp = null,
  confidenceThreshold = null,
}) {
  const params = new URLSearchParams({
    patient_id: patientId,
    plane,
    index: String(index),
    modality: modality.toLowerCase(),
    seg_source: segSource,
    show_wt: String(showWt),
    show_tc: String(showTc),
    show_et: String(showEt),
    opacity: String(opacity),
    show_overlay: String(showOverlay),
  });
  if (confidenceThreshold !== null && confidenceThreshold !== undefined) {
    params.append('confidence_threshold', String(confidenceThreshold));
  }
  if (timestamp) {
    params.append('t', String(timestamp));
  }
  return `${API_BASE_URL}/api/volume/slice?${params.toString()}`;
}

/**
 * Runs real Adaptive UNETR sliding-window inference on a patient volume.
 * POST /api/patients/{patient_id}/predict
 */
export async function runPatientPrediction(patientId) {
  return request(`/api/patients/${patientId}/predict`, {
    method: 'POST',
  });
}

/**
 * Fetches quantitative tumor burden, affected slice extents, relative intracranial percentage,
 * 3D connected components, and experimental research categorization for a patient based on real MRI and segmentation masks.
 * GET /api/patients/{patient_id}/tumor-burden?seg_source={seg_source}&confidence_threshold={confidenceThreshold}
 */
export async function getPatientTumorBurden(patientId, segSource = 'ground_truth', confidenceThreshold = null) {
  let url = `/api/patients/${patientId}/tumor-burden?seg_source=${encodeURIComponent(segSource)}`;
  if (confidenceThreshold !== null && confidenceThreshold !== undefined) {
    url += `&confidence_threshold=${encodeURIComponent(confidenceThreshold)}`;
  }
  return request(url);
}

/**
 * Fetches authentic 3D surface meshes (WT, TC, ET) extracted from the real volumetric
 * segmentation mask using Marching Cubes, formatted and scaled for Three.js.
 * GET /api/patients/{patient_id}/mesh?seg_source={seg_source}&confidence_threshold={confidenceThreshold}
 */
export async function getPatientTumorMesh(patientId, segSource = 'ground_truth', confidenceThreshold = null) {
  let url = `/api/patients/${patientId}/mesh?seg_source=${encodeURIComponent(segSource)}`;
  if (confidenceThreshold !== null && confidenceThreshold !== undefined) {
    url += `&confidence_threshold=${encodeURIComponent(confidenceThreshold)}`;
  }
  return request(url);
}

/**
 * Pre-warms session resources (volumetric burden, metadata, and 3D meshes)
 * concurrently during the upload/segmentation preparation window.
 */
export async function preloadSessionAnalysis(sessionId, segSource = 'prediction', confidenceThreshold = 0.90) {
  if (!sessionId) return null;
  sessionCache.setActiveSession(sessionId);

  const tasks = [];

  // 1. Preload Volumetric Burden
  if (!sessionCache.hasBurden(sessionId, segSource, confidenceThreshold)) {
    tasks.push(
      getPatientTumorBurden(sessionId, segSource, confidenceThreshold)
        .then((burden) => {
          if (burden && burden.success) {
            sessionCache.setBurden(sessionId, segSource, confidenceThreshold, burden);
          }
          return burden;
        })
        .catch((err) => {
          console.warn('Preload burden warning:', err);
          return null;
        })
    );
  }

  // 2. Preload Patient Metadata
  if (!sessionCache.getMetadata(sessionId)) {
    tasks.push(
      getPatientMetadata(sessionId)
        .then((meta) => {
          if (meta) {
            sessionCache.setMetadata(sessionId, meta);
          }
          return meta;
        })
        .catch((err) => {
          console.warn('Preload metadata warning:', err);
          return null;
        })
    );
  }

  // 3. Preload 3D Meshes
  if (!sessionCache.getMeshData(sessionId, segSource)) {
    tasks.push(
      getPatientTumorMesh(sessionId, segSource, confidenceThreshold)
        .then((mesh) => {
          if (mesh && mesh.has_mesh) {
            sessionCache.setMeshData(sessionId, segSource, mesh);
          }
          return mesh;
        })
        .catch((err) => {
          console.warn('Preload mesh warning:', err);
          return null;
        })
    );
  }

  await Promise.allSettled(tasks);
  return {
    burden: sessionCache.getBurden(sessionId, segSource, confidenceThreshold),
    metadata: sessionCache.getMetadata(sessionId),
    mesh: sessionCache.getMeshData(sessionId, segSource),
  };
}
