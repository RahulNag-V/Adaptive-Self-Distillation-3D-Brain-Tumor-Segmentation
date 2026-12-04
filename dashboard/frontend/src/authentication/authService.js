import { client } from '../api/client';

export async function fetchBackendAuthStatus() {
  const res = await client.get('/api/auth/status');
  return res.data;
}
