import { API_BASE_URL } from '../api/client';

async function parseError(response, fallbackMessage) {
  let detail = fallbackMessage;
  try {
    const data = await response.json();
    if (typeof data?.detail === 'string') {
      detail = data.detail;
    } else if (Array.isArray(data?.detail) && data.detail.length > 0) {
      detail = data.detail.map((d) => d.msg || d.message || JSON.stringify(d)).join('; ');
    } else if (data?.message) {
      detail = data.message;
    }
  } catch {
    // non-JSON response
  }
  const err = new Error(detail);
  err.status = response.status;
  return err;
}

export async function fetchMyClinicalProfile(token) {
  const response = await fetch(`${API_BASE_URL}/api/profile/me`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/json',
    },
    cache: 'no-store',
  });
  if (!response.ok) {
    throw await parseError(response, 'Unable to load Doctor & Hospital Profile.');
  }
  return response.json();
}

export async function updateMyClinicalProfile(token, payload) {
  const response = await fetch(`${API_BASE_URL}/api/profile/me`, {
    method: 'PUT',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
    cache: 'no-store',
  });
  if (!response.ok) {
    throw await parseError(response, 'Failed to save Doctor & Hospital Profile.');
  }
  return response.json();
}

export async function uploadHospitalLogo(token, file) {
  const formData = new FormData();
  formData.append('file', file);
  const response = await fetch(`${API_BASE_URL}/api/profile/hospital-logo`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
    },
    body: formData,
    cache: 'no-store',
  });
  if (!response.ok) {
    throw await parseError(response, 'Failed to upload hospital logo.');
  }
  return response.json();
}

export async function deleteHospitalLogo(token) {
  const response = await fetch(`${API_BASE_URL}/api/profile/hospital-logo`, {
    method: 'DELETE',
    headers: {
      Authorization: `Bearer ${token}`,
    },
    cache: 'no-store',
  });
  if (!response.ok) {
    throw await parseError(response, 'Failed to remove hospital logo.');
  }
  return response.json();
}

export async function fetchHospitalLogoObjectUrl(token) {
  const response = await fetch(`${API_BASE_URL}/api/profile/hospital-logo`, {
    method: 'GET',
    headers: {
      Authorization: `Bearer ${token}`,
    },
    cache: 'no-store',
  });
  if (response.status === 404) {
    return null;
  }
  if (!response.ok) {
    return null;
  }
  const blob = await response.blob();
  return window.URL.createObjectURL(blob);
}
