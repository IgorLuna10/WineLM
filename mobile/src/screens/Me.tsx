import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { patchMe } from '../api/client';
import { useSession } from '../auth/useSession';
import { useEntitlements } from '../billing/useEntitlements';
import { restoreStorePurchases } from '../billing/purchases';
import { hasAiConsent, setAiConsent } from '../lib/consent';
import { getDeviceId } from '../lib/deviceId';
import { PRIVACY_URL, TERMS_URL } from '../lib/config';
import { useTutorialStore } from '../store/useTutorialStore';

export default function Me() {
  const nav = useNavigate();
  const {
    isConfigured,
    isSignedIn,
    me,
    openAuthSheet,
    signOut,
    deleteAccount,
    downloadExport,
    refreshMe,
    syncBillingNow,
  } = useSession();
  const { plan, isPlus, scanQuota, openPaywall } = useEntitlements();

  const [deviceId, setDeviceId] = useState('');
  const [aiEnabled, setAiEnabled] = useState(true);
  const [units, setUnits] = useState<'metric' | 'imperial'>(me?.user?.units ?? 'metric');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getDeviceId().then(setDeviceId).catch(() => {});
    hasAiConsent().then(setAiEnabled).catch(() => {});
  }, []);

  useEffect(() => {
    if (me?.user?.units) setUnits(me.user.units);
  }, [me?.user?.units]);

  const initial = (me?.user?.display_name || me?.user?.email_masked || 'W')[0]?.toUpperCase() ?? 'W';

  async function handleUnitsChange(next: 'metric' | 'imperial') {
    setUnits(next);
    if (!isSignedIn) return;
    try {
      await patchMe({ units: next });
      await refreshMe();
    } catch {
      // Keep local choice
    }
  }

  async function handleExport() {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const bundle = await downloadExport();
      const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `winelm-export-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      setStatusMsg('JSON data export downloaded.');
    } catch {
      setErrorMsg('Could not export your data right now.');
    } finally {
      setBusy(false);
    }
  }

  async function handleRestore() {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      await restoreStorePurchases();
      await syncBillingNow();
      setStatusMsg('Purchases restored.');
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : 'Could not restore purchases.');
    } finally {
      setBusy(false);
    }
  }

  async function handleDelete() {
    const msg = isSignedIn
      ? 'This deletes your account and all data permanently. It does not cancel your Apple subscription — cancel it in iOS Settings -> Subscriptions. Continue?'
      : 'Permanently delete all guest scan history and cellar data for this device?';
    if (!window.confirm(msg)) return;
    setBusy(true);
    setErrorMsg(null);
    try {
      if (isSignedIn) {
        await deleteAccount();
      } else {
        const base = import.meta.env.VITE_API_BASE_URL ?? 'https://winelm-api.onrender.com';
        await fetch(`${base}/api/v1/me`, {
          method: 'DELETE',
          headers: { 'X-Device-ID': deviceId },
        });
      }
      setStatusMsg('All data deleted.');
      await refreshMe();
    } catch {
      setErrorMsg('Could not delete data. Please try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4 py-4 max-w-lg mx-auto">
      <header>
        <h1 className="text-2xl font-serif font-semibold tracking-tight text-[#F6EFEA]">Me</h1>
        <p className="text-xs text-[#B9A9AD]">Account, plan, and privacy controls</p>
      </header>

      {statusMsg && (
        <div role="status" className="rounded-2xl bg-[#41D6A0]/15 border border-[#41D6A0]/30 p-3.5 text-xs text-[#41D6A0]">
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div role="alert" className="rounded-2xl bg-[#FF6B7A]/15 border border-[#FF6B7A]/30 p-3.5 text-xs text-[#FF6B7A]">
          {errorMsg}
        </div>
      )}

      {/* Profile / Guest Header Card */}
      <section className="rounded-[28px] border border-white/10 bg-surface p-5 space-y-4 shadow-xl">
        {isSignedIn ? (
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-wine-soft border border-wine/35 text-lg font-serif font-bold text-wine-light">
                {initial}
              </div>
              <div className="min-w-0">
                <p className="font-semibold text-[#F6EFEA] truncate">
                  {me?.user?.display_name || 'WineLM Member'}
                </p>
                <p className="text-xs text-[#B9A9AD] truncate">
                  {me?.user?.email_masked || 'Apple Private Email'}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void signOut()}
              className="rounded-xl border border-white/12 bg-surface-2 px-3 py-1.5 text-xs font-semibold text-[#B9A9AD] hover:text-white"
            >
              Sign out
            </button>
          </div>
        ) : (
          <div className="space-y-3">
            <div>
              <p className="text-base font-serif font-semibold text-[#F6EFEA]">Guest Mode</p>
              <p className="mt-1 text-xs text-[#B9A9AD] leading-relaxed">
                Optional account. Sign in with Apple or email code to unlock 10 monthly scans and sync your cellar across devices.
              </p>
            </div>
            <button
              type="button"
              onClick={() => openAuthSheet('Keep your cellar safe and in sync across devices.')}
              className="flex min-h-11 w-full items-center justify-center rounded-2xl bg-wine px-4 py-2.5 text-xs font-bold text-white shadow-[0_6px_18px_rgba(179,37,82,0.4)] hover:bg-wine-dark"
            >
              {isConfigured ? 'Sign in or create free account' : 'Sign in'}
            </button>
          </div>
        )}

        {/* Plan Card */}
        <div className="rounded-2xl bg-surface-2 border border-white/8 p-4 flex items-center justify-between gap-3">
          <div>
            <span className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#F2DDAA]">
              Current Plan
            </span>
            <p className="mt-0.5 text-base font-bold capitalize text-[#F6EFEA]">
              {plan === 'plus' ? 'WineLM Plus' : plan === 'free' ? 'Free Account' : 'Guest'}
            </p>
            {scanQuota && (
              <p className="text-xs text-[#B9A9AD] tabular-nums">
                {scanQuota.remaining} of {scanQuota.limit} scans left
              </p>
            )}
          </div>
          {!isPlus && (
            <button
              type="button"
              onClick={() => openPaywall('me_tab')}
              className="rounded-xl bg-[#F2DDAA] px-3.5 py-2 text-xs font-bold text-[#0D090C] active:scale-95 transition-transform"
            >
              Try Plus
            </button>
          )}
        </div>
      </section>

      {/* Preferences & AI Consent */}
      <section className="rounded-[28px] border border-white/10 bg-surface p-5 space-y-4">
        <h2 className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#7C6B71]">
          Preferences &amp; Privacy
        </h2>

        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="text-sm font-semibold text-[#F6EFEA]">Temperature Units</p>
            <p className="text-xs text-[#B9A9AD]">Serving guide display preference</p>
          </div>
          <div className="flex rounded-full bg-surface-2 p-1 border border-white/10 text-xs font-semibold">
            <button
              type="button"
              onClick={() => void handleUnitsChange('metric')}
              className={`rounded-full px-3 py-1 ${units === 'metric' ? 'bg-wine text-white' : 'text-[#B9A9AD]'}`}
            >
              °C
            </button>
            <button
              type="button"
              onClick={() => void handleUnitsChange('imperial')}
              className={`rounded-full px-3 py-1 ${units === 'imperial' ? 'bg-wine text-white' : 'text-[#B9A9AD]'}`}
            >
              °F
            </button>
          </div>
        </div>

        <div className="border-t border-white/8 pt-4 flex items-start justify-between gap-3">
          <div>
            <p className="text-sm font-semibold text-[#F6EFEA]">AI Label Processing (Google Gemini)</p>
            <p className="text-xs text-[#B9A9AD] leading-relaxed">
              Required to read wine labels from photos. Turn off anytime to pause scanning.
            </p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={aiEnabled}
            aria-label="Allow AI label processing with Google Gemini"
            onClick={async () => {
              const next = !aiEnabled;
              setAiEnabled(next);
              await setAiConsent(next);
            }}
            className={`relative inline-flex h-7 w-12 shrink-0 items-center rounded-full border transition-colors ${
              aiEnabled ? 'bg-wine border-wine' : 'bg-surface-2 border-white/15'
            }`}
          >
            <span
              className={`inline-block h-5 w-5 transform rounded-full bg-white transition-transform ${
                aiEnabled ? 'translate-x-6' : 'translate-x-1'
              }`}
            />
          </button>
        </div>
      </section>

      {/* Data, Support & Legal */}
      <section className="rounded-[28px] border border-white/10 bg-surface p-5 space-y-2.5 text-xs">
        <h2 className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#7C6B71] pb-1">
          Data &amp; Support
        </h2>

        {isSignedIn && (
          <button
            type="button"
            disabled={busy}
            onClick={handleExport}
            className="flex w-full items-center justify-between rounded-2xl bg-surface-2 border border-white/8 px-4 py-3 font-semibold text-[#F6EFEA] hover:bg-white/10"
          >
            <span>Export my data (JSON)</span>
            <span className="text-[#7C6B71]">→</span>
          </button>
        )}

        <button
          type="button"
          disabled={busy}
          onClick={handleRestore}
          className="flex w-full items-center justify-between rounded-2xl bg-surface-2 border border-white/8 px-4 py-3 font-semibold text-[#F6EFEA] hover:bg-white/10"
        >
          <span>Restore purchases</span>
          <span className="text-[#7C6B71]">→</span>
        </button>

        <button
          type="button"
          onClick={() => {
            nav('/');
            void useTutorialStore.getState().replay();
          }}
          className="flex w-full items-center justify-between rounded-2xl bg-surface-2 border border-white/8 px-4 py-3 font-semibold text-[#F6EFEA] hover:bg-white/10"
        >
          <span>Replay guided tutorial</span>
          <span className="text-[#7C6B71]">→</span>
        </button>

        <button
          type="button"
          disabled={busy}
          onClick={handleDelete}
          className="flex w-full items-center justify-between rounded-2xl bg-[#FF6B7A]/10 border border-[#FF6B7A]/25 px-4 py-3 font-semibold text-[#FF6B7A] hover:bg-[#FF6B7A]/15"
        >
          <span>{isSignedIn ? 'Delete account & all data' : 'Delete guest data'}</span>
          <span>✕</span>
        </button>

        <div className="pt-3 flex items-center justify-center gap-3 text-[11px] text-[#7C6B71]">
          <a href={TERMS_URL} target="_blank" rel="noreferrer" className="underline hover:text-[#B9A9AD]">
            Terms
          </a>
          <span>·</span>
          <a href={PRIVACY_URL} target="_blank" rel="noreferrer" className="underline hover:text-[#B9A9AD]">
            Privacy Policy
          </a>
        </div>
        {deviceId && (
          <p className="text-center font-mono text-[10px] text-[#7C6B71] truncate pt-1">
            Device: {deviceId}
          </p>
        )}
        <p className="text-center text-[11px] text-[#7C6B71] pt-1">Enjoy responsibly.</p>
      </section>
    </div>
  );
}
