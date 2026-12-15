import type { FinalResponse } from '../../api/client';

interface TraceabilitySheetProps {
  isOpen: boolean;
  onClose: () => void;
  entries: NonNullable<FinalResponse['traceability_log']>;
  tierExplanation?: string;
}

const SOURCE_LABELS: Record<string, { label: string; cls: string }> = {
  extracted_label_text: {
    label: 'Label text',
    cls: 'bg-[#41D6A0]/15 text-[#41D6A0] border-[#41D6A0]/30',
  },
  retrieved_knowledge_base: {
    label: 'Knowledge base',
    cls: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  },
  style_rule: {
    label: 'Style rule',
    cls: 'bg-[#F5B94A]/15 text-[#F5B94A] border-[#F5B94A]/30',
  },
};

export default function TraceabilitySheet({
  isOpen,
  onClose,
  entries,
  tierExplanation,
}: TraceabilitySheetProps) {
  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="traceability-title"
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/75 backdrop-blur-md p-4"
    >
      <div className="w-full max-w-md rounded-[30px] bg-surface border border-white/12 p-6 shadow-2xl max-h-[86dvh] overflow-y-auto space-y-4">
        <div className="flex items-start justify-between gap-3 pb-3 border-b border-white/10">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#F2DDAA]">
              Honest Sommelier Audit
            </span>
            <h2 id="traceability-title" className="mt-0.5 text-xl font-serif font-semibold text-[#F6EFEA]">
              How we know
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close traceability log"
            className="flex h-9 w-9 items-center justify-center rounded-full bg-white/10 text-[#B9A9AD] hover:text-white"
          >
            ✕
          </button>
        </div>

        {tierExplanation && (
          <p className="rounded-2xl bg-surface-2 border border-white/8 p-3.5 text-xs text-[#B9A9AD] leading-relaxed">
            {tierExplanation}
          </p>
        )}

        {entries.length === 0 ? (
          <p className="text-xs text-[#B9A9AD] text-center py-6">
            No individual traceability claims were recorded for this scan.
          </p>
        ) : (
          <ul className="space-y-2.5">
            {entries.map((entry, idx) => {
              const meta = SOURCE_LABELS[entry.source_tier] ?? {
                label: entry.source_tier,
                cls: 'bg-white/10 text-zinc-200 border-white/15',
              };
              return (
                <li
                  key={idx}
                  className="rounded-2xl bg-surface-2 border border-white/8 p-3.5 space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-[#F6EFEA]">{entry.claim}</p>
                    <span
                      className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${meta.cls}`}
                    >
                      {meta.label}
                    </span>
                  </div>
                  <p className="text-xs text-[#B9A9AD] leading-relaxed">{entry.evidence}</p>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}
