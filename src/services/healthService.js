import axios from 'axios';
import { getBackendOrigin } from '@/utils/env';

/**
 * Calls the real Django backend GET /health/ endpoint.
 * Never returns hardcoded fallback data.
 */
export async function fetchBackendHealth() {
  const url = `${getBackendOrigin()}/health/`;
  const response = await axios.get(url, {
    timeout: 5000,
    headers: { Accept: 'application/json' },
  });
  return response.data;
}
