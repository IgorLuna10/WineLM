import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getHistory, getHistoryDetail, type ScanHistoryItem } from '../api/client';
import { ApiError, friendlyError } from '../api/errors';
import { useSession } from '../auth/useSession';
import ErrorBanner from '../components/ErrorBanner';
import SettingsModal from '../components/SettingsModal';
import { RefreshCwIcon, ChevronRightIcon, ScanIcon } from '../components/Icons';

export default function History() {
  const nav = useNavigate();
  const { openPaywall } = useSession();
  const [items, setItems] = useState<ScanHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [showSettings, setShowSettings] = useState(false);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const data = await getHistory();
      setItems(data);
    } catch (e) {
      setError(friendlyError(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let alive = true;
    getHistory()
      .then((data) => {
        if (alive) setItems(data);
      })
      .catch((e) => {
        if (alive) setError(friendlyError(e));
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  async function openScan(item: ScanHistoryItem) {
    if ((item as ScanHistoryItem & { locked?: boolean }).locked) {
      openPaywall('history_locked');
      return;
    }
    setOpeningId(item.id);
    try {
      const detail = await getHistoryDetail(item.id);
      nav('/result', { state: { result: detail.response } });
    } catch (e) {
      if (e instanceof ApiError && e.status === 402) {
        openPaywall('history_locked');
      } else {
        setError(friendlyError(e));
      }
    } finally {
      setOpeningId(null);
    }
  }

  const formatDate = (isoString?: string) => {
    if (!isoString) return '';
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString(undefined, {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      });
    } catch {
      return isoString;
    }
  };

  return (
    <div className="space-y-4 py-4 max-w-lg mx-auto">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-serif font-semibold tracking-tight text-white">Scan History</h1>
          <p className="text-xs text-zinc-400 font-medium">Your previously identified wines</p>
        </div>
        <button
          type="button"
          onClick={load}
          aria-label="Refresh history"
          className="flex min-h-10 items-center gap-1.5 rounded-full bg-surface border border-white/10 hover:bg-surface-2 px-3.5 py-1.5 text-xs font-semibold text-zinc-200 transition-colors focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
        >
          <RefreshCwIcon className="h-3.5 w-3.5" />
          <span>Refresh</span>
        </button>
      </header>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {loading ? (
        <div className="flex min-h-48 flex-col items-center justify-center gap-2 rounded-[28px] bg-surface border border-white/10 p-6 text-sm text-zinc-400 shadow-lg" role="status" aria-live="polite">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-white/15 border-t-wine" aria-hidden="true" />
          <p className="font-medium">Loading history…</p>
        </div>
      ) : items.length === 0 ? (
        <div className="flex min-h-64 flex-col items-center justify-center rounded-[28px] border border-dashed border-white/15 bg-surface p-8 text-center shadow-lg">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-wine-soft text-wine-light mb-2 border border-wine/25" aria-hidden="true">
            <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 8v4l3 3"/>
              <circle cx="12" cy="12" r="9"/>
              <path d="M3 12h1"/>
              <path d="M20 12h1"/>
            </svg>
          </div>
          <p className="mt-2 text-base font-bold text-white">No scans yet</p>
          <p className="mt-1 max-w-xs text-xs text-zinc-400 leading-relaxed">
            Photograph your first bottle of wine to start building your personal scan history and fact sheets.
          </p>
          <button
            type="button"
            onClick={() => nav('/')}
            className="mt-5 flex min-h-12 items-center gap-2 rounded-2xl bg-wine px-5 py-2.5 text-xs font-semibold text-white shadow-[0_8px_24px_rgba(225,29,72,0.35)] transition-transform active:scale-95 hover:bg-wine-dark focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
          >
            <ScanIcon className="h-4 w-4" />
            <span>Scan a bottle</span>
          </button>
        </div>
      ) : (
        <div className="space-y-2.5" role="list" aria-label="Scan history list">
          {items.map((item) => {
            const isLocked = Boolean((item as ScanHistoryItem & { locked?: boolean }).locked);
            return (
              <button
                key={item.id}
                type="button"
                disabled={openingId === item.id}
                onClick={() => openScan(item)}
                aria-label={isLocked ? 'Unlock older scan with WineLM Plus' : `Open scan for ${item.headline || 'bottle'}`}
                className="group flex min-h-16 w-full items-center justify-between rounded-[24px] border border-white/10 bg-surface p-4 text-left shadow-lg transition-all hover:bg-surface-2 active:scale-[0.99] focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 focus-visible:ring-offset-canvas disabled:opacity-50"
              >
                <div className="pr-3 min-w-0 flex-1">
                  <p className={`font-serif font-semibold tracking-tight text-white truncate ${isLocked ? 'blur-[4px] select-none opacity-65' : ''}`}>
                    {item.headline || 'Unknown Bottle'}
                  </p>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-zinc-400">
                    {isLocked ? (
                      <span className="rounded-full bg-amber-500/15 text-amber-200 border border-amber-400/30 px-2 py-0.5 text-[10px] font-semibold">
                        🔒 Unlock with Plus
                      </span>
                    ) : (
                      <>
                        {item.vintage && (
                          <span className="font-medium text-zinc-200 tabular-nums">Vintage {item.vintage}</span>
                        )}
                        {item.vintage && item.created_at && <span aria-hidden="true">•</span>}
                      </>
                    )}
                    <span>{formatDate(item.created_at)}</span>
                    {!isLocked && item.tier === 'identified_wine' && (
                      <span className="rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 px-2 py-0.5 text-[10px] font-semibold">
                        Exact
                      </span>
                    )}
                  </div>
                </div>
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white/8 text-zinc-400 group-hover:bg-wine-soft group-hover:text-wine-light transition-colors" aria-hidden="true">
                  {openingId === item.id ? (
                    <span className="text-xs">…</span>
                  ) : isLocked ? (
                    <span className="text-xs">🔒</span>
                  ) : (
                    <ChevronRightIcon className="h-4 w-4" />
                  )}
                </div>
              </button>
            );
          })}
        </div>
      )}

      <footer className="pt-6 pb-2 text-center">
        <button
          type="button"
          onClick={() => setShowSettings(true)}
          className="text-xs text-zinc-500 hover:text-zinc-300 underline underline-offset-2 transition-colors focus-visible:ring-2 focus-visible:ring-wine rounded-xs p-1"
        >
          Device ID &amp; Privacy Settings
        </button>
      </footer>

      <SettingsModal
        isOpen={showSettings}
        onClose={() => setShowSettings(false)}
        onDataDeleted={load}
      />
    </div>
  );
}
