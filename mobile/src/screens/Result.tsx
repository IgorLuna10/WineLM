import { useState } from 'react';
import { useLocation, Navigate, useNavigate } from 'react-router-dom';
import { addCellarBottle, type FinalResponse } from '../api/client';
import { ApiError } from '../api/errors';
import { useSession } from '../auth/useSession';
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

function StructureRingGauge({ label, val }: { label: string; val: number }) {
  const clamped = Math.max(0, Math.min(5, val));
  const r = 24;
  const circumference = 2 * Math.PI * r;
  const dashOffset = circumference * (1 - clamped / 5);

  return (
    <div
      role="meter"
      aria-label={`${label}: ${val} out of 5`}
      aria-valuenow={val}
      aria-valuemin={1}
      aria-valuemax={5}
      className="flex flex-col items-center rounded-2xl bg-surface-2 border border-white/8 py-3 px-1.5"
    >
      <div className="relative h-14 w-14 flex items-center justify-center" aria-hidden="true">
        <svg className="h-14 w-14 -rotate-90" viewBox="0 0 60 60">
          <circle
            cx="30"
            cy="30"
            r={r}
            fill="none"
            stroke="rgba(255,255,255,0.08)"
            strokeWidth="5"
          />
          <circle
            cx="30"
            cy="30"
            r={r}
            fill="none"
            stroke="#E11D48"
            strokeWidth="5"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            className="transition-all duration-500 drop-shadow-[0_0_6px_rgba(225,29,72,0.55)]"
          />
        </svg>
        <div className="absolute inset-0 flex items-baseline justify-center pt-[18px]">
          <span className="text-sm font-bold tabular-nums text-white leading-none">{val}</span>
          <span className="text-[10px] font-medium tabular-nums text-zinc-500 leading-none">/5</span>
        </div>
      </div>
      <span className="mt-2 text-[11px] font-semibold text-zinc-300 tracking-tight text-center">
        {label}
      </span>
    </div>
  );
}

