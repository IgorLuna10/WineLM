import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  getCellar,
  getHistory,
  getHistoryDetail,
  type CellarBottleResponse,
  type ScanHistoryItem,
} from '../api/client';
import { useSession } from '../auth/useSession';
import { useEntitlements } from '../billing/useEntitlements';
import QuotaPill from '../billing/QuotaPill';
import { getWineTheme } from '../design/theme';
import { hapticTap } from '../lib/haptics';
import { ChevronRightIcon, ScanIcon } from '../components/Icons';

const SOMMELIER_TIPS = [
  'Light-bodied reds like Pinot Noir and Gamay shine at 13–15°C — 20 minutes in the fridge before dinner transforms them.',
  'High-tannin young reds (Nebbiolo, Pauillac, Barolo) soften markedly with 45–60 minutes of decanting.',
  'Crisp aromatic whites (Riesling, Vermentino, Sauvignon Blanc) lose delicate citrus aromatics if served straight out of an ice bath at 4°C — aim for 8–10°C.',
  'Always photograph both front and back labels when available — back labels often list the exact grape blend and appellation.',
];

function timeGreeting(): string {
  const hr = new Date().getHours();
  if (hr < 12) return 'Good morning';
  if (hr < 18) return 'Good afternoon';
  return 'Good evening';
}

