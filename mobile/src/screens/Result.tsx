import { useState } from 'react';
import { useLocation, Navigate, useNavigate } from 'react-router-dom';
import { addCellarBottle, type FinalResponse } from '../api/client';
import { ApiError } from '../api/errors';
import { useSession } from '../auth/useSession';
import { getWineTheme } from '../design/theme';
import { hapticPrimary, hapticSuccess, hapticTap } from '../lib/haptics';
import { trackEvent } from '../lib/analytics';
import Ring, { describeStructureScore } from '../design/components/Ring';
import DrinkWindowArc from '../design/components/DrinkWindowArc';
import TraceabilitySheet from '../design/components/TraceabilitySheet';
import ServeSheet from '../design/components/ServeSheet';
import { shareWineCard } from '../lib/shareCard';
import {
  WineGlassIcon,
  ThermometerIcon,
  ClockIcon,
  CalendarIcon,
  CheckCircleIcon,
  InfoIcon,
  AlertTriangleIcon,
  ForkKnifeIcon,
  ScanIcon,
} from '../components/Icons';

function formatGlassware(raw?: string) {
  if (!raw) return { primary: 'Standard Wine Glass', detail: null };
  const match = raw.match(/^(.*?)\s+(?:(?:with|allowing|preferable)\s+(.*)|\((.*)|(?:(to\s+preserve\s+.*)))$/i);
  if (match && match[1].length <= 35) {
    const rawDetail = match[2] ?? match[3] ?? match[4] ?? '';
    let detail = rawDetail.trim();
    if (match[3] !== undefined && !detail.startsWith('(') && !detail.endsWith(')')) {
      detail = `(${detail}`;
    }
    return {
      primary: match[1].trim(),
      detail: detail.replace(/\)$/, ''),
    };
  }
  return { primary: raw, detail: null };
}

