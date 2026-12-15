import { useState } from 'react';
import { postTonight, type TonightResponse } from '../api/client';
import { ApiError, friendlyError } from '../api/errors';
import { useSession } from '../auth/useSession';
import { getWineTheme } from '../design/theme';
import { hapticPrimary, hapticTap } from '../lib/haptics';
import { trackEvent } from '../lib/analytics';
import ServeSheet from '../design/components/ServeSheet';

const DISH_OPTIONS = [
  { tag: 'red_meat', label: 'Red Meat', emoji: '🥩' },
  { tag: 'shellfish', label: 'Oysters & Shellfish', emoji: '🦪' },
  { tag: 'fish', label: 'Fish', emoji: '🐟' },
  { tag: 'poultry', label: 'Poultry', emoji: '🍗' },
  { tag: 'pasta', label: 'Pasta & Risotto', emoji: '🍝' },
  { tag: 'pizza', label: 'Pizza', emoji: '🍕' },
  { tag: 'cheese', label: 'Cheese Board', emoji: '🧀' },
  { tag: 'charcuterie', label: 'Charcuterie', emoji: '🥓' },
  { tag: 'spicy', label: 'Spicy / Curry', emoji: '🌶️' },
  { tag: 'vegetarian', label: 'Vegetables', emoji: '🍄' },
  { tag: 'salad', label: 'Salads', emoji: '🥗' },
  { tag: 'dessert', label: 'Dessert', emoji: '🍰' },
];

