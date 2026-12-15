/**
 * Privacy-first TelemetryDeck analytics wrapper (§12).
 *
 * - Uses a random per-install UUID persisted in localStorage (no email, no user ID, no IPFA).
 * - Never sends PII; strips any accidentally passed sensitive keys.
 * - Safe no-op when `VITE_TELEMETRYDECK_APP_ID` is unset or offline.
 */

const INSTALL_ID_KEY = 'winelm_telemetry_install_id_v1';
const TELEMETRYDECK_ENDPOINT = 'https://nom.telemetrydeck.com/v2/';

export type AnalyticsEventName =
  | 'app_open'
  | 'onboarding_complete'
  | 'scan_start'
  | 'scan_success'
  | 'scan_fail'
  | 'quota_warning_shown'
  | 'quota_block_shown'
  | 'sign_in_start'
  | 'sign_in_success'
  | 'claim_device_success'
  | 'paywall_view'
  | 'plan_selected'
  | 'trial_start'
  | 'purchase_success'
  | 'purchase_cancel'
  | 'restore_tap'
  | 'restore_success'
  | 'cellar_add'
  | 'cellar_limit_block'
  | 'reminder_enabled'
  | 'tonight_query'
  | 'serve_plan_created'
  | 'share_card';

export type AnalyticsProps = Record<string, string | number | boolean | null | undefined>;

const BLOCKED_KEYS = new Set([
  'email',
  'user_id',
  'userid',
  'token',
  'authorization',
  'password',
  'phone',
  'name',
  'display_name',
  'ip',
]);

function generateRandomId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `inst-${Math.random().toString(36).slice(2)}-${Date.now().toString(36)}`;
}

export function getAnonymousInstallId(): string {
  try {
    const existing = localStorage.getItem(INSTALL_ID_KEY);
    if (existing) return existing;
    const created = generateRandomId();
    localStorage.setItem(INSTALL_ID_KEY, created);
    return created;
  } catch {
    return generateRandomId();
  }
}

export function sanitizeAnalyticsPayload(props?: AnalyticsProps): Record<string, string> {
  if (!props) return {};
  const clean: Record<string, string> = {};
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null) continue;
    if (BLOCKED_KEYS.has(k.toLowerCase())) continue;
    clean[k] = String(v).slice(0, 120);
  }
  return clean;
}

export async function trackEvent(
  type: AnalyticsEventName,
  props?: AnalyticsProps,
  appIdOverride?: string,
): Promise<boolean> {
  const appId = (
    appIdOverride ??
    (import.meta.env?.VITE_TELEMETRYDECK_APP_ID as string | undefined) ??
    ''
  ).trim();
  if (!appId) return false;

  const isTestMode = Boolean(import.meta.env?.DEV);
  const body = JSON.stringify([
    {
      appID: appId,
      clientUser: getAnonymousInstallId(),
      type,
      payload: sanitizeAnalyticsPayload(props),
      isTestMode: isTestMode ? 'true' : 'false',
    },
  ]);

  try {
    const res = await fetch(TELEMETRYDECK_ENDPOINT, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      keepalive: true,
    });
    return res.ok;
  } catch {
    return false;
  }
}
