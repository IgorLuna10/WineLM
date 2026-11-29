import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getCellar, deleteBottle, type CellarBottleResponse } from '../api/client';
import { friendlyError } from '../api/errors';
import ErrorBanner from '../components/ErrorBanner';
import SettingsModal from '../components/SettingsModal';
import { RefreshCwIcon, ScanIcon } from '../components/Icons';

export default function Cellar() {
  const nav = useNavigate();
  const [bottles, setBottles] = useState<CellarBottleResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [showSettings, setShowSettings] = useState(false);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const data = await getCellar();
      setBottles(data);
    } catch (e) {
      setError(friendlyError(e));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let alive = true;
    getCellar()
      .then((data) => {
        if (alive) setBottles(data);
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

  async function handleDelete(bottle: CellarBottleResponse) {
    const name = bottle.canonical_wine_name || 'this bottle';
    if (!window.confirm(`Remove ${name} from your cellar?`)) {
      return;
    }

    setDeletingId(bottle.id);
    try {
      await deleteBottle(bottle.id);
      setBottles((prev) => prev.filter((b) => b.id !== bottle.id));
    } catch (e) {
      setError(friendlyError(e));
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="space-y-4 py-4 max-w-lg mx-auto">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-serif font-semibold tracking-tight text-stone-900">My Cellar</h1>
          <p className="text-xs text-stone-500 font-medium">
            {bottles.length > 0 ? `${bottles.length} tracked bottles` : 'Inventory tracker'}
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          aria-label="Refresh cellar"
          className="flex min-h-10 items-center gap-1.5 rounded-full bg-stone-100 hover:bg-stone-200 px-3.5 py-1.5 text-xs font-semibold text-stone-700 transition-colors focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2"
        >
          <RefreshCwIcon className="h-3.5 w-3.5" />
          <span>Refresh</span>
        </button>
      </header>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {loading ? (
        <div className="flex min-h-48 flex-col items-center justify-center gap-2 rounded-3xl bg-white border border-stone-200/80 p-6 text-sm text-stone-500 shadow-xs" role="status" aria-live="polite">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-stone-300 border-t-wine" aria-hidden="true" />
          <p className="font-medium">Loading cellar…</p>
        </div>
      ) : bottles.length === 0 ? (
        <div className="flex min-h-64 flex-col items-center justify-center rounded-3xl border border-dashed border-stone-200 bg-white p-8 text-center shadow-xs">
          {/* Lightweight Vector SVG Cellar Rack Illustration (0 raster image bloat!) */}
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-rose-50 text-wine mb-2 border border-rose-100/70" aria-hidden="true">
            <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
              <path d="M3 21h18"/>
              <path d="M4 18h16"/>
              <path d="M4 14h16"/>
              <path d="M4 10h16"/>
              <circle cx="7" cy="12" r="1.5"/>
              <circle cx="12" cy="12" r="1.5"/>
              <circle cx="17" cy="12" r="1.5"/>
              <circle cx="7" cy="16" r="1.5"/>
              <circle cx="12" cy="16" r="1.5"/>
              <circle cx="17" cy="16" r="1.5"/>
            </svg>
          </div>
          <p className="mt-2 text-base font-bold text-stone-900">Your cellar is empty</p>
          <p className="mt-1 max-w-xs text-xs text-stone-500 leading-relaxed">
            Scan a wine bottle and tap "+ Add to Cellar" on the fact sheet to track it here.
          </p>
          <button
            type="button"
            onClick={() => nav('/')}
            className="mt-5 flex min-h-12 items-center gap-2 rounded-2xl bg-wine px-5 py-2.5 text-xs font-semibold text-white shadow-xs transition-transform active:scale-95 hover:bg-wine-dark focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2"
          >
            <ScanIcon className="h-4 w-4" />
            <span>Scan a bottle</span>
          </button>
        </div>
      ) : (
        <div className="space-y-2.5" role="list" aria-label="Tracked bottles">
          {bottles.map((b) => (
            <div
              key={b.id}
              role="listitem"
              className="flex min-h-18 items-center justify-between rounded-2xl border border-stone-200/80 bg-white p-4 shadow-xs"
            >
              <div className="flex items-center gap-3.5 min-w-0 flex-1 pr-3">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-rose-50 border border-rose-100 text-xs font-bold text-wine" aria-label={`${b.bottle_count ?? 1} bottles`}>
                  {b.bottle_count ?? 1}×
                </div>
                <div className="min-w-0 flex-1">
                  <p className="font-serif font-semibold tracking-tight text-stone-900 truncate">
                    {b.canonical_wine_name}
                  </p>
                  <p className="text-xs text-stone-500 truncate mt-0.5">
                    {[
                      b.vintage ? `Vintage ${b.vintage}` : null,
                      b.appellation,
                      b.storage_location ? `Loc: ${b.storage_location}` : null,
                    ]
                      .filter(Boolean)
                      .join(' • ')}
                  </p>
                  {b.drink_window && (
                    <div className="mt-1 inline-flex items-center rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-800 border border-emerald-200">
                      Peak: {b.drink_window}
                    </div>
                  )}
                </div>
              </div>

              <button
                type="button"
                onClick={() => handleDelete(b)}
                disabled={deletingId === b.id}
                aria-label={`Delete ${b.canonical_wine_name} from cellar`}
                className="flex min-h-11 min-w-11 items-center justify-center rounded-xl text-xs font-semibold text-stone-500 hover:text-red-700 hover:bg-red-50 transition-colors focus-visible:ring-2 focus-visible:ring-red-600 focus-visible:ring-offset-2 disabled:opacity-30"
              >
                {deletingId === b.id ? '…' : 'Remove'}
              </button>
            </div>
          ))}
        </div>
      )}

      <footer className="pt-6 pb-2 text-center">
        <button
          type="button"
          onClick={() => setShowSettings(true)}
          className="text-xs text-stone-500 hover:text-stone-700 underline underline-offset-2 transition-colors focus-visible:ring-2 focus-visible:ring-wine rounded-xs p-1"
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
