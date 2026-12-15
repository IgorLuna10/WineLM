import { useEffect, useState, useCallback } from 'react';
import { getDeviceId } from '../lib/deviceId';
import { useTutorialStore } from '../store/useTutorialStore';

interface SettingsModalProps {
  isOpen: boolean;
  onClose: () => void;
  onDataDeleted?: () => void;
}

const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'https://winelm-api.onrender.com';

export default function SettingsModal({
  isOpen,
  onClose,
  onDataDeleted,
}: SettingsModalProps) {
  const [deviceId, setDeviceId] = useState<string>('');
  const [copied, setCopied] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleClose = useCallback(() => {
    setDeleted(false);
    setError(null);
    setCopied(false);
    onClose();
  }, [onClose]);

  useEffect(() => {
    let active = true;
    if (isOpen) {
      getDeviceId().then((id) => {
        if (active) setDeviceId(id);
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

  async function handleDeleteData() {
    if (
      !window.confirm(
        'Are you sure you want to permanently delete all your scan history and cellar data from the server? This action cannot be undone.'
      )
    ) {
      return;
    }

    setDeleting(true);
    setError(null);

    try {
      const res = await fetch(`${BASE_URL}/api/v1/me`, {
        method: 'DELETE',
        headers: {
          'X-Device-ID': deviceId,
        },
      });

      if (!res.ok && res.status !== 204) {
        throw new Error(`Failed with status ${res.status}`);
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
          {/* Device ID row */}
          <div className="space-y-1.5">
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
              Accounts optional. No ads. All your scans and cellar holdings are associated exclusively with this anonymous on-device identifier.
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
                  All scan history and cellar bottles associated with this device have been permanently deleted from the server.
                </p>
              </div>
            ) : (
              <div className="rounded-2xl bg-rose-950/40 border border-rose-500/25 p-4 space-y-3 text-xs text-rose-200">
                <div>
                  <p className="font-semibold text-sm text-rose-200">
                    Delete All My Scans &amp; Cellar Data
                  </p>
                  <p className="mt-1 leading-relaxed text-rose-200/80">
                    In compliance with our privacy policy, this sends an instantaneous erasure request (<code className="font-mono text-[11px] bg-rose-500/20 px-1 py-0.5 rounded text-rose-100">DELETE /api/v1/me</code>) to completely remove all records for this Device ID.
                  </p>
                </div>

                {error && (
                  <p className="font-semibold text-rose-200 bg-rose-500/20 p-2 rounded-xl" role="alert">
                    {error}
                  </p>
                )}

                <button
                  type="button"
                  disabled={deleting || !deviceId}
                  onClick={handleDeleteData}
                  className="flex min-h-11 w-full items-center justify-center rounded-xl bg-rose-600 px-4 py-2.5 text-xs font-semibold text-white shadow-xs transition-all active:scale-[0.98] hover:bg-rose-500 focus-visible:ring-2 focus-visible:ring-rose-500 focus-visible:ring-offset-2 focus-visible:ring-offset-surface disabled:opacity-50"
                >
                  {deleting ? 'Deleting data…' : 'Delete All My Scans & Cellar Data'}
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

        <div className="mt-6 pt-3 border-t border-white/10 text-center">
          <button
            type="button"
            onClick={handleClose}
            className="min-h-11 px-4 text-xs font-semibold text-zinc-400 hover:text-white focus-visible:ring-2 focus-visible:ring-wine rounded-lg"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
