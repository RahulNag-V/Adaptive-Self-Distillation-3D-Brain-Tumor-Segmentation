import { API_BASE_URL } from '../api/client';

async function parseExportError(response, fallback) {
  let detail = fallback;
  try {
    const data = await response.json();
    if (typeof data?.detail === 'string') {
      detail = data.detail;
    } else if (data?.message) {
      detail = data.message;
    }
  } catch {
    // ignore
  }
  const err = new Error(detail);
  err.status = response.status;
  return err;
}

export async function authorizeReportPrint(token, payload) {
  const response = await fetch(`${API_BASE_URL}/api/reports/export/authorize-print`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(payload),
    cache: 'no-store',
  });
  if (!response.ok) {
    throw await parseExportError(response, 'Unable to authorize report printing.');
  }
  return response.json();
}

export async function downloadAuthorizedReportPdf(token, payload) {
  const response = await fetch(`${API_BASE_URL}/api/reports/export/pdf`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(payload),
    cache: 'no-store',
  });
  if (!response.ok) {
    throw await parseExportError(response, 'Unable to generate authorized PDF report.');
  }
  return response.blob();
}