export default function Result() {
  const loc = useLocation();
  const nav = useNavigate();
  const { requireAuth, openUpgradeSheet } = useSession();
  const result = loc.state?.result as FinalResponse | undefined;

  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [selectedMetric, setSelectedMetric] = useState<{ label: string; val: number } | null>(null);
  const [pairingTab, setPairingTab] = useState<'recommended' | 'avoid'>('recommended');
  const [traceOpen, setTraceOpen] = useState(false);
  const [serveOpen, setServeOpen] = useState(false);
  const [sharing, setSharing] = useState(false);
  const [uncertaintiesOpen, setUncertaintiesOpen] = useState(false);

  if (!result) {
    return <Navigate to="/" replace />;
  }

  const { summary, capture_advice, drinking_guide, tasting_notes, food_pairings, uncertainties, traceability_log } =
    result;
  const isUnidentified = summary.tier === 'unidentified';
  const theme = getWineTheme(summary.wine_type);

  async function handleSaveToCellar() {
    if (saving || saved) return;
    void hapticPrimary();
    setSaving(true);
    setSaveError(null);
    try {
      await addCellarBottle({
        wine_id: summary.match_info?.matched_id ?? undefined,
        canonical_producer:
          summary.match_info?.canonical_producer ||
          result?.extraction?.producer?.value ||
          summary.headline ||
          'Unknown Producer',
        canonical_wine_name:
          summary.match_info?.canonical_wine_name ||
          result?.extraction?.wine_name?.value ||
          summary.headline ||
          'Unknown Wine',
        vintage: summary.vintage ?? undefined,
        appellation: summary.appellation ?? undefined,
        wine_type: summary.wine_type ?? undefined,
        bottle_count: 1,
        drink_window: drinking_guide?.drink_window?.window_years ?? undefined,
        drink_from_year: drinking_guide?.drink_window?.drink_from_year ?? undefined,
        drink_to_year: drinking_guide?.drink_window?.drink_to_year ?? undefined,
        peak_year: drinking_guide?.drink_window?.peak_year ?? undefined,
        profile_json: tasting_notes?.structure
          ? {
              structure: tasting_notes.structure,
              serving_temp: drinking_guide?.temperature,
              decanting: drinking_guide?.decanting,
            }
          : undefined,
        user_notes: 'Scanned with WineLM',
      });
      setSaved(true);
      void hapticSuccess();
      void trackEvent('cellar_add', { wine_type: summary.wine_type ?? 'unknown' });
    } catch (e) {
      if (e instanceof ApiError && e.status === 401 && e.code === 'auth_required') {
        const authed = await requireAuth(
          'Save this bottle. Create a free account to keep your cellar safe and in sync.'
        );
        if (authed) {
          setSaving(false);
          void handleSaveToCellar();
          return;
        }
      } else if (e instanceof ApiError && e.status === 402 && e.code === 'cellar_limit') {
        const lim = Number(e.extras?.limit ?? 25);
        void trackEvent('cellar_limit_block', { limit: lim });
        openUpgradeSheet({
          source: 'cellar_limit',
          title: `Your cellar is full (${lim} of ${lim})`,
          body: 'Upgrade to WineLM Plus for unlimited cellar tracking and label photos.',
        });
      } else {
        setSaveError('Could not save to cellar. Try again later.');
      }
    } finally {
      setSaving(false);
    }
  }

  const tierBadge = () => {
    switch (summary.tier) {
      case 'identified_wine':
        return (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#41D6A0]/15 px-3 py-1 text-xs font-semibold text-[#41D6A0] border border-[#41D6A0]/30">
            <CheckCircleIcon className="h-3.5 w-3.5 text-[#41D6A0] shrink-0" />
            <span>Exact Wine Matched</span>
          </span>
        );
      case 'identified_style': {
        const hasStyleContext = Boolean(summary.appellation || (summary.grapes && summary.grapes.length > 0));
        const label = summary.appellation
          ? 'Appellation & Style Matched'
          : hasStyleContext
            ? 'Style & Label Matched'
            : 'Label Read';
        return (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F5B94A]/15 px-3 py-1 text-xs font-semibold text-[#F5B94A] border border-[#F5B94A]/30">
            <InfoIcon className="h-3.5 w-3.5 text-[#F5B94A] shrink-0" />
            <span>{label}</span>
          </span>
        );
      }
      default:
        return (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-[#B9A9AD] border border-white/15">
            <span>Unidentified Label</span>
          </span>
        );
    }
  };

  if (isUnidentified) {
    return (
      <div className="space-y-6 py-6 max-w-lg mx-auto">
        <div className="rounded-[28px] border border-white/10 bg-surface p-6 shadow-2xl">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#F5B94A]/15 text-2xl text-[#F5B94A] border border-[#F5B94A]/25" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="11" cy="11" r="8"/>
              <line x1="21" y1="21" x2="16.65" y2="16.65"/>
            </svg>
          </div>
          <h1 className="mt-4 text-xl font-serif font-semibold tracking-tight text-[#F6EFEA]">Bottle not recognized</h1>
          <p className="mt-2 text-sm leading-relaxed text-[#B9A9AD]">
            We couldn't clearly identify this bottle from the image. Try taking a photo of the front label straight on, in good light with no glare.
          </p>
          {capture_advice?.user_prompt_message && (
            <div className="mt-4 flex items-start gap-2.5 rounded-2xl bg-sky-500/10 p-4 border border-sky-500/25 text-xs text-sky-200">
              <span className="shrink-0 text-base" aria-hidden="true">💡</span>
              <p className="leading-relaxed">{capture_advice.user_prompt_message}</p>
            </div>
          )}
          <button
            type="button"
            onClick={() => nav('/')}
            className="mt-6 flex min-h-12 w-full items-center justify-center gap-2 rounded-2xl bg-wine px-4 py-3 font-semibold text-white shadow-[0_8px_24px_rgba(179,37,82,0.4)] transition-all hover:bg-wine-dark active:scale-[0.98]"
          >
            <ScanIcon className="h-4 w-4" />
            <span>Take another photo</span>
          </button>
        </div>
      </div>
    );
  }

  const glasswareInfo = formatGlassware(drinking_guide?.glass_type);
  const structureMetrics = tasting_notes
    ? [
        { label: 'Acidity', val: tasting_notes.structure.acidity },
        ...(tasting_notes.structure.tannin != null
          ? [{ label: 'Tannins', val: tasting_notes.structure.tannin }]
          : []),
        { label: 'Body', val: tasting_notes.structure.body },
        { label: 'Sweetness', val: tasting_notes.structure.sweetness },
      ]
    : [];

  const recommendedCount = food_pairings?.recommended?.length ?? 0;
  const avoidCount = food_pairings?.avoid?.length ?? 0;

  return (
    <div className="space-y-4 py-4 max-w-lg mx-auto">
      {/* Wine-Type Adaptive Hero Card (§8.2 & §8.5) */}
      <div
        className="relative overflow-hidden rounded-[28px] border border-white/12 p-5 shadow-2xl"
        style={{
          background: `linear-gradient(155deg, ${theme.from} 0%, ${theme.to} 68%, #150E12 100%)`,
        }}
      >
        <div
          className="pointer-events-none absolute -top-20 -right-14 h-48 w-48 rounded-full blur-3xl opacity-30"
          style={{ backgroundColor: theme.accent }}
          aria-hidden="true"
        />

        <div className="relative flex items-center justify-between gap-2">
          <div data-tour="confidenceBadge">{tierBadge()}</div>
          <button
            type="button"
            onClick={handleSaveToCellar}
            disabled={saving || saved}
            aria-pressed={saved}
            aria-label={saved ? 'Saved to cellar' : 'Save bottle to cellar'}
            className={`flex min-h-10 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all active:scale-95 focus-visible:ring-2 focus-visible:ring-wine ${
              saved
                ? 'bg-[#41D6A0]/20 text-[#41D6A0] border border-[#41D6A0]/35'
                : 'bg-black/35 text-[#F6EFEA] border border-white/20 hover:bg-black/50'
            }`}
          >
            {saved ? (
              <>
                <CheckCircleIcon className="h-3.5 w-3.5 text-[#41D6A0]" />
                <span>✓ In Cellar</span>
              </>
            ) : saving ? (
              'Saving…'
            ) : (
              '+ Add to Cellar'
            )}
          </button>
        </div>

        <h1 className="relative mt-4 text-2xl font-serif font-semibold tracking-tight text-[#F6EFEA] leading-snug">
          {summary.headline}
        </h1>

        <div className="relative mt-2 flex flex-wrap items-center gap-1.5 text-sm text-[#E4D7DC]">
          {summary.wine_type && (
            <span
              className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize text-[#F6EFEA] border"
              style={{ backgroundColor: theme.badgeBg, borderColor: theme.badgeBorder }}
            >
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: theme.dot }} aria-hidden="true" />
              {summary.wine_type === 'rose' ? 'Rosé' : summary.wine_type}
            </span>
          )}
          {summary.vintage && (
            <span className="font-medium text-[#F6EFEA] tabular-nums">Vintage {summary.vintage}</span>
          )}
          {summary.appellation && (
            <>
              {(summary.vintage || summary.wine_type) && <span aria-hidden="true">•</span>}
              <span>{summary.appellation}</span>
            </>
          )}
          {summary.region && summary.region !== summary.appellation && (
            <span>• {summary.region}</span>
          )}
          {summary.country && <span>• {summary.country}</span>}
        </div>

        {(summary.vibe_tag || (summary.grapes && summary.grapes.length > 0)) && (
          <div className="relative mt-4 flex flex-wrap gap-1.5" aria-label="Style and grape varieties">
            {summary.vibe_tag && (
              <span className="rounded-full bg-[#F2DDAA]/15 border border-[#F2DDAA]/35 px-3 py-1 text-xs font-semibold text-[#F2DDAA]">
                {summary.vibe_tag}
              </span>
            )}
            {summary.grapes?.map((g, i) => (
              <span
                key={i}
                className="rounded-full px-3 py-1 text-xs font-medium text-[#F6EFEA] border"
                style={{ backgroundColor: theme.badgeBg, borderColor: theme.badgeBorder }}
              >
                {g}
              </span>
            ))}
          </div>
        )}

        {/* Quick "How we know" traceability pill right in the hero */}
        {traceability_log && traceability_log.length > 0 && (
          <div className="relative mt-4 pt-3 border-t border-white/10 flex items-center justify-between">
            <span className="text-[11px] text-[#B9A9AD]">
              Grounded in {traceability_log.length} verified facts
            </span>
            <button
              type="button"
              onClick={() => {
                void hapticTap();
                setTraceOpen(true);
              }}
              className="rounded-full bg-black/30 border border-white/15 px-3 py-1 text-[11px] font-semibold text-[#F2DDAA] hover:bg-black/45 transition-colors"
            >
              How we know →
            </button>
          </div>
        )}

        {saveError && (
          <p className="relative mt-2.5 text-xs font-medium text-[#FF6B7A]">{saveError}</p>
        )}
      </div>

      {/* Capture advice banner if back label recommended */}
      {capture_advice?.needs_second_photo && (
        <div className="rounded-[24px] border border-sky-500/25 bg-sky-500/10 p-4 text-xs text-sky-100">
          <div className="flex items-start gap-2.5">
            <span className="shrink-0 text-base" aria-hidden="true">💡</span>
            <div>
              <p className="font-semibold text-sky-200">Tip to improve accuracy:</p>
              <p className="mt-0.5 leading-relaxed text-sky-200/85">
                {capture_advice.user_prompt_message ||
                  'Photographing the back label helps confirm vintage and producer details.'}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Serving & Drinking Guide */}
      {drinking_guide && (
        <section
          data-tour="fieldDetail"
          className="rounded-[28px] border border-white/10 bg-surface p-5 shadow-xl space-y-3.5"
          aria-labelledby="serving-heading"
        >
          <h2 id="serving-heading" className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#7C6B71]">
            Serving &amp; Drinking Guide
          </h2>

          {/* Oversized Glanceable Metric Tiles */}
          <div className="grid grid-cols-2 gap-2.5">
            <div className="rounded-2xl bg-surface-2 border border-white/8 p-3.5 flex flex-col justify-between">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#B9A9AD]">
                <ThermometerIcon className="h-3.5 w-3.5 text-sky-400 shrink-0" />
                <span>Serving Temperature</span>
              </div>
              <div className="mt-2.5">
                <p className="text-xl font-bold tabular-nums tracking-tight text-[#F6EFEA] leading-none">
                  {drinking_guide.temperature.display_c}
                </p>
                <p className="mt-1 text-xs font-medium tabular-nums text-[#B9A9AD]">
                  ({drinking_guide.temperature.display_f})
                </p>
              </div>
            </div>

            <div className="rounded-2xl bg-surface-2 border border-white/8 p-3.5 flex flex-col justify-between">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#B9A9AD]">
                <CalendarIcon className="h-3.5 w-3.5 text-[#41D6A0] shrink-0" />
                <span>Drink Window</span>
              </div>
              <div className="mt-2.5">
                <p className="text-base font-bold tabular-nums text-[#41D6A0] leading-snug">
                  {drinking_guide.drink_window.window_years || 'Ready now'}
                </p>
                {drinking_guide.drink_window.status &&
                  drinking_guide.drink_window.status !== 'unknown' &&
                  drinking_guide.drink_window.status !== 'ready_to_drink' && (
                    <span
                      className={`mt-1.5 inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold capitalize border ${
                        drinking_guide.drink_window.status === 'peak'
                          ? 'bg-[#F2DDAA]/15 text-[#F2DDAA] border-[#F2DDAA]/30'
                          : drinking_guide.drink_window.status === 'ready'
                            ? 'bg-[#41D6A0]/15 text-[#41D6A0] border-[#41D6A0]/30'
                            : drinking_guide.drink_window.status === 'young'
                              ? 'bg-sky-500/15 text-sky-300 border-sky-500/25'
                              : 'bg-[#F5B94A]/15 text-[#F5B94A] border-[#F5B94A]/30'
                      }`}
                    >
                      {drinking_guide.drink_window.status === 'past'
                        ? 'Past peak'
                        : drinking_guide.drink_window.status}
                    </span>
                  )}
              </div>
            </div>
          </div>

          {/* Visual Drink Window Maturity Timeline (§8.5) */}
          <DrinkWindowArc
            status={drinking_guide.drink_window.status}
            drinkFromYear={drinking_guide.drink_window.drink_from_year}
            peakYear={drinking_guide.drink_window.peak_year}
            drinkToYear={drinking_guide.drink_window.drink_to_year}
            windowYears={drinking_guide.drink_window.window_years}
            vintage={summary.vintage}
          />

          {drinking_guide.drink_window.rationale && (
            <p className="text-xs text-[#B9A9AD] leading-relaxed">
              {drinking_guide.drink_window.rationale}
            </p>
          )}

          <div className="divide-y divide-white/8 text-sm">
            {/* Decanting */}
            <div className="py-3">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 shrink-0">
                  <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#F5B94A]/15 text-[#F5B94A]" aria-hidden="true">
                    <ClockIcon className="h-4 w-4" />
                  </div>
                  <span className="font-medium text-[#B9A9AD]">Decanting</span>
                </div>
                <span className="font-semibold text-[#F6EFEA] text-right">
                  {drinking_guide.decanting.recommended
                    ? `Recommended (${drinking_guide.decanting.duration_minutes ?? 30} min)`
                    : 'Not required'}
                </span>
              </div>
              {drinking_guide.decanting.rationale && (
                <p className="mt-1 pl-9 text-xs text-[#B9A9AD] leading-relaxed">
                  {drinking_guide.decanting.rationale}
                </p>
              )}
            </div>

            {/* Glassware */}
            <div className="py-3">
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-center gap-2.5 shrink-0 pt-0.5">
                  <div
                    className="flex h-7 w-7 items-center justify-center rounded-lg"
                    style={{ backgroundColor: theme.badgeBg, color: theme.accent }}
                    aria-hidden="true"
                  >
                    <WineGlassIcon className="h-4 w-4" />
                  </div>
                  <span className="font-medium text-[#B9A9AD]">Glassware</span>
                </div>
                <div className="min-w-0 flex-1 text-right">
                  <span className="font-semibold text-[#F6EFEA] break-words block">
                    {glasswareInfo.primary}
                  </span>
                  {glasswareInfo.detail && (
                    <span className="mt-0.5 block text-xs text-[#B9A9AD] leading-relaxed break-words">
                      {glasswareInfo.detail}
                    </span>
                  )}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Flavor & Structure Profile — Wine-Themed Interactive Rings */}
      {tasting_notes && (
        <section
          data-tour={!drinking_guide ? 'fieldDetail' : undefined}
          className="rounded-[28px] border border-white/10 bg-surface p-5 shadow-xl"
          aria-labelledby="structure-heading"
        >
          <div className="flex items-center justify-between">
            <h2 id="structure-heading" className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#7C6B71]">
              Flavor &amp; Structure Profile
            </h2>
            <span className="text-[10px] text-[#7C6B71]">Tap a ring</span>
          </div>

          <div
            className={`mt-4 grid gap-2 ${
              structureMetrics.length === 4 ? 'grid-cols-4' : 'grid-cols-3'
            }`}
          >
            {structureMetrics.map(({ label, val }, idx) => (
              <Ring
                key={label}
                label={label}
                val={val}
                accent={theme.accent}
                staggerMs={idx * 80}
                selected={selectedMetric?.label === label}
                onSelect={() => {
                  void hapticTap();
                  setSelectedMetric((cur) => (cur?.label === label ? null : { label, val }));
                }}
              />
            ))}
          </div>

          {selectedMetric && (
            <div className="mt-3 rounded-2xl bg-surface-2 border border-white/12 px-3.5 py-2.5 text-xs text-[#F6EFEA] leading-relaxed">
              <span className="font-semibold" style={{ color: theme.accent }}>
                {selectedMetric.label}:{' '}
              </span>
              {describeStructureScore(selectedMetric.label, selectedMetric.val)}
            </div>
          )}

          {tasting_notes.narrative && (
            <div className="mt-4 rounded-2xl bg-surface-2 p-4 border border-white/8 text-sm leading-relaxed text-[#E7DADF]">
              <p className="font-serif italic">"{tasting_notes.narrative}"</p>
            </div>
          )}

          {tasting_notes.primary_notes && tasting_notes.primary_notes.length > 0 && (
            <div className="mt-3.5 flex flex-wrap gap-1.5 pt-1" aria-label="Primary tasting descriptors">
              {tasting_notes.primary_notes.map((n, i) => (
                <span
                  key={i}
                  className="rounded-full bg-white/6 border border-white/10 px-3 py-1 text-xs font-medium text-[#F6EFEA]"
                >
                  {n.descriptor}
                </span>
              ))}
            </div>
          )}
        </section>
      )}

      {/* Food Pairings — Segmented Control (§8.5) */}
      {food_pairings && (recommendedCount > 0 || avoidCount > 0) && (
        <section className="rounded-[28px] border border-white/10 bg-surface p-5 shadow-xl space-y-4" aria-labelledby="pairings-heading">
          <div className="flex items-center justify-between gap-2">
            <h2 id="pairings-heading" className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#7C6B71]">
              Food Pairings
            </h2>
            {recommendedCount > 0 && avoidCount > 0 && (
              <div className="flex rounded-full bg-surface-2 p-1 border border-white/8 text-[11px] font-semibold" role="tablist">
                <button
                  type="button"
                  role="tab"
                  aria-selected={pairingTab === 'recommended'}
                  onClick={() => {
                    void hapticTap();
                    setPairingTab('recommended');
                  }}
                  className={`rounded-full px-3 py-1 transition-colors ${
                    pairingTab === 'recommended' ? 'bg-[#41D6A0]/20 text-[#41D6A0]' : 'text-[#B9A9AD]'
                  }`}
                >
                  Pairs with ({recommendedCount})
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={pairingTab === 'avoid'}
                  onClick={() => {
                    void hapticTap();
                    setPairingTab('avoid');
                  }}
                  className={`rounded-full px-3 py-1 transition-colors ${
                    pairingTab === 'avoid' ? 'bg-[#FF6B7A]/20 text-[#FF6B7A]' : 'text-[#B9A9AD]'
                  }`}
                >
                  Avoid ({avoidCount})
                </button>
              </div>
            )}
          </div>

          {pairingTab === 'recommended' && recommendedCount > 0 && (
            <div className="space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[#41D6A0]">
                <ForkKnifeIcon className="h-3.5 w-3.5 text-[#41D6A0]" />
                <h3>Recommended Dishes</h3>
              </div>
              <ul className="space-y-2 text-sm">
                {food_pairings.recommended.map((dp, i) => (
                  <li
                    key={i}
                    className="rounded-2xl bg-[#41D6A0]/8 border border-[#41D6A0]/20 p-3.5"
                  >
                    <p className="font-semibold text-[#F6EFEA]">{dp.dish}</p>
                    <p className="mt-0.5 text-xs leading-relaxed text-[#B9A9AD]">{dp.why_it_works}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {(pairingTab === 'avoid' || recommendedCount === 0) && avoidCount > 0 && (
            <div className="space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-[#FF6B7A]">
                <AlertTriangleIcon className="h-3.5 w-3.5 text-[#FF6B7A]" />
                <h3>Dishes to Avoid</h3>
              </div>
              <ul className="space-y-2 text-sm">
                {food_pairings.avoid.map((clash, i) => (
                  <li
                    key={i}
                    className="rounded-2xl bg-[#FF6B7A]/8 border border-[#FF6B7A]/20 p-3.5"
                  >
                    <p className="font-semibold text-[#F6EFEA]">{clash.dish_category}</p>
                    <p className="mt-0.5 text-xs leading-relaxed text-[#B9A9AD]">{clash.conflict_reason}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      {/* Collapsible Unconfirmed Details Accordion (§8.5) */}
      {uncertainties && uncertainties.length > 0 && (
        <section className="rounded-2xl bg-surface-2 border border-white/10 text-xs text-[#B9A9AD]" aria-label="Uncertainties">
          <button
            type="button"
            aria-expanded={uncertaintiesOpen}
            onClick={() => setUncertaintiesOpen((o) => !o)}
            className="flex w-full items-center justify-between p-4 text-left font-semibold text-[#F6EFEA]"
          >
            <span className="flex items-center gap-1.5">
              <InfoIcon className="h-3.5 w-3.5 text-[#B9A9AD]" />
              <span>What WineLM could not verify ({uncertainties.length})</span>
            </span>
            <span className="text-[#7C6B71]">{uncertaintiesOpen ? '▲' : '▼'}</span>
          </button>
          {uncertaintiesOpen && (
            <ul className="px-4 pb-4 list-inside list-disc space-y-1 text-[#B9A9AD]">
              {uncertainties.map((u, i) => (
                <li key={i}>{u}</li>
              ))}
            </ul>
          )}
        </section>
      )}

      {/* Action Row: Plan my serving (F07) & Share card (F14) */}
      <div className="grid grid-cols-2 gap-2.5">
        {drinking_guide && (
          <button
            type="button"
            onClick={() => {
              void hapticTap();
              void trackEvent('serve_plan_created', { wine_type: summary.wine_type ?? 'unknown' });
              setServeOpen(true);
            }}
            className="flex min-h-12 items-center justify-center gap-2 rounded-2xl bg-wine px-4 py-3 text-xs font-bold text-white shadow-[0_8px_24px_rgba(179,37,82,0.4)] hover:bg-wine-dark active:scale-[0.98]"
          >
            <span>Plan my serving</span>
          </button>
        )}
        <button
          type="button"
          disabled={sharing}
          onClick={async () => {
            setSharing(true);
            void hapticTap();
            try {
              await shareWineCard(result);
              void trackEvent('share_card', { wine_type: summary.wine_type ?? 'unknown' });
            } catch {
              // Ignore cancelled share
            } finally {
              setSharing(false);
            }
          }}
          className={`flex min-h-12 items-center justify-center gap-2 rounded-2xl border border-white/12 bg-surface px-4 py-3 text-xs font-semibold text-[#F6EFEA] hover:bg-surface-2 active:scale-[0.98] disabled:opacity-50 ${
            !drinking_guide ? 'col-span-2' : ''
          }`}
        >
          <span>{sharing ? 'Preparing card…' : 'Share wine card'}</span>
        </button>
      </div>

      <button
        type="button"
        onClick={() => nav('/')}
        className="flex min-h-12 w-full items-center justify-center gap-2 rounded-2xl border border-white/12 bg-surface px-4 py-3 font-semibold text-[#F6EFEA] shadow-lg transition-all hover:bg-surface-2 active:scale-[0.98]"
      >
        <ScanIcon className="h-4 w-4 text-wine-light" />
        <span>Scan another bottle</span>
      </button>

      <ServeSheet
        isOpen={serveOpen}
        onClose={() => setServeOpen(false)}
        wineTitle={summary.headline}
        targetMinC={drinking_guide?.temperature?.min_c ?? 14}
        targetMaxC={drinking_guide?.temperature?.max_c ?? 16}
        decantMinutes={
          drinking_guide?.decanting?.recommended
            ? (drinking_guide.decanting.duration_minutes ?? 30)
            : 0
        }
      />

      <TraceabilitySheet
        isOpen={traceOpen}
        onClose={() => setTraceOpen(false)}
        entries={traceability_log ?? []}
        tierExplanation={summary.tier_explanation}
      />
    </div>
  );
}
