import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getCellar, deleteBottle, type CellarBottleResponse } from '../api/client';
import { friendlyError } from '../api/errors';
import ErrorBanner from '../components/ErrorBanner';

export default function Cellar() {
  const nav = useNavigate();
  const [bottles, setBottles] = useState<CellarBottleResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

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
    <div className="space-y-4 py-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold tracking-tight text-stone-900">My Cellar</h1>
        <button
          type="button"
          onClick={load}
          aria-label="Refresh cellar"
          className="min-h-11 rounded-lg px-2 text-xs font-semibold text-stone-500 hover:text-stone-800"
        >
          Refresh
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {loading ? (
        <div className="flex min-h-40 items-center justify-center text-sm text-stone-400">
          Loading cellar…
        </div>
      ) : bottles.length === 0 ? (
        <div className="flex min-h-60 flex-col items-center justify-center rounded-2xl border border-dashed border-stone-200 bg-white p-8 text-center shadow-sm">
          <span className="text-3xl text-stone-400">🍷</span>
          <p className="mt-3 font-semibold text-stone-800">Your cellar is empty</p>
          <p className="mt-1 text-xs text-stone-500">
            Scan a wine bottle and tap "+ Add to Cellar" on the fact sheet to track it here.
          </p>
          <button
            type="button"
            onClick={() => nav('/')}
            className="mt-4 min-h-11 rounded-xl bg-wine px-4 py-2 text-xs font-semibold text-white shadow-sm"
          >
            Scan a bottle
          </button>
        </div>
      ) : (
        <div className="space-y-2.5">
          {bottles.map((b) => (
            <div
              key={b.id}
              className="flex min-h-16 items-center justify-between rounded-xl border border-stone-200 bg-white p-4 shadow-sm"
            >
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-rose-50 text-xs font-bold text-wine">
                  {b.bottle_count ?? 1}×
                </div>
                <div>
                  <p className="font-semibold text-stone-900">
                    {b.canonical_wine_name}
                  </p>
                  <p className="text-xs text-stone-500">
                    {[
                      b.vintage ? `Vintage ${b.vintage}` : null,
                      b.appellation,
                      b.storage_location ? `Loc: ${b.storage_location}` : null,
                    ]
                      .filter(Boolean)
                      .join(' • ')}
                  </p>
                  {b.drink_window && (
                    <p className="mt-0.5 text-xs font-medium text-emerald-800">
                      Peak: {b.drink_window}
                    </p>
                  )}
                </div>
              </div>

              <button
                type="button"
                onClick={() => handleDelete(b)}
                disabled={deletingId === b.id}
                aria-label={`Delete ${b.canonical_wine_name} from cellar`}
                className="flex min-h-11 min-w-11 items-center justify-center text-xs font-semibold text-stone-400 hover:text-red-700 disabled:opacity-30"
              >
                {deletingId === b.id ? '…' : 'Remove'}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
