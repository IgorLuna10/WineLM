import { useState } from 'react';
import { useLocation, Navigate, useNavigate } from 'react-router-dom';
import { addCellarBottle, type FinalResponse } from '../api/client';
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
    } catch {
      setSaveError('Could not save to cellar. Try again later.');
    } finally {
      setSaving(false);
    }
  }

  const tierBadge = () => {
    switch (summary.tier) {
      case 'identified_wine':
        return (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800 border border-emerald-200">
            <CheckCircleIcon className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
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
          <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-800 border border-amber-200">
            <InfoIcon className="h-3.5 w-3.5 text-amber-600 shrink-0" />
            <span>{label}</span>
          </span>
        );
      }
      default:
        return (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-stone-100 px-3 py-1 text-xs font-semibold text-stone-700 border border-stone-200">
            <span>Unidentified Label</span>
          </span>
        );
    }
  };

  if (isUnidentified) {
    return (
      <div className="space-y-6 py-6 max-w-lg mx-auto">
        <div className="rounded-3xl border border-stone-200/90 bg-white p-6 shadow-sm">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-amber-50 text-2xl text-amber-700 border border-amber-100" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
              <circle cx="11" cy="11" r="8"/>
              <line x1="21" y1="21" x2="16.65" y2="16.65"/>
            </svg>
          </div>
          <h1 className="mt-4 text-xl font-serif font-semibold tracking-tight text-stone-900">Bottle not recognized</h1>
          <p className="mt-2 text-sm leading-relaxed text-stone-600">
            We couldn't clearly identify this bottle from the image. Try taking a photo of the front label straight on, in good light with no glare.
          </p>
          {capture_advice?.user_prompt_message && (
            <div className="mt-4 flex items-start gap-2.5 rounded-2xl bg-sky-50/90 p-4 border border-sky-100 text-xs text-sky-950">
              <span className="shrink-0 text-base" aria-hidden="true">💡</span>
              <p className="leading-relaxed">{capture_advice.user_prompt_message}</p>
            </div>
          )}
          <button
            type="button"
            onClick={() => nav('/')}
            className="mt-6 flex min-h-12 w-full items-center justify-center gap-2 rounded-2xl bg-wine px-4 py-3 font-semibold text-white shadow-sm transition-all hover:bg-wine-dark active:scale-[0.98] focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2"
          >
            <ScanIcon className="h-4 w-4" />
            <span>Take another photo</span>
          </button>
        </div>
      </div>
    );
  }

  const glasswareInfo = formatGlassware(drinking_guide?.glass_type);

  return (
    <div className="space-y-4 py-4 max-w-lg mx-auto">
      {/* Header card (Sommelier Hero Style) */}
      <div className="rounded-3xl border border-stone-200/80 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between gap-3">
          <div data-tour="confidenceBadge">{tierBadge()}</div>
          <button
            type="button"
            onClick={handleSaveToCellar}
            disabled={saving || saved}
            aria-pressed={saved}
            aria-label={saved ? 'Saved to cellar' : 'Save bottle to cellar'}
            className={`flex min-h-10 items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all active:scale-95 focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 ${
              saved
                ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                : 'bg-stone-100 text-stone-800 hover:bg-stone-200 active:bg-stone-200'
            }`}
          >
            {saved ? (
              <>
                <CheckCircleIcon className="h-3.5 w-3.5 text-emerald-600" />
                <span>✓ In Cellar</span>
              </>
            ) : saving ? (
              'Saving…'
            ) : (
              '+ Add to Cellar'
            )}
          </button>
        </div>

        <h1 className="mt-3.5 text-xl font-serif font-semibold tracking-tight text-stone-900 leading-snug">
          {summary.headline}
        </h1>

        <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-sm text-stone-600">
          {summary.wine_type && (
            <span className="rounded-md bg-stone-100 px-2 py-0.5 text-xs font-semibold capitalize text-stone-700">
              {summary.wine_type === 'rose' ? 'Rosé' : summary.wine_type}
            </span>
          )}
          {summary.vintage && (
            <span className="font-medium text-stone-800">Vintage {summary.vintage}</span>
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
          <div className="mt-3.5 flex flex-wrap gap-1.5" aria-label="Style and grape varieties">
            {summary.vibe_tag && (
              <span className="rounded-full bg-amber-50 border border-amber-200 px-2.5 py-1 text-xs font-semibold text-amber-900">
                {summary.vibe_tag}
              </span>
            )}
            {summary.grapes?.map((g, i) => (
              <span
                key={i}
                className="rounded-full bg-rose-50 border border-rose-100 px-2.5 py-1 text-xs font-medium text-wine"
              >
                {g}
              </span>
            ))}
          </div>
        )}

        {saveError && (
          <p className="mt-2.5 text-xs font-medium text-red-600">{saveError}</p>
        )}
      </div>

      {/* Capture advice banner if back label recommended */}
      {capture_advice?.needs_second_photo && (
        <div className="rounded-2xl border border-sky-200 bg-sky-50/90 p-4 text-xs text-sky-950 shadow-xs">
          <div className="flex items-start gap-2.5">
            <span className="shrink-0 text-base" aria-hidden="true">💡</span>
            <div>
              <p className="font-semibold text-sky-950">Tip to improve accuracy:</p>
              <p className="mt-0.5 leading-relaxed text-sky-900">
                {capture_advice.user_prompt_message ||
                  'Photographing the back label helps confirm vintage and producer details.'}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Serving & Drinking Guide */}
      {drinking_guide && (
        <section data-tour="fieldDetail" className="rounded-3xl border border-stone-200/80 bg-white p-5 shadow-xs" aria-labelledby="serving-heading">
          <h2 id="serving-heading" className="text-xs font-bold uppercase tracking-wider text-stone-400">
            Serving &amp; Drinking Guide
          </h2>
          <div className="mt-3 divide-y divide-stone-100 text-sm">
            {/* Serving Temp */}
            <div className="flex items-center justify-between py-3 gap-3">
              <div className="flex items-center gap-2.5 shrink-0">
                <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-sky-50 text-sky-700" aria-hidden="true">
                  <ThermometerIcon className="h-4 w-4" />
                </div>
                <span className="font-medium text-stone-700">Serving Temperature</span>
              </div>
              <span className="font-semibold text-stone-900 text-right">
                {drinking_guide.temperature.display_c}{' '}
                <span className="text-xs font-normal text-stone-500">
                  ({drinking_guide.temperature.display_f})
                </span>
              </span>
            </div>

            {/* Decanting */}
            <div className="py-3">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 shrink-0">
                  <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-amber-50 text-amber-700" aria-hidden="true">
                    <ClockIcon className="h-4 w-4" />
                  </div>
                  <span className="font-medium text-stone-700">Decanting</span>
                </div>
                <span className="font-semibold text-stone-900 text-right">
                  {drinking_guide.decanting.recommended
                    ? `Recommended (${drinking_guide.decanting.duration_minutes ?? 30} min)`
                    : 'Not required'}
                </span>
              </div>
              {drinking_guide.decanting.rationale && (
                <p className="mt-1 pl-9 text-xs text-stone-500 leading-relaxed">
                  {drinking_guide.decanting.rationale}
                </p>
              )}
            </div>

            {/* Drink Window */}
            <div className="py-3">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 shrink-0">
                  <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700" aria-hidden="true">
                    <CalendarIcon className="h-4 w-4" />
                  </div>
                  <span className="font-medium text-stone-700">Drink Window</span>
                </div>
                <div className="flex items-center justify-end gap-1.5">
                  {drinking_guide.drink_window.status &&
                    drinking_guide.drink_window.status !== 'unknown' &&
                    drinking_guide.drink_window.status !== 'ready_to_drink' && (
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold capitalize ${
                          drinking_guide.drink_window.status === 'peak'
                            ? 'bg-emerald-100 text-emerald-900'
                            : drinking_guide.drink_window.status === 'ready'
                              ? 'bg-emerald-50 text-emerald-800'
                              : drinking_guide.drink_window.status === 'young'
                                ? 'bg-sky-50 text-sky-800'
                                : 'bg-amber-50 text-amber-800'
                        }`}
                      >
                        {drinking_guide.drink_window.status === 'past'
                          ? 'Past peak'
                          : drinking_guide.drink_window.status}
                      </span>
                    )}
                  <span className="font-semibold text-emerald-800 text-right">
                    {drinking_guide.drink_window.window_years || 'Ready now'}
                  </span>
                </div>
              </div>
              {drinking_guide.drink_window.rationale && (
                <p className="mt-1 pl-9 text-xs text-stone-500 leading-relaxed">
                  {drinking_guide.drink_window.rationale}
                </p>
              )}
            </div>

            {/* Glassware - Safe layout preventing text overlap */}
            <div className="py-3">
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-center gap-2.5 shrink-0 pt-0.5">
                  <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-rose-50 text-wine" aria-hidden="true">
                    <WineGlassIcon className="h-4 w-4" />
                  </div>
                  <span className="font-medium text-stone-700">Glassware</span>
                </div>
                <div className="min-w-0 flex-1 text-right">
                  <span className="font-semibold text-stone-900 break-words block">
                    {glasswareInfo.primary}
                  </span>
                  {glasswareInfo.detail && (
                    <span className="mt-0.5 block text-xs text-stone-500 leading-relaxed break-words">
                      {glasswareInfo.detail}
                    </span>
                  )}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Flavor & Structure Profile */}
      {tasting_notes && (
        <section
          data-tour={!drinking_guide ? 'fieldDetail' : undefined}
          className="rounded-3xl border border-stone-200/80 bg-white p-5 shadow-xs"
          aria-labelledby="structure-heading"
        >
          <h2 id="structure-heading" className="text-xs font-bold uppercase tracking-wider text-stone-400">
            Flavor &amp; Structure Profile
          </h2>

          <div className="mt-4 space-y-3.5">
            {[
              { label: 'Acidity', val: tasting_notes.structure.acidity },
              ...(tasting_notes.structure.tannin != null
                ? [{ label: 'Tannins', val: tasting_notes.structure.tannin }]
                : []),
              { label: 'Body', val: tasting_notes.structure.body },
              { label: 'Sweetness', val: tasting_notes.structure.sweetness },
            ].map(({ label, val }) => (
              <div
                key={label}
                role="meter"
                aria-label={`${label}: ${val} out of 5`}
                aria-valuenow={val}
                aria-valuemin={1}
                aria-valuemax={5}
                className="flex items-center gap-3 text-xs"
              >
                <span className="w-16 font-medium text-stone-700 shrink-0" aria-hidden="true">{label}</span>
                <div className="flex flex-1 gap-1.5" aria-hidden="true">
                  {[1, 2, 3, 4, 5].map((level) => (
                    <div
                      key={level}
                      className={`h-2 flex-1 rounded-full transition-all ${
                        level <= val ? 'bg-wine' : 'bg-stone-100'
                      }`}
                    />
                  ))}
                </div>
                <span className="w-8 text-right font-semibold text-stone-700" aria-hidden="true">
                  {val}/5
                </span>
              </div>
            ))}
          </div>

          {tasting_notes.narrative && (
            <div className="mt-4 rounded-2xl bg-stone-50 p-3.5 border border-stone-200/70 text-xs leading-relaxed text-stone-700">
              <p className="italic">"{tasting_notes.narrative}"</p>
            </div>
          )}

          {tasting_notes.primary_notes && tasting_notes.primary_notes.length > 0 && (
            <div className="mt-3.5 flex flex-wrap gap-1.5 pt-1" aria-label="Primary tasting descriptors">
              {tasting_notes.primary_notes.map((n, i) => (
                <span
                  key={i}
                  className="rounded-full bg-stone-100 border border-stone-200 px-3 py-1 text-xs font-medium text-stone-700"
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
        <section className="rounded-3xl border border-stone-200/80 bg-white p-5 shadow-xs" aria-labelledby="pairings-heading">
          <h2 id="pairings-heading" className="text-xs font-bold uppercase tracking-wider text-stone-400">
            Food Pairings
          </h2>

          {food_pairings.recommended && food_pairings.recommended.length > 0 && (
            <div className="mt-4 space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-800">
                <ForkKnifeIcon className="h-3.5 w-3.5 text-emerald-600" />
                <h3>Recommended Dishes</h3>
              </div>
              <ul className="space-y-2 text-sm">
                {food_pairings.recommended.map((dp, i) => (
                  <li
                    key={i}
                    className="rounded-2xl bg-emerald-50/60 border border-emerald-100 p-3.5"
                  >
                    <p className="font-semibold text-stone-900">{dp.dish}</p>
                    <p className="mt-0.5 text-xs leading-relaxed text-stone-600">{dp.why_it_works}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {food_pairings.avoid && food_pairings.avoid.length > 0 && (
            <div className="mt-5 space-y-2.5">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-900">
                <AlertTriangleIcon className="h-3.5 w-3.5 text-amber-600" />
                <h3>Dishes to Avoid</h3>
              </div>
              <ul className="space-y-2 text-sm">
                {food_pairings.avoid.map((clash, i) => (
                  <li
                    key={i}
                    className="rounded-2xl bg-rose-50/60 border border-rose-100 p-3.5"
                  >
                    <p className="font-semibold text-stone-900">{clash.dish_category}</p>
                    <p className="mt-0.5 text-xs leading-relaxed text-stone-600">{clash.conflict_reason}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      {/* Explicit Uncertainties */}
      {uncertainties && uncertainties.length > 0 && (
        <section className="rounded-2xl bg-stone-100/90 border border-stone-200 p-4 text-xs text-stone-700" aria-label="Uncertainties">
          <div className="flex items-center gap-1.5 font-semibold text-stone-800">
            <InfoIcon className="h-3.5 w-3.5 text-stone-500" />
            <p>Unconfirmed details:</p>
          </div>
          <ul className="mt-1.5 list-inside list-disc space-y-1 pl-1 text-stone-600">
            {uncertainties.map((u, i) => (
              <li key={i}>{u}</li>
            ))}
          </ul>
        </section>
      )}

      <button
        type="button"
        onClick={() => nav('/')}
        className="flex min-h-12 w-full items-center justify-center gap-2 rounded-2xl border border-stone-200 bg-white px-4 py-3 font-semibold text-stone-800 shadow-xs transition-all hover:bg-stone-50 active:scale-[0.98] focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2"
      >
        <ScanIcon className="h-4 w-4 text-stone-600" />
        <span>Scan another bottle</span>
      </button>
    </div>
  );
}
