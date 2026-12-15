interface DrinkWindowArcProps {
  status?: string | null;
  drinkFromYear?: number | null;
  peakYear?: number | null;
  drinkToYear?: number | null;
  windowYears?: string | null;
  vintage?: number | null;
}

const PHASES = [
  { key: 'young', label: 'Young', color: '#60A5FA' },
  { key: 'ready', label: 'Ready', color: '#41D6A0' },
  { key: 'peak', label: 'Peak', color: '#F2DDAA' },
  { key: 'past', label: 'Past', color: '#F5B94A' },
] as const;

function computeMarkerPercent(
  status: string,
  drinkFrom?: number | null,
  peak?: number | null,
  drinkTo?: number | null
): number {
  const nowYear = new Date().getFullYear();
  if (drinkFrom && drinkTo && drinkTo > drinkFrom) {
    const span = drinkTo - drinkFrom;
    const startYear = drinkFrom - Math.max(1, Math.round(span * 0.35));
    const endYear = drinkTo + Math.max(1, Math.round(span * 0.35));
    const ratio = (nowYear - startYear) / Math.max(1, endYear - startYear);
    return Math.max(6, Math.min(94, Math.round(ratio * 100)));
  }
  switch (status) {
    case 'young':
      return 14;
    case 'ready':
      return 42;
    case 'peak':
      return 66;
    case 'past':
      return 88;
    default:
      return peak && nowYear >= peak ? 65 : 48;
  }
}

export default function DrinkWindowArc({
  status,
  drinkFromYear,
  peakYear,
  drinkToYear,
  windowYears,
  vintage,
}: DrinkWindowArcProps) {
  const normalized = (status || 'unknown').toLowerCase();
  const isNonVintage = !vintage && !drinkFromYear && !drinkToYear;

  if (isNonVintage) {
    return (
      <div className="rounded-2xl bg-surface-2/90 border border-white/8 px-4 py-3 flex items-center justify-between">
        <span className="text-xs font-semibold text-[#B9A9AD]">Non-vintage release</span>
        <span className="rounded-full bg-[#41D6A0]/15 border border-[#41D6A0]/30 px-2.5 py-0.5 text-xs font-semibold text-[#41D6A0]">
          Drink now
        </span>
      </div>
    );
  }

  const pct = computeMarkerPercent(normalized, drinkFromYear, peakYear, drinkToYear);
  const nowYear = new Date().getFullYear();

  return (
    <div
      className="rounded-2xl bg-surface-2/90 border border-white/8 p-4 space-y-2.5"
      aria-label={`Drink window timeline: ${windowYears || normalized}`}
    >
      <div className="flex items-center justify-between text-[11px]">
        <span className="font-semibold uppercase tracking-[0.12em] text-[#7C6B71]">
          Maturity Timeline
        </span>
        <span className="font-semibold tabular-nums text-[#F2DDAA]">
          Now ({nowYear})
        </span>
      </div>

      {/* Segmented maturity track + glowing Now marker */}
      <div className="relative pt-2 pb-1">
        <div className="grid grid-cols-4 gap-1 h-2 rounded-full overflow-hidden">
          {PHASES.map((p) => {
            const active = normalized === p.key || (normalized === 'ready_to_drink' && p.key === 'ready');
            return (
              <div
                key={p.key}
                className="h-full rounded-full transition-opacity"
                style={{
                  backgroundColor: p.color,
                  opacity: active ? 0.95 : 0.25,
                }}
              />
            );
          })}
        </div>
        <div
          className="absolute top-0.5 -translate-x-1/2 flex flex-col items-center pointer-events-none"
          style={{ left: `${pct}%` }}
          aria-hidden="true"
        >
          <span className="h-3.5 w-3.5 rounded-full bg-[#F6EFEA] border-2 border-[#0D090C] shadow-[0_0_12px_rgba(242,221,170,0.9)]" />
        </div>
      </div>

      {/* Phase labels & key years */}
      <div className="grid grid-cols-4 text-[10px] font-semibold">
        {PHASES.map((p) => {
          const active = normalized === p.key || (normalized === 'ready_to_drink' && p.key === 'ready');
          return (
            <span
              key={p.key}
              className={`text-center ${active ? 'text-[#F6EFEA]' : 'text-[#7C6B71]'}`}
            >
              {p.label}
            </span>
          );
        })}
      </div>

      {(drinkFromYear || peakYear || drinkToYear) && (
        <div className="flex items-center justify-between pt-1 border-t border-white/6 text-[11px] tabular-nums text-[#B9A9AD]">
          <span>From {drinkFromYear ?? '—'}</span>
          {peakYear && <span className="text-[#F2DDAA] font-semibold">Peak ~{peakYear}</span>}
          <span>Until {drinkToYear ?? '—'}</span>
        </div>
      )}
    </div>
  );
}
