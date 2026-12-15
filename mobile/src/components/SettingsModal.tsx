import { useEffect, useState, useCallback } from 'react';
import { getDeviceId } from '../lib/deviceId';
import { hasAiConsent, setAiConsent } from '../lib/consent';
import { restoreStorePurchases } from '../billing/purchases';
import { useSession } from '../auth/useSession';
import { useTutorialStore } from '../store/useTutorialStore';

interface SettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  onDataDeleted?: () => void;
  onAiConsentChanged?: (enabled: boolean) => void;
}

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'https://winelm-api.onrender.com';

export default function SettingsModal({
  isOpen,
  onClose,
  onDataDeleted,
  onAiConsentChanged,
}: SettingsModalProps) {
  const {
    isConfigured,
    isSignedIn,
    isPlus,
    me,
    openAuthSheet,
    openPaywall,
    syncBillingNow,
    signOut,
    deleteAccount,
    downloadExport,
  } = useSession();

  const [deviceId, setDeviceId] = useState<string>('');
  const [aiEnabled, setAiEnabled] = useState<boolean>(true);
  const [copied, setCopied] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportMessage, setExportMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleClose = useCallback(() => {
    setDeleted(false);
    setError(null);
    setCopied(false);
    setExportMessage(null);
    onClose();
  }, [onClose]);

  useEffect(() => {
    let active = true;
    if (isOpen) {
      getDeviceId().then((id) => {
        if (active) setDeviceId(id);
      });
      hasAiConsent().then((val) => {
        if (active) setAiEnabled(val);
      });

      const handleKeyDown = (e: KeyboardEvent) => {
        if (e.key === 'Escape') {
          handleClose();
        }
      };
      window.addEventListener('keydown', handleKeyDown);
      return () => {
        active = false;
        window.removeEventListener('keydown', handleKeyDown);
      };
    }
    return () => {
      active = false;
    };
  }, [isOpen, handleClose]);

  if (!isOpen) return null;

  async function handleCopy() {
    if (!deviceId) return;
    try {
      await navigator.clipboard.writeText(deviceId);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard API might be restricted in some webviews
    }
  }

  async function handleToggleAiConsent() {
    const next = !aiEnabled;
    setAiEnabled(next);
    await setAiConsent(next);
    onAiConsentChanged?.(next);
  }

  async function handleExport() {
    setExporting(true);
    setError(null);
    setExportMessage(null);
    try {
      const bundle = await downloadExport();
      const jsonText = JSON.stringify(bundle, null, 2);
      const blob = new Blob([jsonText], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `winelm-export-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      setExportMessage('Export ready (JSON downloaded).');
    } catch {
      setError('Could not export your data. Check your connection and try again.');
    } finally {
      setExporting(false);
    }
  }

  async function handleDeleteData() {
    const promptMsg = isSignedIn
      ? 'This deletes your account and all scans, cellar bottles, and tasting notes permanently. It does not cancel your Apple subscription — cancel it in iOS Settings -> Subscriptions. Continue?'
      : 'Are you sure you want to permanently delete all your scan history and cellar data from the server? This action cannot be undone.';

    if (!window.confirm(promptMsg)) {
      return;
    }

    setDeleting(true);
    setError(null);

    try {
      if (isSignedIn) {
        await deleteAccount();
      } else {
        const res = await fetch(`${BASE_URL}/api/v1/me`, {
          method: 'DELETE',
          headers: {
            'X-Device-ID': deviceId,
          },
        });
        if (!res.ok && res.status !== 204) {
          throw new Error(`Failed with status ${res.status}`);
        }
      }

      setDeleted(true);
      onDataDeleted?.();
    } catch {
      setError('Could not delete data. Please check your network connection and try again.');
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="settings-modal-title"
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/75 backdrop-blur-md p-4 animate-in fade-in duration-150"
    >
      <div className="relative w-full max-w-md rounded-[28px] bg-surface p-6 shadow-2xl border border-white/12 max-h-[90dvh] overflow-y-auto">
        <div className="flex items-center justify-between pb-4 border-b border-white/10">
          <h2
            id="settings-modal-title"
            className="text-lg font-serif font-semibold tracking-tight text-white"
          >
            Privacy &amp; Device Settings
          </h2>
          <button
            type="button"
            onClick={handleClose}
            aria-label="Close settings"
            className="flex h-9 w-9 items-center justify-center rounded-full bg-white/10 text-zinc-300 hover:bg-white/15 transition-colors focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
          >
            <span aria-hidden="true">✕</span>
          </button>
        </div>

        <div className="mt-4 space-y-5 text-sm">
          {/* Account Section (Phase 1) */}
          <div className="space-y-2.5">
            <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-zinc-500 block">
              Account
            </span>
            {isSignedIn ? (
              <div className="rounded-2xl bg-surface-2 border border-white/10 p-4 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-semibold text-white truncate">
                      {me?.user?.display_name || 'WineLM Account'}
                    </p>
                    <p className="text-xs text-zinc-400 truncate">
                      {me?.user?.email_masked || 'Signed in'}
                    </p>
                  </div>
                  <span className="rounded-full bg-wine-soft border border-wine/30 px-2.5 py-0.5 text-[11px] font-semibold uppercase text-wine-light">
                    {me?.plan || 'free'}
                  </span>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={exporting}
                    onClick={handleExport}
                    className="flex-1 rounded-xl border border-white/12 bg-white/6 py-2 text-xs font-semibold text-zinc-200 hover:bg-white/10 disabled:opacity-50"
                  >
                    {exporting ? 'Exporting…' : 'Export JSON'}
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await signOut();
                      onDataDeleted?.();
                    }}
                    className="flex-1 rounded-xl border border-white/12 bg-white/6 py-2 text-xs font-semibold text-zinc-200 hover:bg-white/10"
                  >
                    Sign out
                  </button>
                </div>
                {exportMessage && (
                  <p className="text-xs text-emerald-300 font-medium">{exportMessage}</p>
                )}
                {!isPlus && (
                  <button
                    type="button"
                    onClick={() => {
                      handleClose();
                      openPaywall('settings');
                    }}
                    className="flex min-h-10 w-full items-center justify-center rounded-xl bg-wine px-4 py-2 text-xs font-semibold text-white shadow-[0_6px_18px_rgba(225,29,72,0.35)] hover:bg-wine-dark transition-colors"
                  >
                    Upgrade to WineLM Plus
                  </button>
                )}
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await restoreStorePurchases();
                      await syncBillingNow();
                      setExportMessage('Purchases restored.');
                    } catch (e) {
                      setError(e instanceof Error ? e.message : 'Could not restore purchases.');
                    }
                  }}
                  className="w-full text-center text-[11px] font-semibold text-zinc-400 hover:text-white underline underline-offset-2 pt-0.5"
                >
                  Restore purchases
                </button>
              </div>
            ) : (
              <div className="rounded-2xl bg-surface-2 border border-white/10 p-4 space-y-2.5">
                <p className="text-xs text-zinc-300 leading-relaxed">
                  Optional account. Sign in with Apple or email code to keep your cellar backed up and synced across devices.
                </p>
                <button
                  type="button"
                  onClick={() => {
                    handleClose();
                    openAuthSheet('Keep your cellar safe and in sync across devices.');
                  }}
                  className="flex min-h-10 w-full items-center justify-center rounded-xl bg-wine px-4 py-2 text-xs font-semibold text-white shadow-[0_6px_18px_rgba(225,29,72,0.35)] hover:bg-wine-dark transition-colors"
                >
                  {isConfigured ? 'Sign in or create free account' : 'Sign in (configure Supabase env)'}
                </button>
              </div>
            )}
          </div>

          {/* Revocable AI Processing Consent (Apple 5.1.2(i)) */}
          <div className="border-t border-white/10 pt-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-zinc-500">
                  AI Label Processing (Google Gemini)
                </p>
                <p className="text-xs text-zinc-400 mt-1 leading-relaxed">
                  Allows sending bottle photos to Google Gemini to read printed labels. Turning this off disables scanning.
                </p>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={aiEnabled}
                aria-label="Allow AI label processing with Google Gemini"
                onClick={handleToggleAiConsent}
                className={`relative inline-flex h-7 w-12 shrink-0 items-center rounded-full border transition-colors ${
                  aiEnabled
                    ? 'bg-wine border-wine'
                    : 'bg-surface-2 border-white/15'
                }`}
              >
                <span
                  className={`inline-block h-5 w-5 transform rounded-full bg-white transition-transform ${
                    aiEnabled ? 'translate-x-6' : 'translate-x-1'
                  }`}
                />
              </button>
            </div>
          </div>

          {/* Device ID row */}
          <div className="border-t border-white/10 pt-4 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-zinc-500">
                Device ID
              </span>
              <button
                type="button"
                onClick={handleCopy}
                disabled={!deviceId}
                aria-label={copied ? 'Device ID copied' : 'Copy Device ID'}
                className="text-xs font-semibold text-wine-light hover:underline focus-visible:ring-2 focus-visible:ring-wine rounded-xs p-1"
              >
                {copied ? '✓ Copied' : 'Copy'}
              </button>
            </div>
            <div className="rounded-2xl bg-surface-2 p-3 border border-white/10">
              <code className="text-xs font-mono text-zinc-200 break-all select-all">
                {deviceId || 'Loading…'}
              </code>
            </div>
            <div className="sr-only" role="status" aria-live="polite">
              {copied ? 'Device ID copied to clipboard' : ''}
            </div>
            <p className="text-xs text-zinc-400 leading-relaxed">
              Accounts optional. No ads. Guest scans are associated exclusively with this anonymous on-device identifier.
            </p>
          </div>

          <div className="border-t border-white/10 pt-4 space-y-3">
            <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-zinc-500 block">
              Data Management
            </span>

            {deleted ? (
              <div
                role="status"
                className="rounded-2xl bg-emerald-500/15 border border-emerald-500/30 p-4 text-xs text-emerald-200"
              >
                <p className="font-semibold text-sm text-emerald-300">✓ Data deleted</p>
                <p className="mt-1 leading-relaxed">
                  All scan history and cellar bottles have been permanently deleted from the server.
                </p>
              </div>
            ) : (
              <div className="rounded-2xl bg-rose-950/40 border border-rose-500/25 p-4 space-y-3 text-xs text-rose-200">
                <div>
                  <p className="font-semibold text-sm text-rose-200">
                    {isSignedIn ? 'Delete My Account & All Data' : 'Delete All My Scans & Cellar Data'}
                  </p>
                  <p className="mt-1 leading-relaxed text-rose-200/80">
                    {isSignedIn
                      ? 'This deletes your account and all data permanently. It does not cancel an active subscription — manage or cancel subscriptions in iOS Settings.'
                      : 'Sends an instantaneous erasure request (DELETE /api/v1/me) to permanently remove all guest records for this Device ID.'}
                  </p>
                </div>

                {error && (
                  <p className="font-semibold text-rose-200 bg-rose-500/20 p-2 rounded-xl" role="alert">
                    {error}
                  </p>
                )}

                <button
                  type="button"
                  disabled={deleting || (!isSignedIn && !deviceId)}
                  onClick={handleDeleteData}
                  className="flex min-h-11 w-full items-center justify-center rounded-xl bg-rose-600 px-4 py-2.5 text-xs font-semibold text-white shadow-xs transition-all active:scale-[0.98] hover:bg-rose-500 focus-visible:ring-2 focus-visible:ring-rose-500 focus-visible:ring-offset-2 focus-visible:ring-offset-surface disabled:opacity-50"
                >
                  {deleting
                    ? 'Deleting…'
                    : isSignedIn
                      ? 'Delete Account & All Data'
                      : 'Delete All My Scans & Cellar Data'}
                </button>
              </div>
            )}
          </div>

          <div className="border-t border-white/10 pt-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-zinc-500">
                  Tutorial
                </p>
                <p className="text-xs text-zinc-400 mt-0.5">
                  Show all guided tips again from the home screen.
                </p>
              </div>
              <button
                type="button"
                data-testid="replay-tutorial"
                onClick={() => {
                  handleClose();
                  void useTutorialStore.getState().replay();
                }}
                className="min-h-10 shrink-0 rounded-xl border border-white/12 bg-surface-2 px-3.5 py-2 text-xs font-semibold text-zinc-200 hover:bg-white/10 focus-visible:ring-2 focus-visible:ring-wine"
              >
                Replay tutorial
              </button>
            </div>
          </div>
        </div>

        <div className="mt-6 pt-3 border-t border-white/10 flex flex-col items-center gap-1">
          <button
            type="button"
            onClick={handleClose}
            className="min-h-11 px-4 text-xs font-semibold text-zinc-400 hover:text-white focus-visible:ring-2 focus-visible:ring-wine rounded-lg"
          >
            Close
          </button>
          <p className="text-[11px] text-zinc-600">Enjoy responsibly.</p>
        </div>
      </div>
    </div>
  );
}
