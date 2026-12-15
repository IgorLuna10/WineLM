import { v4 as uuid } from 'uuid';
import { getDeviceId } from '../lib/deviceId';
import {
  clearSupabaseSession,
  getAccessToken,
  refreshAccessToken,
} from '../auth/supabase';
import { ApiError } from './errors';
import type { components } from './schema';

export type FinalResponse = components['schemas']['FinalResponse'];

export type ScanHistoryItem = components['schemas']['ScanHistoryItem'];

export type DrinkStatus = 'young' | 'ready' | 'peak' | 'past' | 'unknown';
export type CellarStatus = 'in_cellar' | 'consumed' | 'wishlist';

export type CellarBottleCreate = Omit<
  components['schemas']['CellarBottleCreate'],
  'status' | 'bottle_count' | 'remind'
> & {
  bottle_count?: number;
  status?: CellarStatus;
  remind?: boolean;
};

export type CellarBottleResponse = Omit<
  components['schemas']['CellarBottleResponse'],
  'status' | 'drink_status' | 'rev' | 'remind'
> & {
  status?: CellarStatus;
  drink_status?: DrinkStatus;
  rev?: number;
  remind?: boolean;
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

export interface MeUserPayload {
  id: string;
  display_name?: string | null;
  email_masked?: string | null;
  locale: string;
  units: 'metric' | 'imperial';
}

export interface MeResponse {
  user?: MeUserPayload | null;
  plan: 'guest' | 'free' | 'plus';
  entitlement?: Record<string, unknown> | null;
  usage: Record<string, unknown>;
  limits: Record<string, unknown>;
  flags: Record<string, unknown>;
}

export interface ClaimResponse {
  moved_scans: number;
  moved_cellar: number;
  moved_journal: number;
  already_claimed: boolean;
}

const BASE = import.meta.env.VITE_API_BASE_URL ?? 'https://winelm-api.onrender.com';

async function parseErrorEnvelope(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    if (body && typeof body === 'object' && 'error' in body && body.error) {
      const { code, message, ...extras } = body.error as {
        code?: string;
        message?: string;
        [k: string]: unknown;
      };
      return new ApiError(res.status, code, message, extras);
    }
  } catch {
    // Non-JSON error body
  }
  return new ApiError(res.status);
}

async function request<T>(
  path: string,
  init: RequestInit = {},
  timeoutMs = 15_000,
  retriedAuth = false
): Promise<T> {
  const deviceId = await getDeviceId();
  const token = await getAccessToken();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const headers: Record<string, string> = {
      ...(init.headers as Record<string, string> | undefined),
      'X-Device-ID': deviceId,
    };
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    const res = await fetch(`${BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers,
    });

    if (!res.ok) {
      const apiErr = await parseErrorEnvelope(res);
      // §3.3: On 401 invalid_token, refresh once, retry once, else sign out to guest
      if (res.status === 401 && apiErr.code === 'invalid_token' && !retriedAuth && token) {
        const refreshed = await refreshAccessToken();
        if (refreshed) {
          return await request<T>(path, init, timeoutMs, true);
        }
        await clearSupabaseSession();
      }
      throw apiErr;
    }

    return res.status === 204 ? (null as T) : await res.json();
  } finally {
    clearTimeout(timer);
  }
}

export function explain(
  front: Blob,
  back?: Blob,
  options?: { refineOf?: string; idempotencyKey?: string }
): Promise<FinalResponse> {
  const form = new FormData();
  form.append('files', front, 'front.jpg');
  if (back) {
    form.append('files', back, 'back.jpg');
  }
  if (options?.refineOf) {
    form.append('refine_of', options.refineOf);
  }
  const idemKey = options?.idempotencyKey ?? uuid();
  return request<FinalResponse>(
    '/api/v1/explain',
    {
      method: 'POST',
      body: form,
      headers: { 'X-Idempotency-Key': idemKey },
    },
    45_000
  );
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

// Phase 1 Account Endpoints
export const getMe = (): Promise<MeResponse> => request<MeResponse>('/api/v1/me');

export const patchMe = (patch: {
  display_name?: string | null;
  locale?: 'en' | 'fr' | 'pt';
  units?: 'metric' | 'imperial';
}): Promise<MeUserPayload> =>
  request<MeUserPayload>('/api/v1/me', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });

export const claimGuestData = (): Promise<ClaimResponse> =>
  request<ClaimResponse>('/api/v1/auth/claim', { method: 'POST' });

export const linkAppleAuthCode = (authorizationCode: string): Promise<{ linked: boolean }> =>
  request<{ linked: boolean }>('/api/v1/auth/apple/link', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ authorization_code: authorizationCode }),
  });

export const exportMyData = (): Promise<Record<string, unknown>> =>
  request<Record<string, unknown>>('/api/v1/me/export');

export const deleteMyAccount = (): Promise<null> =>
  request<null>('/api/v1/me/account', { method: 'DELETE' });

// Phase 2 Billing & Config Endpoints
export const syncBilling = (): Promise<MeResponse> =>
  request<MeResponse>('/api/v1/billing/sync', { method: 'POST' });

export const getRemoteConfig = (): Promise<Record<string, unknown>> =>
  request<Record<string, unknown>>('/api/v1/config');

// Phase 4 Tonight & Photo Upload Endpoints
export interface TonightBottleMatch {
  rank: number;
  locked: boolean;
  score: number;
  bottle_id: string;
  headline: string;
  vintage?: number | null;
  appellation?: string | null;
  wine_type?: string | null;
  bottle_count?: number;
  drink_window?: string | null;
  drink_status: string;
  why: string[];
}

export interface TonightStyleMatch {
  label: string;
  wine_type: string;
  grapes: string[];
  example_appellations: string[];
  serve_temp_c: string;
  why: string;
}

export interface TonightResponse {
  mode: 'cellar' | 'styles';
  bottles: TonightBottleMatch[];
  styles: TonightStyleMatch[];
  quota?: Record<string, unknown>;
}

export const postTonight = (body: {
  dish_tags: string[];
  guests?: number;
  source?: 'cellar' | 'any';
}): Promise<TonightResponse> =>
  request<TonightResponse>('/api/v1/tonight', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

export const requestPhotoUploadUrl = (body: {
  kind: 'thumb' | 'front' | 'back';
  content_type: string;
  bytes: number;
}): Promise<{ key: string; bucket: string; upload_url: string; expires_in: number }> =>
  request('/api/v1/photos/upload-url', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