export default function Tonight() {
  const { requireAuth, openPaywall, openUpgradeSheet } = useSession();
  const [source, setSource] = useState<'cellar' | 'any'>('cellar');
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<TonightResponse | null>(null);
  const [serveTarget, setServeTarget] = useState<{ title: string; minC: number; maxC: number; decant: number } | null>(
    null
  );

  function toggleTag(tag: string) {
    void hapticTap();
    setSelectedTags((prev) => {
      if (prev.includes(tag)) return prev.filter((t) => t !== tag);
      if (prev.length >= 3) return [...prev.slice(1), tag];
      return [...prev, tag];
    });
  }

  async function handleMatch() {
    if (selectedTags.length === 0 || loading) return;
    void hapticPrimary();
    setLoading(true);
    setError(null);
    try {
      const res = await postTonight({ dish_tags: selectedTags, source });
      void trackEvent('tonight_query', { source, dish_count: selectedTags.length });
      setResult(res);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401 && e.code === 'auth_required') {
        const authed = await requireAuth('Sign in to match tonight’s dinner against your cellar.');
        if (authed) {
          setLoading(false);
          void handleMatch();
          return;
        }
      } else if (e instanceof ApiError && e.status === 402 && e.code === 'quota_exceeded') {
        openUpgradeSheet({
          source: 'tonight_teaser',
          title: 'Monthly Tonight limit reached',
          body: 'Upgrade to WineLM Plus for unlimited cellar matching and all top 3 picks.',
          resetsAt: (e.extras?.resets_at as string | null | undefined) ?? null,
        });
      } else {
        setError(friendlyError(e));
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-5 py-4 max-w-lg mx-auto">
      <header className="space-y-1">
        <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#F2DDAA]">
          Deterministic Pairing Matcher
        </span>
        <h1 className="text-2xl font-serif font-semibold tracking-tight text-[#F6EFEA]">
          Tonight
        </h1>
        <p className="text-xs text-[#B9A9AD]">
          Pick up to 3 dishes. We score structure, drink window, and readiness — zero guesswork.
        </p>
      </header>

      {/* Segmented source switch: From my cellar / Anything */}
      <div className="grid grid-cols-2 gap-1 rounded-full bg-surface border border-white/10 p-1 text-xs font-semibold" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={source === 'cellar'}
          onClick={() => setSource('cellar')}
          className={`rounded-full py-2 transition-colors ${
            source === 'cellar' ? 'bg-wine text-white' : 'text-[#B9A9AD]'
          }`}
        >
          From my cellar
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={source === 'any'}
          onClick={() => setSource('any')}
          className={`rounded-full py-2 transition-colors ${
            source === 'any' ? 'bg-wine text-white' : 'text-[#B9A9AD]'
          }`}
        >
          Any wine style
        </button>
      </div>

      {/* 12 Dish Chips */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2" role="group" aria-label="Choose tonight's dishes">
        {DISH_OPTIONS.map((d) => {
          const active = selectedTags.includes(d.tag);
          return (
            <button
              key={d.tag}
              type="button"
              aria-pressed={active}
              onClick={() => toggleTag(d.tag)}
              className={`flex items-center gap-2 rounded-2xl border px-3 py-2.5 text-left text-xs font-semibold transition-all ${
                active
                  ? 'bg-wine-soft border-wine text-[#F6EFEA] shadow-[0_0_16px_rgba(179,37,82,0.28)]'
                  : 'bg-surface border-white/10 text-[#B9A9AD] hover:bg-surface-2'
              }`}
            >
              <span aria-hidden="true">{d.emoji}</span>
              <span className="truncate">{d.label}</span>
            </button>
          );
        })}
      </div>

      <button
        type="button"
        disabled={selectedTags.length === 0 || loading}
        onClick={handleMatch}
        className="flex min-h-12 w-full items-center justify-center rounded-2xl bg-wine px-4 py-3 text-sm font-bold text-white shadow-[0_8px_24px_rgba(179,37,82,0.4)] hover:bg-wine-dark active:scale-[0.98] disabled:opacity-40"
      >
        {loading ? 'Finding best matches…' : 'What should I open?'}
      </button>

      {error && (
        <div role="alert" className="rounded-2xl bg-[#FF6B7A]/15 border border-[#FF6B7A]/30 p-3.5 text-xs text-[#FF6B7A]">
          {error}
        </div>
      )}

      {/* Results: Cellar Matches */}
      {result && result.mode === 'cellar' && result.bottles.length > 0 && (
        <section className="space-y-3" aria-label="Cellar recommendations">
          <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-[#7C6B71]">
            Top picks from your cellar
          </h2>
          {result.bottles.map((b) => {
            const theme = getWineTheme(b.wine_type);
            if (b.locked) {
              return (
                <button
                  key={b.bottle_id}
                  type="button"
                  onClick={() => openPaywall('tonight_teaser')}
                  className="w-full rounded-[24px] border border-[#F2DDAA]/30 bg-surface p-4 text-left space-y-1.5 hover:bg-surface-2 transition-colors"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-[#F2DDAA]">#{b.rank} Match · 🔒 Plus</span>
                    <span className="text-xs font-bold tabular-nums text-[#B9A9AD]">{Math.round(b.score * 100)}% fit</span>
                  </div>
                  <p className="font-serif font-semibold text-[#F6EFEA] blur-[3px] select-none">
                    Hidden Cellar Recommendation
                  </p>
                  <p className="text-xs text-[#F2DDAA]">Tap to unlock all top 3 picks with WineLM Plus →</p>
                </button>
              );
            }
            const isRed = (b.wine_type || '').toLowerCase() === 'red';
            return (
              <div
                key={b.bottle_id}
                className="rounded-[24px] border border-white/10 bg-surface p-4 space-y-3 shadow-lg"
                style={{ borderLeftWidth: '4px', borderLeftColor: theme.accent }}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-[11px] font-bold uppercase tracking-wider text-[#F2DDAA]">
                      #{b.rank} Pick · {Math.round(b.score * 100)}% match
                    </span>
                    <h3 className="mt-0.5 text-base font-serif font-semibold text-[#F6EFEA]">
                      {b.headline}
                    </h3>
                    <p className="text-xs text-[#B9A9AD]">
                      {[b.vintage ? `Vintage ${b.vintage}` : null, b.appellation, b.drink_window]
                        .filter(Boolean)
                        .join(' · ')}
                    </p>
                  </div>
                </div>
                <ul className="space-y-1 text-xs text-[#E4D7DC] list-disc list-inside">
                  {b.why.map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
                <button
                  type="button"
                  onClick={() =>
                    setServeTarget({
                      title: b.headline,
                      minC: isRed ? 16 : 9,
                      maxC: isRed ? 18 : 11,
                      decant: isRed ? 45 : 0,
                    })
                  }
                  className="rounded-xl bg-wine-soft border border-wine/30 px-3.5 py-2 text-xs font-semibold text-wine-light hover:bg-wine/25"
                >
                  Open this tonight · Plan serving →
                </button>
              </div>
            );
          })}
        </section>
      )}

      {/* Results: Wine Style Recommendations (F09 fallback) */}
      {result && result.mode === 'styles' && result.styles.length > 0 && (
        <section className="space-y-3" aria-label="Recommended wine styles">
          <h2 className="text-xs font-bold uppercase tracking-[0.14em] text-[#7C6B71]">
            Recommended wine styles
          </h2>
          {result.styles.map((st) => {
            const theme = getWineTheme(st.wine_type);
            return (
              <div
                key={st.label}
                className="rounded-[24px] border border-white/10 bg-surface p-4 space-y-2 shadow-lg"
                style={{ borderLeftWidth: '4px', borderLeftColor: theme.accent }}
              >
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-serif font-semibold text-[#F6EFEA]">{st.label}</h3>
                  <span className="text-xs font-bold tabular-nums text-[#F2DDAA]">{st.serve_temp_c}</span>
                </div>
                <p className="text-xs text-[#E4D7DC] leading-relaxed">{st.why}</p>
                <p className="text-[11px] text-[#B9A9AD]">
                  Look for: {st.example_appellations.join(', ')} ({st.grapes.join(', ')})
                </p>
              </div>
            );
          })}
        </section>
      )}

      <ServeSheet
        isOpen={Boolean(serveTarget)}
        onClose={() => setServeTarget(null)}
        wineTitle={serveTarget?.title ?? ''}
        targetMinC={serveTarget?.minC ?? 15}
        targetMaxC={serveTarget?.maxC ?? 17}
        decantMinutes={serveTarget?.decant ?? 0}
      />
    </div>
  );
}
