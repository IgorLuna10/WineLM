import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  getCellar,
  deleteBottle,
  updateCellarBottle,
  consumeCellarBottle,
  type CellarBottleResponse,
  type DrinkStatus,
} from '../api/client';
import { friendlyError } from '../api/errors';
import ErrorBanner from '../components/ErrorBanner';
import SettingsModal from '../components/SettingsModal';
import { RefreshCwIcon, ScanIcon } from '../components/Icons';
import { getWineTheme } from '../design/theme';
import { useEntitlements } from '../billing/useEntitlements';

type FilterKey = 'in_cellar' | 'ready' | 'young' | 'past' | 'consumed';
type SortKey = 'recent' | 'drink_soonest' | 'vintage' | 'name';

const FILTER_TABS: { key: FilterKey; label: string }[] = [
  { key: 'in_cellar', label: 'All' },
  { key: 'ready', label: 'Ready / Peak' },
  { key: 'young', label: 'Young' },
  { key: 'past', label: 'Past peak' },
  { key: 'consumed', label: 'Opened' },
];

function drinkStatusBadge(status?: DrinkStatus) {
  switch (status) {
    case 'peak':
      return { label: 'At Peak', cls: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30' };
    case 'ready':
      return { label: 'Ready', cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/25' };
    case 'young':
      return { label: 'Young', cls: 'bg-sky-500/15 text-sky-300 border-sky-500/25' };
    case 'past':
      return { label: 'Past Peak', cls: 'bg-amber-500/15 text-amber-300 border-amber-500/25' };
    default:
      return null;
  }
}

export default function Cellar() {
  const nav = useNavigate();
  const { plan, isPlus, openPaywall } = useEntitlements();
  const [bottles, setBottles] = useState<CellarBottleResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [filter, setFilter] = useState<FilterKey>('in_cellar');
  const [sortBy, setSortBy] = useState<SortKey>('recent');
  const [search, setSearch] = useState('');
  const [showSettings, setShowSettings] = useState(false);

  // Edit sheet state
  const [editingBottle, setEditingBottle] = useState<CellarBottleResponse | null>(null);
  const [editLocation, setEditLocation] = useState('');
  const [editNotes, setEditNotes] = useState('');
  const [editTags, setEditTags] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);

  // "Mark as Opened" sheet state
  const [openingBottle, setOpeningBottle] = useState<CellarBottleResponse | null>(null);
  const [openOccasion, setOpenOccasion] = useState('');
  const [openNote, setOpenNote] = useState('');
  const [openRating, setOpenRating] = useState<number | null>(null);
  const [savingOpen, setSavingOpen] = useState(false);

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

  const totalInCellar = useMemo(
    () =>
      bottles
        .filter((b) => (b.status ?? 'in_cellar') === 'in_cellar')
        .reduce((acc, b) => acc + (b.bottle_count ?? 1), 0),
    [bottles]
  );

  const readyCount = useMemo(
    () =>
      bottles
        .filter(
          (b) =>
            (b.status ?? 'in_cellar') === 'in_cellar' &&
            (b.drink_status === 'ready' || b.drink_status === 'peak')
        )
        .reduce((acc, b) => acc + (b.bottle_count ?? 1), 0),
    [bottles]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = bottles.filter((b) => {
      const st = b.status ?? 'in_cellar';
      if (filter === 'consumed') {
        if (st !== 'consumed') return false;
      } else {
        if (st !== 'in_cellar') return false;
        if (filter === 'ready' && b.drink_status !== 'ready' && b.drink_status !== 'peak') return false;
        if (filter === 'young' && b.drink_status !== 'young') return false;
        if (filter === 'past' && b.drink_status !== 'past') return false;
      }
      if (!q) return true;
      const haystack = [
        b.canonical_producer,
        b.canonical_wine_name,
        b.appellation,
        b.storage_location,
        ...(b.tags ?? []),
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return haystack.includes(q);
    });

    const sorted = [...list];
    if (sortBy === 'drink_soonest') {
      sorted.sort((a, b) => (a.drink_to_year ?? 9999) - (b.drink_to_year ?? 9999));
    } else if (sortBy === 'vintage') {
      sorted.sort((a, b) => (a.vintage ?? 9999) - (b.vintage ?? 9999));
    } else if (sortBy === 'name') {
      sorted.sort((a, b) => (a.canonical_wine_name || '').localeCompare(b.canonical_wine_name || ''));
    }
    return sorted;
  }, [bottles, filter, search, sortBy]);

  async function handleStepQty(bottle: CellarBottleResponse, delta: number) {
    const nextQty = Math.max(0, (bottle.bottle_count ?? 1) + delta);
    if (nextQty === 0) {
      openConsumeSheet(bottle);
      return;
    }
    setBusyId(bottle.id);
    try {
      const updated = await updateCellarBottle(bottle.id, {
        bottle_count: nextQty,
        status: 'in_cellar',
      });
      setBottles((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
    } catch (e) {
      setError(friendlyError(e));
    } finally {
      setBusyId(null);
    }
  }

  function openEditSheet(bottle: CellarBottleResponse) {
    setEditingBottle(bottle);
    setEditLocation(bottle.storage_location ?? '');
    setEditNotes(bottle.user_notes ?? '');
    setEditTags((bottle.tags ?? []).join(', '));
  }

  async function handleSaveEdit() {
    if (!editingBottle) return;
    setSavingEdit(true);
    try {
      const tags = editTags
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      const updated = await updateCellarBottle(editingBottle.id, {
        storage_location: editLocation.trim() || null,
        user_notes: editNotes.trim() || null,
        tags,
      });
      setBottles((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
      setEditingBottle(null);
    } catch (e) {
      setError(friendlyError(e));
    } finally {
      setSavingEdit(false);
    }
  }

  function openConsumeSheet(bottle: CellarBottleResponse) {
    setOpeningBottle(bottle);
    setOpenOccasion('');
    setOpenNote('');
    setOpenRating(null);
  }

  async function handleConfirmConsume() {
    if (!openingBottle) return;
    setSavingOpen(true);
    try {
      const res = await consumeCellarBottle(openingBottle.id, {
        quantity: 1,
        occasion: openOccasion.trim() || null,
        note: openNote.trim() || null,
        rating_private: openRating,
      });
      setBottles((prev) => prev.map((b) => (b.id === res.bottle.id ? res.bottle : b)));
      setOpeningBottle(null);
    } catch (e) {
      setError(friendlyError(e));
    } finally {
      setSavingOpen(false);
    }
  }

  async function handleDelete(bottle: CellarBottleResponse) {
    const name = bottle.canonical_wine_name || 'this bottle';
    if (!window.confirm(`Remove ${name} from your cellar?`)) {
      return;
    }

    setBusyId(bottle.id);
    try {
      await deleteBottle(bottle.id);
      setBottles((prev) => prev.filter((b) => b.id !== bottle.id));
    } catch (e) {
      setError(friendlyError(e));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4 py-4 max-w-lg mx-auto">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-serif font-semibold tracking-tight text-white">My Cellar</h1>
          <p className="text-xs text-zinc-400 font-medium">
            {totalInCellar > 0
              ? `${totalInCellar} bottle${totalInCellar === 1 ? '' : 's'} in cellar${readyCount > 0 ? ` · ${readyCount} ready` : ''}`
              : 'Inventory tracker'}
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          aria-label="Refresh cellar"
          className="flex min-h-10 items-center gap-1.5 rounded-full bg-surface border border-white/10 hover:bg-surface-2 px-3.5 py-1.5 text-xs font-semibold text-zinc-200 transition-colors focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
        >
          <RefreshCwIcon className="h-3.5 w-3.5" />
          <span>Refresh</span>
        </button>
      </header>

      {error && <ErrorBanner message={error} onRetry={load} />}

      {/* Glanceable Cellar KPI Tiles */}
      {!loading && bottles.length > 0 && (
        <div className="grid grid-cols-2 gap-3">
          <div className="rounded-[24px] border border-white/10 bg-surface p-4 shadow-lg">
            <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-zinc-500">
              In Cellar
            </span>
            <p className="mt-1.5 text-3xl font-bold tabular-nums tracking-tight text-white leading-none">
              {totalInCellar}
            </p>
            <p className="mt-1 text-xs text-zinc-400">
              {totalInCellar === 1 ? 'bottle tracked' : 'bottles tracked'}
            </p>
          </div>
          <div className="rounded-[24px] border border-emerald-500/20 bg-surface p-4 shadow-lg">
            <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-emerald-400/80">
              Ready / Peak
            </span>
            <p className="mt-1.5 text-3xl font-bold tabular-nums tracking-tight text-emerald-300 leading-none">
              {readyCount}
            </p>
            <p className="mt-1 text-xs text-zinc-400">in drink window</p>
          </div>
        </div>
      )}

      {/* Free-tier 25-bottle limit banner (§8.5) */}
      {!loading && !isPlus && plan === 'free' && bottles.length >= 20 && (
        <div className="flex items-center justify-between gap-3 rounded-2xl bg-[#F2DDAA]/12 border border-[#F2DDAA]/30 px-4 py-3 text-xs">
          <span className="text-[#F2DDAA] font-medium tabular-nums">
            {bottles.length} of 25 free cellar slots used
          </span>
          <button
            type="button"
            onClick={() => openPaywall('cellar_limit')}
            className="shrink-0 rounded-full bg-[#F2DDAA] px-3 py-1 text-[11px] font-bold text-[#0D090C]"
          >
            Go Unlimited
          </button>
        </div>
      )}

      {/* Search, Sort & Drink-Window Filter Bar */}
      {!loading && bottles.length > 0 && (
        <div className="space-y-2.5">
          <div className="flex gap-2">
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search producer, appellation, rack, or tag…"
              aria-label="Search cellar bottles"
              className="flex-1 min-w-0 rounded-2xl border border-white/10 bg-surface px-4 py-2.5 text-sm text-white placeholder:text-zinc-500 focus:border-wine focus:outline-none focus:ring-2 focus:ring-wine/30"
            />
            <select
              aria-label="Sort cellar bottles"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as SortKey)}
              className="shrink-0 rounded-2xl border border-white/10 bg-surface px-3 py-2.5 text-xs font-semibold text-zinc-200 focus:border-wine focus:outline-none"
            >
              <option value="recent">Recent</option>
              <option value="drink_soonest">Drink soonest</option>
              <option value="vintage">Vintage</option>
              <option value="name">Name</option>
            </select>
          </div>
          <div className="flex gap-1.5 overflow-x-auto pb-0.5" role="tablist" aria-label="Filter cellar bottles">
            {FILTER_TABS.map((t) => (
              <button
                key={t.key}
                type="button"
                role="tab"
                aria-selected={filter === t.key}
                onClick={() => setFilter(t.key)}
                className={`shrink-0 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all ${
                  filter === t.key
                    ? 'bg-wine text-white shadow-[0_4px_14px_rgba(225,29,72,0.35)]'
                    : 'bg-surface border border-white/10 text-zinc-300 hover:bg-surface-2'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {loading ? (
        <div className="flex min-h-48 flex-col items-center justify-center gap-2 rounded-[28px] bg-surface border border-white/10 p-6 text-sm text-zinc-400 shadow-lg" role="status" aria-live="polite">
          <div className="h-6 w-6 animate-spin rounded-full border-2 border-white/15 border-t-wine" aria-hidden="true" />
          <p className="font-medium">Loading cellar…</p>
        </div>
      ) : bottles.length === 0 ? (
        <div className="flex min-h-64 flex-col items-center justify-center rounded-[28px] border border-dashed border-white/15 bg-surface p-8 text-center shadow-lg">
          <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-wine-soft text-wine-light mb-2 border border-wine/25" aria-hidden="true">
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
          <p className="mt-2 text-base font-bold text-white">Your cellar is empty</p>
          <p className="mt-1 max-w-xs text-xs text-zinc-400 leading-relaxed">
            Scan a wine bottle and tap "+ Add to Cellar" on the fact sheet to track it here.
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
      ) : filtered.length === 0 ? (
        <div className="rounded-[28px] border border-dashed border-white/15 bg-surface p-8 text-center text-xs text-zinc-400">
          No bottles match this filter.
        </div>
      ) : (
        <div className="space-y-3" role="list" aria-label="Tracked bottles">
          {filtered.map((b) => {
            const badge = drinkStatusBadge(b.drink_status);
            const isConsumed = (b.status ?? 'in_cellar') === 'consumed';
            const wineTheme = getWineTheme(b.wine_type);
            return (
              <div
                key={b.id}
                role="listitem"
                className="rounded-[24px] border border-white/10 bg-surface p-4 shadow-lg space-y-3 overflow-hidden"
                style={{ borderLeftWidth: '4px', borderLeftColor: wineTheme.accent }}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <p className="font-serif font-semibold tracking-tight text-white truncate">
                      {b.canonical_producer && b.canonical_producer !== b.canonical_wine_name
                        ? `${b.canonical_producer} ${b.canonical_wine_name}`
                        : b.canonical_wine_name}
                    </p>
                    <p className="text-xs text-zinc-400 truncate mt-0.5">
                      {[
                        b.vintage ? `Vintage ${b.vintage}` : null,
                        b.appellation,
                        b.storage_location ? `Rack: ${b.storage_location}` : null,
                      ]
                        .filter(Boolean)
                        .join(' • ')}
                    </p>
                    <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                      {badge && !isConsumed && (
                        <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${badge.cls}`}>
                          {badge.label}
                        </span>
                      )}
                      {b.drink_window && (
                        <span className="inline-flex items-center rounded-full bg-surface-2 px-2.5 py-0.5 text-[11px] font-medium tabular-nums text-zinc-300 border border-white/10">
                          {b.drink_window}
                        </span>
                      )}
                      {(b.tags ?? []).map((tag, idx) => (
                        <span
                          key={idx}
                          className="inline-flex items-center rounded-full bg-wine-soft px-2.5 py-0.5 text-[11px] font-medium text-wine-light border border-wine/25"
                        >
                          #{tag}
                        </span>
                      ))}
                    </div>
                    {b.user_notes && b.user_notes !== 'Scanned with WineLM' && (
                      <p className="mt-2 text-xs text-zinc-400 italic line-clamp-2">"{b.user_notes}"</p>
                    )}
                  </div>

                  {/* Quantity Stepper */}
                  {!isConsumed && (
                    <div className="flex items-center gap-1 rounded-xl border border-white/10 bg-surface-2 p-1 shrink-0">
                      <button
                        type="button"
                        disabled={busyId === b.id}
                        onClick={() => handleStepQty(b, -1)}
                        aria-label={`Decrease quantity for ${b.canonical_wine_name}`}
                        className="flex h-7 w-7 items-center justify-center rounded-lg bg-white/8 text-sm font-bold text-zinc-200 hover:bg-white/15 disabled:opacity-40"
                      >
                        −
                      </button>
                      <span className="min-w-7 text-center text-xs font-bold tabular-nums text-wine-light">
                        {b.bottle_count ?? 1}×
                      </span>
                      <button
                        type="button"
                        disabled={busyId === b.id}
                        onClick={() => handleStepQty(b, 1)}
                        aria-label={`Increase quantity for ${b.canonical_wine_name}`}
                        className="flex h-7 w-7 items-center justify-center rounded-lg bg-white/8 text-sm font-bold text-zinc-200 hover:bg-white/15 disabled:opacity-40"
                      >
                        +
                      </button>
                    </div>
                  )}
                </div>

                {/* Bottle action row */}
                <div className="flex items-center justify-between border-t border-white/8 pt-2.5 text-xs">
                  <div className="flex items-center gap-2">
                    {!isConsumed && (
                      <button
                        type="button"
                        disabled={busyId === b.id}
                        onClick={() => openConsumeSheet(b)}
                        className="rounded-xl bg-wine-soft border border-wine/25 px-3 py-1.5 font-semibold text-wine-light hover:bg-wine/25 transition-colors"
                      >
                        Opened
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={busyId === b.id}
                      onClick={() => openEditSheet(b)}
                      className="rounded-xl bg-white/8 border border-white/10 px-3 py-1.5 font-semibold text-zinc-200 hover:bg-white/15 transition-colors"
                    >
                      Edit
                    </button>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDelete(b)}
                    disabled={busyId === b.id}
                    aria-label={`Delete ${b.canonical_wine_name} from cellar`}
                    className="rounded-xl px-2.5 py-1.5 font-semibold text-zinc-500 hover:text-rose-400 hover:bg-rose-500/10 transition-colors disabled:opacity-30"
                  >
                    {busyId === b.id ? '…' : 'Remove'}
                  </button>
                </div>
              </div>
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

      {/* Edit Bottle Modal */}
      {editingBottle && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Edit cellar bottle"
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/75 backdrop-blur-md p-4"
        >
          <div className="w-full max-w-md rounded-[28px] bg-surface border border-white/12 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-serif font-semibold text-white">Edit Bottle</h2>
              <button
                type="button"
                onClick={() => setEditingBottle(null)}
                className="h-8 w-8 rounded-full bg-white/10 text-zinc-300 hover:bg-white/15"
                aria-label="Close edit dialog"
              >
                ✕
              </button>
            </div>
            <div className="space-y-3 text-sm">
              <label className="block">
                <span className="text-xs font-semibold text-zinc-400">Storage location / Rack</span>
                <input
                  type="text"
                  maxLength={200}
                  value={editLocation}
                  onChange={(e) => setEditLocation(e.target.value)}
                  placeholder="e.g. Fridge Shelf 2, Rack B"
                  className="mt-1 w-full rounded-xl border border-white/10 bg-surface-2 px-3 py-2.5 text-sm text-white placeholder:text-zinc-500 focus:border-wine focus:outline-none"
                />
              </label>
              <label className="block">
                <span className="text-xs font-semibold text-zinc-400">Tags (comma separated)</span>
                <input
                  type="text"
                  maxLength={200}
                  value={editTags}
                  onChange={(e) => setEditTags(e.target.value)}
                  placeholder="e.g. summer, seafood, gift"
                  className="mt-1 w-full rounded-xl border border-white/10 bg-surface-2 px-3 py-2.5 text-sm text-white placeholder:text-zinc-500 focus:border-wine focus:outline-none"
                />
              </label>
              <label className="block">
                <span className="text-xs font-semibold text-zinc-400">Personal notes</span>
                <textarea
                  rows={3}
                  maxLength={1000}
                  value={editNotes}
                  onChange={(e) => setEditNotes(e.target.value)}
                  placeholder="Where you bought it, pairing ideas…"
                  className="mt-1 w-full rounded-xl border border-white/10 bg-surface-2 px-3 py-2.5 text-sm text-white placeholder:text-zinc-500 focus:border-wine focus:outline-none"
                />
              </label>
            </div>
            <div className="flex gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditingBottle(null)}
                className="flex-1 rounded-xl border border-white/12 bg-surface-2 py-2.5 text-xs font-semibold text-zinc-300"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={savingEdit}
                onClick={handleSaveEdit}
                className="flex-1 rounded-xl bg-wine py-2.5 text-xs font-semibold text-white shadow-[0_6px_18px_rgba(225,29,72,0.35)] disabled:opacity-50"
              >
                {savingEdit ? 'Saving…' : 'Save changes'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* "Mark as Opened" Private Tasting Sheet */}
      {openingBottle && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Mark bottle as opened"
          className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/75 backdrop-blur-md p-4"
        >
          <div className="w-full max-w-md rounded-[28px] bg-surface border border-white/12 p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-lg font-serif font-semibold text-white">Opened a bottle</h2>
                <p className="text-xs text-zinc-400">{openingBottle.canonical_wine_name}</p>
              </div>
              <button
                type="button"
                onClick={() => setOpeningBottle(null)}
                className="h-8 w-8 rounded-full bg-white/10 text-zinc-300 hover:bg-white/15"
                aria-label="Close opened dialog"
              >
                ✕
              </button>
            </div>
            <div className="space-y-3 text-sm">
              <label className="block">
                <span className="text-xs font-semibold text-zinc-400">Occasion (optional)</span>
                <input
                  type="text"
                  maxLength={120}
                  value={openOccasion}
                  onChange={(e) => setOpenOccasion(e.target.value)}
                  placeholder="e.g. Friday dinner, oysters with friends"
                  className="mt-1 w-full rounded-xl border border-white/10 bg-surface-2 px-3 py-2.5 text-sm text-white placeholder:text-zinc-500 focus:border-wine focus:outline-none"
                />
              </label>
              <div>
                <span className="text-xs font-semibold text-zinc-400 block">
                  Private personal score (optional, never shared)
                </span>
                <div className="mt-1.5 flex gap-2">
                  {[1, 2, 3, 4, 5].map((n) => (
                    <button
                      key={n}
                      type="button"
                      onClick={() => setOpenRating(openRating === n ? null : n)}
                      className={`h-9 w-9 rounded-xl text-xs font-bold tabular-nums border transition-colors ${
                        openRating === n
                          ? 'bg-wine text-white border-wine shadow-[0_4px_12px_rgba(225,29,72,0.4)]'
                          : 'bg-surface-2 text-zinc-300 border-white/10 hover:bg-white/10'
                      }`}
                    >
                      {n}
                    </button>
                  ))}
                </div>
              </div>
              <label className="block">
                <span className="text-xs font-semibold text-zinc-400">Tasting note (optional)</span>
                <textarea
                  rows={3}
                  maxLength={1000}
                  value={openNote}
                  onChange={(e) => setOpenNote(e.target.value)}
                  placeholder="How did it drink?"
                  className="mt-1 w-full rounded-xl border border-white/10 bg-surface-2 px-3 py-2.5 text-sm text-white placeholder:text-zinc-500 focus:border-wine focus:outline-none"
                />
              </label>
            </div>
            <div className="flex gap-2 pt-2">
              <button
                type="button"
                onClick={() => setOpeningBottle(null)}
                className="flex-1 rounded-xl border border-white/12 bg-surface-2 py-2.5 text-xs font-semibold text-zinc-300"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={savingOpen}
                onClick={handleConfirmConsume}
                className="flex-1 rounded-xl bg-wine py-2.5 text-xs font-semibold text-white shadow-[0_6px_18px_rgba(225,29,72,0.35)] disabled:opacity-50"
              >
                {savingOpen ? 'Updating…' : 'Mark as opened'}
              </button>
            </div>
          </div>
        </div>
      )}

      <SettingsModal
        isOpen={showSettings}
        onClose={() => setShowSettings(false)}
        onDataDeleted={load}
      />
    </div>
  );
}
