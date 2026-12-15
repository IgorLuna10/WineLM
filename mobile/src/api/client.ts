import { getDeviceId } from '../lib/deviceId';
import { ApiError } from './errors';
import type { components } from './schema';

type BaseFinalResponse = components['schemas']['FinalResponse'];
type BaseDrinkWindow = NonNullable<
  NonNullable<BaseFinalResponse['drinking_guide']>['drink_window']
>;

export type FinalResponse = Omit<BaseFinalResponse, 'summary' | 'drinking_guide'> & {
  summary: BaseFinalResponse['summary'] & {
    vibe_tag?: string | null;
  };
  drinking_guide?:
    | (Omit<NonNullable<BaseFinalResponse['drinking_guide']>, 'drink_window'> & {
        drink_window: BaseDrinkWindow & {
          drink_from_year?: number | null;
          drink_to_year?: number | null;
          peak_year?: number | null;
        };
      })
    | null;
};

export type ScanHistoryItem = components['schemas']['ScanHistoryItem'];

export type DrinkStatus = 'young' | 'ready' | 'peak' | 'past' | 'unknown';
export type CellarStatus = 'in_cellar' | 'consumed' | 'wishlist';

export type CellarBottleCreate = components['schemas']['CellarBottleCreate'] & {
  drink_from_year?: number | null;
  drink_to_year?: number | null;
  peak_year?: number | null;
  status?: CellarStatus;
  tags?: string[];
};

export type CellarBottleResponse = components['schemas']['CellarBottleResponse'] & {
  drink_from_year?: number | null;
  drink_to_year?: number | null;
  peak_year?: number | null;
  status?: CellarStatus;
  tags?: string[];
  drink_status?: DrinkStatus;
  updated_at?: string | null;
};

export interface CellarBottleUpdate {
  bottle_count?: number;
  storage_location?: string | null;
  user_notes?: string | null;
  drink_window?: string | null;
  drink_from_year?: number | null;
  drink_to_year?: number | null;
  peak_year?: number | null;
  status?: CellarStatus;
  tags?: string[];
}

export interface ConsumeBottleRequest {
  quantity?: number;
  note?: string | null;
  occasion?: string | null;
  rating_private?: number | null;
}

export interface JournalEntryResponse {
  id: string;
  bottle_id?: string | null;
  wine_headline: string;
  vintage?: number | null;
  occasion?: string | null;
  rating_private?: number | null;
  note?: string | null;
  consumed_at: string;
  created_at?: string | null;
}

export interface ConsumeBottleResponse {
  bottle: CellarBottleResponse;
  journal_entry?: JournalEntryResponse | null;
}

export interface CellarStatsResponse {
  total_entries: number;
  total_bottles: number;
  by_type: Record<string, number>;
  by_drink_status: Record<string, number>;
  consumed_count: number;
  wishlist_count: number;
}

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

export const getCellar = (params?: {
  status?: string;
  drink_status?: string;
  q?: string;
}): Promise<CellarBottleResponse[]> => {
  const qs = new URLSearchParams();
  if (params?.status && params.status !== 'all') qs.set('status', params.status);
  if (params?.drink_status && params.drink_status !== 'all') qs.set('drink_status', params.drink_status);
  if (params?.q && params.q.trim()) qs.set('q', params.q.trim());
  const suffix = qs.toString() ? `?${qs.toString()}` : '';
  return request<CellarBottleResponse[]>(`/api/v1/cellar${suffix}`);
};

export const getCellarStats = (): Promise<CellarStatsResponse> =>
  request<CellarStatsResponse>('/api/v1/cellar/stats');

export const addCellarBottle = (
  bottle: CellarBottleCreate
): Promise<CellarBottleResponse> =>
  request<CellarBottleResponse>('/api/v1/cellar', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(bottle),
  });

export const updateCellarBottle = (
  id: string,
  patch: CellarBottleUpdate
): Promise<CellarBottleResponse> =>
  request<CellarBottleResponse>(`/api/v1/cellar/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });

export const consumeCellarBottle = (
  id: string,
  body: ConsumeBottleRequest = {}
): Promise<ConsumeBottleResponse> =>
  request<ConsumeBottleResponse>(`/api/v1/cellar/${id}/consume`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ quantity: 1, ...body }),
  });

export const deleteBottle = (
  id: string | number
): Promise<{ status: string; bottle_id: string }> =>
  request<{ status: string; bottle_id: string }>(`/api/v1/cellar/${id}`, {
    method: 'DELETE',
  });

export const getJournal = (): Promise<JournalEntryResponse[]> =>
  request<JournalEntryResponse[]>('/api/v1/journal');