export default function Home() {
  const nav = useNavigate();
  const { me, openAuthSheet } = useSession();
  const { plan, isPlus, scanQuota, openPaywall } = useEntitlements();

  const [cellar, setCellar] = useState<CellarBottleResponse[]>([]);
  const [recent, setRecent] = useState<ScanHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    Promise.allSettled([getCellar(), getHistory()]).then(([cRes, hRes]) => {
      if (!alive) return;
      if (cRes.status === 'fulfilled') setCellar(cRes.value);
      if (hRes.status === 'fulfilled') setRecent(hRes.value.slice(0, 3));
      setLoading(false);
    });
    return () => {
      alive = false;
    };
  }, []);

  const readyBottles = useMemo(
    () =>
      cellar
        .filter(
          (b) =>
            (b.status ?? 'in_cellar') === 'in_cellar' &&
            (b.drink_status === 'peak' || b.drink_status === 'ready')
        )
        .sort((a, b) => (a.drink_status === 'peak' ? -1 : b.drink_status === 'peak' ? 1 : 0))
        .slice(0, 8),
    [cellar]
  );

  // Discovery metrics only (appellations & wine styles explored — NEVER consumption counts per §8.1 / §11.4)
  const discoveries = useMemo(() => {
    const appellations = new Set<string>();
    const styles = new Set<string>();
    for (const b of cellar) {
      if (b.appellation) appellations.add(b.appellation.toLowerCase());
      if (b.wine_type) styles.add(b.wine_type.toLowerCase());
    }
    return { appellations: appellations.size, styles: styles.size };
  }, [cellar]);

  const tipOfDay = SOMMELIER_TIPS[new Date().getDate() % SOMMELIER_TIPS.length];
  const firstName = me?.user?.display_name?.split(' ')[0];

  async function openHistoryItem(item: ScanHistoryItem) {
    if ((item as ScanHistoryItem & { locked?: boolean }).locked) {
      openPaywall('history_locked');
      return;
    }
    try {
      const detail = await getHistoryDetail(item.id);
      nav('/result', { state: { result: detail.response } });
    } catch {
      nav('/history');
    }
  }

  return (
    <div className="space-y-5 py-4 max-w-lg mx-auto">
      {/* Greeting header */}
      <header className="flex items-center justify-between gap-3">
        <div>
          <p className="text-xs font-medium text-[#B9A9AD]">{timeGreeting()}</p>
          <h1 className="text-2xl font-serif font-semibold tracking-tight text-[#F6EFEA]">
            {firstName ? `${firstName}'s Cellar` : 'Today'}
          </h1>
        </div>
        <button
          type="button"
          onClick={() => (isPlus ? nav('/me') : openPaywall('home_header'))}
          className={`rounded-full px-3.5 py-1.5 text-xs font-semibold border transition-colors ${
            isPlus
              ? 'bg-[#F2DDAA]/15 border-[#F2DDAA]/35 text-[#F2DDAA]'
              : 'bg-wine-soft border-wine/35 text-wine-light hover:bg-wine/25'
          }`}
        >
          {isPlus ? 'Plus' : 'Upgrade'}
        </button>
      </header>

      {/* Hero Scan Card */}
      <div className="relative overflow-hidden rounded-[28px] bg-gradient-to-br from-[#7B1631] via-[#4D1022] to-[#1E141A] border border-white/12 p-5 shadow-2xl space-y-4">
        <div className="space-y-1">
          <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#F2DDAA]">
            Instant Sommelier
          </span>
          <h2 className="text-2xl font-serif font-semibold text-[#F6EFEA]">
            Scan a wine bottle
          </h2>
          <p className="text-xs text-[#E4D7DC] leading-relaxed">
            Get serving temperature, drink window, flavor rings, and dish pairings grounded in verified wine facts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => {
              void hapticTap();
              nav('/');
            }}
            className="inline-flex min-h-11 items-center gap-2 rounded-2xl bg-[#F6EFEA] px-4 py-2.5 text-xs font-bold text-[#0D090C] shadow-lg active:scale-95 transition-transform"
          >
            <ScanIcon className="h-4 w-4" />
            <span>Open Scanner</span>
          </button>
          {scanQuota && (
            <QuotaPill
              plan={plan}
              used={scanQuota.used}
              limit={scanQuota.limit}
              remaining={scanQuota.remaining}
              onTap={() =>
                plan === 'guest'
                  ? openAuthSheet('Sign in for 10 free scans every month and cellar sync.')
                  : openPaywall('home_quota')
              }
            />
          )}
        </div>
      </div>

      {/* Ready to Drink Carousel */}
      <section className="space-y-2.5" aria-labelledby="ready-heading">
        <div className="flex items-center justify-between">
          <h2 id="ready-heading" className="text-xs font-bold uppercase tracking-[0.14em] text-[#7C6B71]">
            Ready to drink
          </h2>
          <button
            type="button"
            onClick={() => nav('/cellar')}
            className="text-xs font-semibold text-wine-light hover:underline"
          >
            View cellar
          </button>
        </div>

        {loading ? (
          <div className="h-28 rounded-[24px] bg-surface border border-white/8 animate-pulse" />
        ) : readyBottles.length === 0 ? (
          <div className="rounded-[24px] border border-dashed border-white/12 bg-surface p-5 text-center space-y-1">
            <p className="text-sm font-semibold text-[#F6EFEA]">Add bottles to see what is ready</p>
            <p className="text-xs text-[#B9A9AD]">
              Bottles entering their Ready or Peak drink window appear right here.
            </p>
          </div>
        ) : (
          <div className="flex gap-3 overflow-x-auto pb-1">
            {readyBottles.map((b) => {
              const t = getWineTheme(b.wine_type);
              return (
                <button
                  key={b.id}
                  type="button"
                  onClick={() => nav('/cellar')}
                  className="shrink-0 w-52 rounded-[24px] border border-white/10 bg-surface p-4 text-left space-y-2 hover:bg-surface-2 transition-colors"
                  style={{ borderTopWidth: '3px', borderTopColor: t.accent }}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="rounded-full bg-[#41D6A0]/15 border border-[#41D6A0]/30 px-2 py-0.5 text-[10px] font-semibold text-[#41D6A0]">
                      {b.drink_status === 'peak' ? 'At Peak' : 'Ready'}
                    </span>
                    <span className="text-[11px] font-bold tabular-nums text-[#B9A9AD]">
                      {b.bottle_count ?? 1}×
                    </span>
                  </div>
                  <p className="font-serif font-semibold text-sm text-[#F6EFEA] line-clamp-2 leading-snug">
                    {b.canonical_producer && b.canonical_producer !== b.canonical_wine_name
                      ? `${b.canonical_producer} ${b.canonical_wine_name}`
                      : b.canonical_wine_name}
                  </p>
                  <p className="text-[11px] text-[#B9A9AD] truncate">
                    {[b.vintage, b.appellation].filter(Boolean).join(' · ')}
                  </p>
                </button>
              );
            })}
          </div>
        )}
      </section>

      {/* Tonight Shortcut Tile (F08, §8.5) */}
      <button
        type="button"
        onClick={() => {
          void hapticTap();
          nav('/tonight');
        }}
        className="flex w-full items-center justify-between rounded-[24px] border border-[#F2DDAA]/25 bg-surface p-4 text-left hover:bg-surface-2 transition-colors"
      >
        <div>
          <span className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#F2DDAA]">
            Tonight · Dish Matcher
          </span>
          <p className="mt-0.5 text-base font-serif font-semibold text-[#F6EFEA]">
            What should I open?
          </p>
          <p className="text-xs text-[#B9A9AD]">
            Match tonight's dinner against your ready cellar bottles.
          </p>
        </div>
        <ChevronRightIcon className="h-5 w-5 text-[#F2DDAA] shrink-0" />
      </button>

      {/* Discoveries Tiles (Strictly Discovery — Never Consumption Counts §8.1 / §11.4) */}
      <section className="grid grid-cols-2 gap-3" aria-label="Wine discoveries">
        <div className="rounded-[24px] border border-white/10 bg-surface p-4">
          <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#7C6B71]">
            Appellations
          </span>
          <p className="mt-1.5 text-3xl font-bold tabular-nums text-[#F6EFEA] leading-none">
            {discoveries.appellations}
          </p>
          <p className="mt-1 text-xs text-[#B9A9AD]">regions explored</p>
        </div>
        <div className="rounded-[24px] border border-white/10 bg-surface p-4">
          <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#7C6B71]">
            Wine Styles
          </span>
          <p className="mt-1.5 text-3xl font-bold tabular-nums text-[#F2DDAA] leading-none">
            {discoveries.styles}
          </p>
          <p className="mt-1 text-xs text-[#B9A9AD]">colors in cellar</p>
        </div>
      </section>

      {/* Recent Scans */}
      {recent.length > 0 && (
        <section className="space-y-2.5" aria-labelledby="recent-heading">
          <div className="flex items-center justify-between">
            <h2 id="recent-heading" className="text-xs font-bold uppercase tracking-[0.14em] text-[#7C6B71]">
              Recent scans
            </h2>
            <button
              type="button"
              onClick={() => nav('/history')}
              className="text-xs font-semibold text-wine-light hover:underline"
            >
              See all
            </button>
          </div>
          <div className="space-y-2">
            {recent.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => void openHistoryItem(item)}
                className="flex w-full items-center justify-between rounded-2xl border border-white/10 bg-surface px-4 py-3 text-left hover:bg-surface-2 transition-colors"
              >
                <div className="min-w-0 pr-2">
                  <p className="font-serif font-semibold text-sm text-[#F6EFEA] truncate">
                    {item.headline || 'Unknown Bottle'}
                  </p>
                  {item.vintage && (
                    <p className="text-xs text-[#B9A9AD] tabular-nums">Vintage {item.vintage}</p>
                  )}
                </div>
                <ChevronRightIcon className="h-4 w-4 text-[#7C6B71] shrink-0" />
              </button>
            ))}
          </div>
        </section>
      )}

      {/* Rotating Sommelier Tip Card */}
      <section className="rounded-[24px] border border-white/10 bg-surface p-4 space-y-1.5">
        <span className="text-[10px] font-bold uppercase tracking-[0.14em] text-[#F2DDAA]">
          Cellar Note
        </span>
        <p className="font-serif italic text-sm text-[#E7DADF] leading-relaxed">
          "{tipOfDay}"
        </p>
      </section>
    </div>
  );
}
