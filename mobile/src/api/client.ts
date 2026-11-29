import { getDeviceId } from '../lib/deviceId';
import { ApiError } from './errors';
import type { components } from './schema';

export type FinalResponse = components['schemas']['FinalResponse'];
export type ScanHistoryItem = components['schemas']['ScanHistoryItem'];
export type CellarBottleResponse = components['schemas']['CellarBottleResponse'];
export type CellarBottleCreate = components['schemas']['CellarBottleCreate'];

const BASE = import.meta.env.VITE_API_BASE_URL ?? 'https://winelm-api.onrender.com';

async function request<T = unknown>(
  path: string,
  init: RequestInit = {},
  timeoutMs = 30_000
): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  const deviceId = await getDeviceId();

  try {
    const res = await fetch(`${BASE}${path}`, {
      ...init,
      signal: ctrl.signal,
      headers: {
        ...init.headers,
        'X-Device-ID': deviceId,
      },
    });
    if (!res.ok) throw new ApiError(res.status);
    return res.status === 204 ? (null as T) : await res.json();
  } finally {
    clearTimeout(timer);
  }
}

export function explain(front: Blob, back?: Blob): Promise<FinalResponse> {
  const form = new FormData();
  form.append('files', front, 'front.jpg');
  if (back) {
    form.append('files', back, 'back.jpg');
  }
  return request<FinalResponse>('/api/v1/explain', { method: 'POST', body: form }, 45_000);
}

export const getHistory = (): Promise<ScanHistoryItem[]> =>
  request<ScanHistoryItem[]>('/api/v1/history');

export const getHistoryDetail = (id: string): Promise<{ id: string; response: FinalResponse }> =>
  request<{ id: string; response: FinalResponse }>(`/api/v1/history/${id}`);

export const getCellar = (): Promise<CellarBottleResponse[]> =>
  request<CellarBottleResponse[]>('/api/v1/cellar');

export const addCellarBottle = (
  bottle: CellarBottleCreate
): Promise<CellarBottleResponse> =>
  request<CellarBottleResponse>('/api/v1/cellar', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(bottle),
  });

export const deleteBottle = (
  id: string | number
): Promise<{ status: string; bottle_id: string }> =>
  request<{ status: string; bottle_id: string }>(`/api/v1/cellar/${id}`, {
    method: 'DELETE',
  });