export default function Result() {
  const loc = useLocation();
  const nav = useNavigate();
  const { requireAuth, openUpgradeSheet } = useSession();
  const result = loc.state?.result as FinalResponse | undefined;

  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  if (!result) {
    return <Navigate to="/" replace />;
  }

  const { summary, capture_advice, drinking_guide, tasting_notes, food_pairings, uncertainties } = result;
  const isUnidentified = summary.tier === 'unidentified';

  async function handleSaveToCellar() {
    if (saving || saved) return;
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
        user_notes: 'Scanned with WineLM',
      });
      setSaved(true);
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
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300 border border-emerald-500/30">
            <CheckCircleIcon className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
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
          <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/15 px-3 py-1 text-xs font-semibold text-amber-300 border border-amber-500/30">
            <InfoIcon className="h-3.5 w-3.5 text-amber-400 shrink-0" />
            <span>{label}</span>
          </span>
        );
      }
      default:
        return (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-zinc-300 border border-white/15">
            <span>Unidentified Label</span>
          </span>
        );
    }
  };

  if (isUnidentified) {
    return (
      <div className="space-y-6 py-6 max-w-lg mx-auto">
        <div className="rounded-[28px] border border-white/10 bg-surface p-6 shadow-2xl">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-amber-500/15 text-2xl text-amber-400 border border-amber-500/25" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="11" cy="11" r="8"/>
              <line x1="21" y1="21" x2="16.65" y2="16.65"/>
            </svg>
          </div>
          <h1 className="mt-4 text-xl font-serif font-semibold tracking-tight text-white">Bottle not recognized</h1>
          <p className="mt-2 text-sm leading-relaxed text-zinc-400">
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
            className="mt-6 flex min-h-12 w-full items-center justify-center gap-2 rounded-2xl bg-wine px-4 py-3 font-semibold text-white shadow-[0_8px_24px_rgba(225,29,72,0.35)] transition-all hover:bg-wine-dark active:scale-[0.98] focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 focus-visible:ring-offset-surface"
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

  return (
    <div className="space-y-4 py-4 max-w-lg mx-auto">
      {/* Header card (Dark Vibe Hero) */}
      <div className="relative overflow-hidden rounded-[28px] border border-white/10 bg-surface p-5 shadow-xl">
        <div
          className="pointer-events-none absolute -top-20 -right-16 h-44 w-44 rounded-full bg-wine/15 blur-3xl"
          aria-hidden="true"
        />

        <div className="relative flex items-center justify-between gap-3">
          <div data-tour="confidenceBadge">{tierBadge()}</div>
          <button
            type="button"
            onClick={handleSaveToCellar}
            disabled={saving || saved}
            aria-pressed={saved}
            aria-label={saved ? 'Saved to cellar' : 'Save bottle to cellar'}
            className={`flex min-h-10 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all active:scale-95 focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 focus-visible:ring-offset-surface ${
              saved
                ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                : 'bg-wine/15 text-wine-light border border-wine/30 hover:bg-wine/25'
            }`}
          >
            {saved ? (
              <>
                <CheckCircleIcon className="h-3.5 w-3.5 text-emerald-400" />
                <span>✓ In Cellar</span>
              </>
            ) : saving ? (
              'Saving…'
            ) : (
              '+ Add to Cellar'
            )}
          </button>
        </div>

        <h1 className="relative mt-4 text-2xl font-serif font-semibold tracking-tight text-white leading-snug">
          {summary.headline}
        </h1>

        <div className="relative mt-2 flex flex-wrap items-center gap-1.5 text-sm text-zinc-400">
          {summary.wine_type && (
            <span className="rounded-md bg-white/10 border border-white/10 px-2 py-0.5 text-xs font-semibold capitalize text-zinc-200">
              {summary.wine_type === 'rose' ? 'Rosé' : summary.wine_type}
            </span>
          )}
          {summary.vintage && (
            <span className="font-medium text-zinc-200 tabular-nums">Vintage {summary.vintage}</span>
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
              <span className="rounded-full bg-amber-500/15 border border-amber-500/30 px-3 py-1 text-xs font-semibold text-amber-300">
                {summary.vibe_tag}
              </span>
            )}
            {summary.grapes?.map((g, i) => (
              <span
                key={i}
                className="rounded-full bg-wine-soft border border-wine/25 px-3 py-1 text-xs font-medium text-wine-light"
              >
                {g}
              </span>
            ))}
          </div>
        )}

        {saveError && (
          <p className="relative mt-2.5 text-xs font-medium text-rose-400">{saveError}</p>
        )}
      </div>

      {/* Capture advice banner if back label recommended */}
      {capture_advice?.needs_second_photo && (
        <div className="rounded-[24px] border border-sky-500/25 bg-sky-500/10 p-4 text-xs text-sky-100">
          <div className="flex items-start gap-2.5">
            <span className="shrink-0 text-base" aria-hidden="true">💡</span>
            <div>
              <p className="font-semibold text-sky-200">Tip to improve accuracy:</p>
              <p className="mt-0.5 leading-relaxed text-sky-200/80">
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
          className="rounded-[28px] border border-white/10 bg-surface p-5 shadow-xl"
          aria-labelledby="serving-heading"
        >
          <h2 id="serving-heading" className="text-[11px] font-bold uppercase tracking-[0.14em] text-zinc-500">
            Serving &amp; Drinking Guide
          </h2>

          {/* Oversized Glanceable Metric Tiles */}
          <div className="mt-3.5 grid grid-cols-2 gap-2.5">
            {/* Serving Temp Tile */}
            <div className="rounded-2xl bg-surface-2 border border-white/8 p-3.5 flex flex-col justify-between">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold text-zinc-400">
                <ThermometerIcon className="h-3.5 w-3.5 text-sky-400 shrink-0" />
                <span>Serving Temperature</span>
              </div>
              <div className="mt-2.5">
                <p className="text-xl font-bold tabular-nums tracking-tight text-white leading-none">
                  {drinking_guide.temperature.display_c}
                </p>
                <p className="mt-1 text-xs font-medium tabular-nums text-zinc-400">
                  ({drinking_guide.temperature.display_f})
                </p>
              </div>
            </div>

            {/* Drink Window Tile */}
            <div className="rounded-2xl bg-surface-2 border border-white/8 p-3.5 flex flex-col justify-between">
              <div className="flex items-center justify-between gap-1">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold text-zinc-400">
                  <CalendarIcon className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                  <span>Drink Window</span>
                </div>
              </div>
              <div className="mt-2.5">
                <p className="text-base font-bold tabular-nums text-emerald-300 leading-snug">
                  {drinking_guide.drink_window.window_years || 'Ready now'}
                </p>
                {drinking_guide.drink_window.status &&
                  drinking_guide.drink_window.status !== 'unknown' &&
                  drinking_guide.drink_window.status !== 'ready_to_drink' && (
                    <span
                      className={`mt-1.5 inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold capitalize border ${
                        drinking_guide.drink_window.status === 'peak'
                          ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
                          : drinking_guide.drink_window.status === 'ready'
                            ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/25'
                            : drinking_guide.drink_window.status === 'young'
                              ? 'bg-sky-500/15 text-sky-300 border-sky-500/25'
                              : 'bg-amber-500/15 text-amber-300 border-amber-500/25'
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

          {drinking_guide.drink_window.rationale && (
            <p className="mt-2.5 text-xs text-zinc-400 leading-relaxed">
              {drinking_guide.drink_window.rationale}
            </p>
          )}

          <div className="mt-3 divide-y divide-white/8 text-sm">
            {/* Decanting */}
            <div className="py-3">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 shrink-0">
                  <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-amber-500/15 text-amber-400" aria-hidden="true">
                    <ClockIcon className="h-4 w-4" />
                  </div>
                  <span className="font-medium text-zinc-300">Decanting</span>
                </div>
                <span className="font-semibold text-white text-right">
                  {drinking_guide.decanting.recommended
                    ? `Recommended (${drinking_guide.decanting.duration_minutes ?? 30} min)`
                    : 'Not required'}
                </span>
              </div>
              {drinking_guide.decanting.rationale && (
                <p className="mt-1 pl-9 text-xs text-zinc-400 leading-relaxed">
                  {drinking_guide.decanting.rationale}
                </p>
              )}
            </div>

            {/* Glassware */}
            <div className="py-3">
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-center gap-2.5 shrink-0 pt-0.5">
                  <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-wine-soft text-wine-light" aria-hidden="true">
                    <WineGlassIcon className="h-4 w-4" />
                  </div>
                  <span className="font-medium text-zinc-300">Glassware</span>
                </div>
                <div className="min-w-0 flex-1 text-right">
                  <span className="font-semibold text-white break-words block">
                    {glasswareInfo.primary}
                  </span>
                  {glasswareInfo.detail && (
                    <span className="mt-0.5 block text-xs text-zinc-400 leading-relaxed break-words">
                      {glasswareInfo.detail}
                    </span>
                  )}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Flavor & Structure Profile — Circular Ring Gauges */}
      {tasting_notes && (
        <section
          data-tour={!drinking_guide ? 'fieldDetail' : undefined}
          className="rounded-[28px] border border-white/10 bg-surface p-5 shadow-xl"
          aria-labelledby="structure-heading"
        >
          <h2 id="structure-heading" className="text-[11px] font-bold uppercase tracking-[0.14em] text-zinc-500">
            Flavor &amp; Structure Profile
          </h2>

          <div
            className={`mt-4 grid gap-2 ${
              structureMetrics.length === 4 ? 'grid-cols-4' : 'grid-cols-3'
            }`}
          >
            {structureMetrics.map(({ label, val }) => (
              <StructureRingGauge key={label} label={label} val={val} />
            ))}
          </div>

          {tasting_notes.narrative && (
            <div className="mt-4 rounded-2xl bg-surface-2 p-3.5 border border-white/8 text-xs leading-relaxed text-zinc-300">
              <p className="italic">"{tasting_notes.narrative}"</p>
            </div>
          )}

          {tasting_notes.primary_notes && tasting_notes.primary_notes.length > 0 && (
            <div className="mt-3.5 flex flex-wrap gap-1.5 pt-1" aria-label="Primary tasting descriptors">
              {tasting_notes.primary_notes.map((n, i) => (
                <span
                  key={i}
                  className="rounded-full bg-white/6 border border-white/10 px-3 py-1 text-xs font-medium text-zinc-200"
                >
                  {n.descriptor}
                </span>
              ))}
            </div>
          )}
        </section>
      )}

      {/* Food Pairings */}
      {food_pairings && (food_pairings.recommended?.length > 0 || food_pairings.avoid?.length > 0) && (
        <section className="rounded-[28px] border border-white/10 bg-surface p-5 shadow-xl" aria-labelledby="pairings-heading">
          <h2 id="pairings-heading" className="text-[11px] font-bold uppercase tracking-[0.14em] text-zinc-500">
            Food Pairings
          </h2>

          {food_pairings.recommended && food_pairings.recommended.length > 0 && (
            <div className="mt-4 space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-400">
                <ForkKnifeIcon className="h-3.5 w-3.5 text-emerald-400" />
                <h3>Recommended Dishes</h3>
              </div>
              <ul className="space-y-2 text-sm">
                {food_pairings.recommended.map((dp, i) => (
                  <li
                    key={i}
                    className="rounded-2xl bg-emerald-500/10 border border-emerald-500/20 p-3.5"
                  >
                    <p className="font-semibold text-white">{dp.dish}</p>
                    <p className="mt-0.5 text-xs leading-relaxed text-zinc-300">{dp.why_it_works}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {food_pairings.avoid && food_pairings.avoid.length > 0 && (
            <div className="mt-5 space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-400">
                <AlertTriangleIcon className="h-3.5 w-3.5 text-amber-400" />
                <h3>Dishes to Avoid</h3>
              </div>
              <ul className="space-y-2 text-sm">
                {food_pairings.avoid.map((clash, i) => (
                  <li
                    key={i}
                    className="rounded-2xl bg-wine-soft border border-wine/20 p-3.5"
                  >
                    <p className="font-semibold text-white">{clash.dish_category}</p>
                    <p className="mt-0.5 text-xs leading-relaxed text-zinc-300">{clash.conflict_reason}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      {/* Explicit Uncertainties */}
      {uncertainties && uncertainties.length > 0 && (
        <section className="rounded-2xl bg-surface-2 border border-white/10 p-4 text-xs text-zinc-300" aria-label="Uncertainties">
          <div className="flex items-center gap-1.5 font-semibold text-zinc-200">
            <InfoIcon className="h-3.5 w-3.5 text-zinc-400" />
            <p>Unconfirmed details:</p>
          </div>
          <ul className="mt-1.5 list-inside list-disc space-y-1 pl-1 text-zinc-400">
            {uncertainties.map((u, i) => (
              <li key={i}>{u}</li>
            ))}
          </ul>
        </section>
      )}

      <button
        type="button"
        onClick={() => nav('/')}
        className="flex min-h-12 w-full items-center justify-center gap-2 rounded-2xl border border-white/12 bg-surface px-4 py-3 font-semibold text-white shadow-lg transition-all hover:bg-surface-2 active:scale-[0.98] focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 focus-visible:ring-offset-canvas"
      >
        <ScanIcon className="h-4 w-4 text-wine-light" />
        <span>Scan another bottle</span>
      </button>
    </div>
  );
}
