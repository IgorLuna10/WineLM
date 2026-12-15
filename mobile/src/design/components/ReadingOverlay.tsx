import { useEffect, useState } from 'react';
import { hapticTap } from '../../lib/haptics';

const STAGES = [
  'Reading the label',
  'Matching wine catalog',
  'Checking grapes & region',
  'Writing your fact sheet',
];

interface ReadingOverlayProps {
  visible: boolean;
  onCancel?: () => void;
}

/**
 * Staged 4-step scan reading progress overlay (F17 v1.0, §8.5).
 */
export default function ReadingOverlay({ visible, onCancel }: ReadingOverlayProps) {
  const [step, setStep] = useState(0);

  useEffect(() => {
    if (!visible) {
      setStep(0);
      return;
    }
    setStep(0);
    const timers = [
      setTimeout(() => {
        setStep(1);
        void hapticTap();
      }, 1200),
      setTimeout(() => {
        setStep(2);
        void hapticTap();
      }, 2800),
      setTimeout(() => {
        setStep(3);
        void hapticTap();
      }, 4500),
    ];
    return () => timers.forEach(clearTimeout);
  }, [visible]);

  if (!visible) return null;

  const progress = Math.min(92, Math.round(((step + 1) / STAGES.length) * 88));
  const r = 34;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - progress / 100);

  return (
    <div
      role="status"
      aria-live="polite"
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#0D090C]/90 backdrop-blur-lg p-6"
    >
      <div className="w-full max-w-sm rounded-[30px] bg-surface border border-white/12 p-6 shadow-2xl space-y-6 text-center">
        <div className="relative mx-auto h-24 w-24 flex items-center justify-center" aria-hidden="true">
          <svg className="h-24 w-24 -rotate-90" viewBox="0 0 80 80">
            <circle cx="40" cy="40" r={r} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="6" />
            <circle
              cx="40"
              cy="40"
              r={r}
              fill="none"
              stroke="#E8557B"
              strokeWidth="6"
              strokeLinecap="round"
              strokeDasharray={circ}
              strokeDashoffset={offset}
              style={{ transition: 'stroke-dashoffset 600ms ease-out' }}
            />
          </svg>
          <span className="absolute text-base font-bold tabular-nums text-[#F6EFEA]">{progress}%</span>
        </div>

        <div>
          <h2 className="text-xl font-serif font-semibold text-[#F6EFEA]">Reading your bottle</h2>
          <p className="mt-1 text-xs text-[#B9A9AD]">Verifying every fact against our wine knowledge base</p>
        </div>

        <ul className="space-y-2 text-left">
          {STAGES.map((label, idx) => {
            const done = idx < step;
            const active = idx === step;
            return (
              <li
                key={label}
                className={`flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-xs border transition-all ${
                  active
                    ? 'bg-wine-soft border-wine/40 text-[#F6EFEA] font-semibold'
                    : done
                      ? 'bg-[#41D6A0]/10 border-[#41D6A0]/25 text-[#41D6A0] font-medium'
                      : 'bg-surface-2/60 border-white/6 text-[#7C6B71]'
                }`}
              >
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold">
                  {done ? '✓' : active ? '●' : '○'}
                </span>
                <span>{label}</span>
              </li>
            );
          })}
        </ul>

        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            className="text-xs font-semibold text-[#B9A9AD] hover:text-white underline underline-offset-2 pt-1"
          >
            Cancel
          </button>
        )}
      </div>
    </div>
  );
}
