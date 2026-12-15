import { useEffect, useState } from 'react';

const LEVEL_WORDS = ['very low', 'low', 'medium', 'high', 'very high'];

export function describeStructureScore(label: string, val: number): string {
  const idx = Math.max(0, Math.min(4, Math.round(val) - 1));
  const word = LEVEL_WORDS[idx];
  switch (label.toLowerCase()) {
    case 'acidity':
      return `${val}/5 (${word}) — ${val >= 4 ? 'crisp, mouth-watering freshness that lifts rich food' : val <= 2 ? 'soft, rounded freshness' : 'balanced, versatile freshness'}.`;
    case 'tannins':
      return `${val}/5 (${word}) — ${val >= 4 ? 'firm, structured grip ideal for decanting and protein' : val <= 2 ? 'silky, supple texture with minimal grip' : 'smooth, medium-grained grip'}.`;
    case 'body':
      return `${val}/5 (${word}) — ${val >= 4 ? 'rich, full-bodied weight on the palate' : val <= 2 ? 'delicate, light-bodied feel' : 'medium-bodied weight and balance'}.`;
    case 'sweetness':
      return `${val}/5 (${val === 1 ? 'bone dry' : val === 2 ? 'dry' : val === 3 ? 'off-dry' : val === 4 ? 'medium-sweet' : 'sweet'}) — residual sugar level on the finish.`;
    default:
      return `${label} ${val} of 5 (${word}).`;
  }
}

interface RingProps {
  label: string;
  val: number;
  max?: number;
  accent?: string;
  staggerMs?: number;
  selected?: boolean;
  onSelect?: () => void;
}

export default function Ring({
  label,
  val,
  max = 5,
  accent = '#E8557B',
  staggerMs = 0,
  selected = false,
  onSelect,
}: RingProps) {
  const clamped = Math.max(0, Math.min(max, val));
  const [animatedVal, setAnimatedVal] = useState(0);

  useEffect(() => {
    const t = setTimeout(() => setAnimatedVal(clamped), 40 + staggerMs);
    return () => clearTimeout(t);
  }, [clamped, staggerMs]);

  const r = 24;
  const circumference = 2 * Math.PI * r;
  const dashOffset = circumference * (1 - animatedVal / max);
  const word = LEVEL_WORDS[Math.max(0, Math.min(4, Math.round(val) - 1))];

  const content = (
    <>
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
            stroke={accent}
            strokeWidth="5"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            style={{
              transition: 'stroke-dashoffset 700ms cubic-bezier(0.22, 1, 0.36, 1)',
              filter: `drop-shadow(0 0 6px ${accent}77)`,
            }}
          />
        </svg>
        <div className="absolute inset-0 flex items-baseline justify-center pt-[18px]">
          <span className="text-sm font-bold tabular-nums text-[#F6EFEA] leading-none">{val}</span>
          <span className="text-[10px] font-medium tabular-nums text-[#7C6B71] leading-none">/{max}</span>
        </div>
      </div>
      <span className="mt-2 text-[11px] font-semibold text-[#B9A9AD] tracking-tight text-center">
        {label}
      </span>
    </>
  );

  const sharedClasses = `flex flex-col items-center rounded-2xl border py-3 px-1.5 transition-all ${
    selected
      ? 'bg-surface-2 border-white/25 scale-[1.02]'
      : 'bg-surface-2/85 border-white/8 hover:border-white/15'
  }`;

  if (onSelect) {
    return (
      <button
        type="button"
        role="meter"
        aria-label={`${label}: ${val} out of ${max}`}
        aria-valuetext={`${label} ${val} of ${max}, ${word}`}
        aria-valuenow={val}
        aria-valuemin={1}
        aria-valuemax={max}
        onClick={onSelect}
        className={`${sharedClasses} focus-visible:ring-2 focus-visible:ring-wine`}
      >
        {content}
      </button>
    );
  }

  return (
    <div
      role="meter"
      aria-label={`${label}: ${val} out of ${max}`}
      aria-valuetext={`${label} ${val} of ${max}, ${word}`}
      aria-valuenow={val}
      aria-valuemin={1}
      aria-valuemax={max}
      className={sharedClasses}
    >
      {content}
    </div>
  );
}
