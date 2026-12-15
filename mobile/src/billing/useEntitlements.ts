import { useSession } from '../auth/useSession';

export interface ScanQuotaInfo {
  used: number;
  limit: number;
  remaining: number;
  resetsAt: string | null;
  softFallback: boolean;
}

export function useEntitlements() {
  const { me, isPlus, isSignedIn, openPaywall, openUpgradeSheet, openAuthSheet, refreshMe, syncBillingNow } =
    useSession();

  const plan = me?.plan ?? (isSignedIn ? 'free' : 'guest');
  const rawScan = (me?.usage?.scan ?? null) as
    | { used?: number; limit?: number; remaining?: number; resets_at?: string | null; soft_fallback?: boolean }
    | null;

  const scanQuota: ScanQuotaInfo | null = rawScan
    ? {
        used: Number(rawScan.used ?? 0),
        limit: Number(rawScan.limit ?? (plan === 'guest' ? 3 : 10)),
        remaining: Number(rawScan.remaining ?? 0),
        resetsAt: rawScan.resets_at ?? null,
        softFallback: Boolean(rawScan.soft_fallback),
      }
    : null;

  const billingIssue =
    me?.entitlement &&
    typeof me.entitlement === 'object' &&
    (me.entitlement as { status?: string }).status === 'billing_retry';

  return {
    plan,
    isPlus,
    isSignedIn,
    scanQuota,
    billingIssue: Boolean(billingIssue),
    openPaywall,
    openUpgradeSheet,
    openAuthSheet,
    refreshMe,
    syncBillingNow,
  };
}
