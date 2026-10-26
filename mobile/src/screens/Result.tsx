import { useState } from 'react';
import { useLocation, Navigate, useNavigate } from 'react-router-dom';
import { addCellarBottle, type FinalResponse } from '../api/client';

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
        canonical_producer: summary.headline || 'Unknown Producer',
        canonical_wine_name: summary.headline || 'Unknown Wine',
        vintage: summary.vintage ?? undefined,
        appellation: summary.appellation ?? undefined,
        wine_type: summary.wine_type ?? undefined,
        bottle_count: 1,
        drink_window: drinking_guide?.drink_window?.window_years ?? undefined,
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
          <span className="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
            Exact Wine Matched
          </span>
        );
      case 'identified_style':
        return (
          <span className="inline-flex items-center rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
            Appellation &amp; Style Matched
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center rounded-full bg-stone-100 px-2.5 py-0.5 text-xs font-semibold text-stone-600">
            Unidentified Label
          </span>
        );
    }
  };

  if (isUnidentified) {
    return (
      <div className="space-y-6 py-8">
        <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm">
          <div className="text-3xl">🔍</div>
          <h1 className="mt-3 text-xl font-bold text-stone-900">Bottle not recognized</h1>
          <p className="mt-2 text-sm leading-relaxed text-stone-600">
            We couldn't clearly identify this bottle from the image. Try taking a photo of the front label straight on, in good light with no glare.
          </p>
          {capture_advice?.user_prompt_message && (
            <p className="mt-3 rounded-xl bg-blue-50 p-3 text-xs text-blue-900">
              💡 {capture_advice.user_prompt_message}
            </p>
          )}
          <button
            type="button"
            onClick={() => nav('/')}
            className="mt-6 min-h-12 w-full rounded-xl bg-wine px-4 py-3 font-semibold text-white shadow-sm"
          >
            Take another photo
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-5 py-4">
      {/* Header card */}
      <div className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between gap-3">
          {tierBadge()}
          <button
            type="button"
            onClick={handleSaveToCellar}
            disabled={saving || saved}
            aria-label={saved ? 'Saved to cellar' : 'Save bottle to cellar'}
            className={`min-h-11 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
              saved
                ? 'bg-emerald-50 text-emerald-800'
                : 'bg-stone-100 text-stone-700 active:bg-stone-200'
            }`}
          >
            {saved ? '✓ In Cellar' : saving ? 'Saving…' : '+ Add to Cellar'}
          </button>
        </div>

        <h1 className="mt-3 text-xl font-bold tracking-tight text-stone-900">
          {summary.headline}
        </h1>

        <div className="mt-1 flex flex-wrap gap-2 text-sm text-stone-500">
          {summary.vintage && <span>Vintage {summary.vintage}</span>}
          {summary.vintage && summary.appellation && <span>•</span>}
          {summary.appellation && <span>{summary.appellation}</span>}
          {summary.country && <span>• {summary.country}</span>}
        </div>

        {summary.grapes && summary.grapes.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {summary.grapes.map((g, i) => (
              <span
                key={i}
                className="rounded-lg bg-stone-100 px-2 py-0.5 text-xs font-medium text-stone-700"
              >
                {g}
              </span>
            ))}
          </div>
        )}

        {saveError && (
          <p className="mt-2 text-xs text-red-600">{saveError}</p>
        )}
      </div>

      {/* Capture advice banner if back label recommended */}
      {capture_advice?.needs_second_photo && (
        <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 text-xs text-blue-900">
          <p className="font-semibold">Tip to improve accuracy:</p>
          <p className="mt-0.5">
            {capture_advice.user_prompt_message ||
              'Photographing the back label helps confirm vintage and producer details.'}
          </p>
        </div>
      )}

      {/* Serving & Drinking Guide */}
      {drinking_guide && (
        <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wider text-stone-500">
            Serving &amp; Drinking Guide
          </h2>
          <div className="mt-3 divide-y divide-stone-100 text-sm">
            <div className="flex items-center justify-between py-2.5">
              <span className="text-stone-500">Serving Temperature</span>
              <span className="font-semibold text-stone-900">
                {drinking_guide.temperature.display_c} ({drinking_guide.temperature.display_f})
              </span>
            </div>
            <div className="flex items-center justify-between py-2.5">
              <span className="text-stone-500">Decanting</span>
              <span className="font-semibold text-stone-900">
                {drinking_guide.decanting.recommended
                  ? `Recommended (${drinking_guide.decanting.duration_minutes ?? 30} min)`
                  : 'Not required'}
              </span>
            </div>
            <div className="flex items-center justify-between py-2.5">
              <span className="text-stone-500">Drink Window</span>
              <span className="font-semibold text-emerald-800">
                {drinking_guide.drink_window.window_years || 'Ready now'}
              </span>
            </div>
            <div className="flex items-center justify-between py-2.5">
              <span className="text-stone-500">Glassware</span>
              <span className="font-semibold text-stone-900">
                {drinking_guide.glass_type || 'Standard Wine Glass'}
              </span>
            </div>
          </div>
        </section>
      )}

      {/* Grounded Tasting Notes */}
      {tasting_notes && (
        <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wider text-stone-500">
            Flavor &amp; Structure Profile
          </h2>

          <div className="mt-4 space-y-3">
            {[
              { label: 'Acidity', val: tasting_notes.structure.acidity },
              ...(tasting_notes.structure.tannin != null
                ? [{ label: 'Tannins', val: tasting_notes.structure.tannin }]
                : []),
              { label: 'Body', val: tasting_notes.structure.body },
              { label: 'Sweetness', val: tasting_notes.structure.sweetness },
            ].map(({ label, val }) => (
              <div key={label} className="flex items-center gap-3 text-xs">
                <span className="w-16 text-stone-500">{label}</span>
                <div className="flex flex-1 gap-1">
                  {[1, 2, 3, 4, 5].map((level) => (
                    <div
                      key={level}
                      className={`h-2 flex-1 rounded-full ${
                        level <= val ? 'bg-wine' : 'bg-stone-200'
                      }`}
                    />
                  ))}
                </div>
                <span className="w-6 text-right font-medium text-stone-600">
                  {val}/5
                </span>
              </div>
            ))}
          </div>

          {tasting_notes.narrative && (
            <p className="mt-4 text-sm leading-relaxed text-stone-700">
              {tasting_notes.narrative}
            </p>
          )}

          {tasting_notes.primary_notes && tasting_notes.primary_notes.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5 pt-1">
              {tasting_notes.primary_notes.map((n, i) => (
                <span
                  key={i}
                  className="rounded-full bg-stone-100 px-2.5 py-0.5 text-xs text-stone-700"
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
        <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold uppercase tracking-wider text-stone-500">
            Food Pairings
          </h2>

          {food_pairings.recommended && food_pairings.recommended.length > 0 && (
            <div className="mt-3 space-y-2">
              <h3 className="text-xs font-semibold text-emerald-800">Recommended Dishes</h3>
              <ul className="space-y-2 text-sm">
                {food_pairings.recommended.map((dp, i) => (
                  <li key={i} className="rounded-xl bg-stone-50 p-3">
                    <p className="font-semibold text-stone-900">{dp.dish}</p>
                    <p className="mt-0.5 text-xs text-stone-600">{dp.why_it_works}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {food_pairings.avoid && food_pairings.avoid.length > 0 && (
            <div className="mt-4 space-y-2">
              <h3 className="text-xs font-semibold text-red-800">Dishes to Avoid</h3>
              <ul className="space-y-2 text-sm">
                {food_pairings.avoid.map((clash, i) => (
                  <li key={i} className="rounded-xl bg-red-50/60 p-3">
                    <p className="font-semibold text-stone-900">{clash.dish_category}</p>
                    <p className="mt-0.5 text-xs text-stone-600">{clash.conflict_reason}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}

      {/* Explicit Uncertainties */}
      {uncertainties && uncertainties.length > 0 && (
        <section className="rounded-xl bg-stone-100 p-4 text-xs text-stone-600">
          <p className="font-semibold text-stone-700">Unconfirmed details:</p>
          <ul className="mt-1 list-inside list-disc space-y-0.5">
            {uncertainties.map((u, i) => (
              <li key={i}>{u}</li>
            ))}
          </ul>
        </section>
      )}

      <button
        type="button"
        onClick={() => nav('/')}
        className="min-h-12 w-full rounded-xl border border-stone-300 bg-white px-4 py-3 font-semibold text-stone-800 shadow-sm active:bg-stone-50"
      >
        Scan another bottle
      </button>
    </div>
  );
}
