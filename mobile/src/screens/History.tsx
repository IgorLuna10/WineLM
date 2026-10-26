import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { getHistory, getHistoryDetail, type ScanHistoryItem } from '../api/client';
import { friendlyError } from '../api/errors';
import ErrorBanner from '../components/ErrorBanner';

export default function History() {
  const nav = useNavigate();
  const [items, setItems] = useState<ScanHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [openingId, setOpeningId] = useState<string | null>(null);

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
    setOpeningId(item.id);
    try {
      const detail = await getHistoryDetail(item.id);
      nav('/result', { state: { result: detail.response } });
    } catch (e) {
      setError(friendlyError(e));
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
    <div className="space-y-4 py-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold tracking-tight text-stone-900">Scan History</h1>
        <button
          type="button"
          onClick={load}
          aria-label="Refresh history"
          className="min-h-11 rounded-lg px-2 text-xs font-semibold text-stone-500 hover:text-stone-800"
        >
          Refresh
        </button>
      </div>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {loading ? (
        <div className="flex min-h-40 items-center justify-center text-sm text-stone-400">
          Loading history…
        </div>
      ) : items.length === 0 ? (
        <div className="flex min-h-60 flex-col items-center justify-center rounded-2xl border border-dashed border-stone-200 bg-white p-8 text-center shadow-sm">
          <span className="text-3xl text-stone-400">🕒</span>
          <p className="mt-3 font-semibold text-stone-800">No scans yet</p>
          <p className="mt-1 text-xs text-stone-500">
            Photograph your first bottle of wine to start building your scan history.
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
        <div className="space-y-2">
          {items.map((item) => (
            <button
              key={item.id}
              type="button"
              disabled={openingId === item.id}
              onClick={() => openScan(item)}
              aria-label={`Open scan for ${item.headline || 'bottle'}`}
              className="flex min-h-14 w-full items-center justify-between rounded-xl border border-stone-200 bg-white p-4 text-left shadow-sm transition-colors active:bg-stone-50 disabled:opacity-50"
            >
              <div className="pr-3">
                <p className="font-semibold text-stone-900">
                  {item.headline || 'Unknown Bottle'}
                </p>
                <div className="mt-0.5 flex gap-2 text-xs text-stone-500">
                  {item.vintage && <span>Vintage {item.vintage}</span>}
                  {item.vintage && item.created_at && <span>•</span>}
                  <span>{formatDate(item.created_at)}</span>
                </div>
              </div>
              <span className="text-xl text-stone-400" aria-hidden="true">
                {openingId === item.id ? '…' : '›'}
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
