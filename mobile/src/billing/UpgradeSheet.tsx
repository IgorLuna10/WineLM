export interface UpgradeSheetInfo {
  source: string;
  title: string;
  body: string;
  resetsAt?: string | null;
}

interface UpgradeSheetProps {
  info: UpgradeSheetInfo | null;
  onClose: () => void;
  onUpgrade: (source: string) => void;
}

function formatResetDate(iso?: string | null): string | null {
  if (!iso) return null;
  try {
    return new Date(iso).toLocaleDateString(undefined, { month: 'long', day: 'numeric' });
  } catch {
    return null;
  }
}

export default function UpgradeSheet({ info, onClose, onUpgrade }: UpgradeSheetProps) {
  if (!info) return null;
  const resetText = formatResetDate(info.resetsAt);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="upgrade-sheet-title"
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/75 backdrop-blur-md p-4"
    >
      <div className="w-full max-w-md rounded-[28px] bg-surface border border-white/12 p-6 shadow-2xl space-y-5">
        <div className="space-y-1.5">
          <span className="inline-flex rounded-full bg-amber-500/15 border border-amber-400/30 px-2.5 py-0.5 text-[11px] font-semibold text-amber-200">
            WineLM Plus
          </span>
          <h2 id="upgrade-sheet-title" className="text-xl font-serif font-semibold text-white">
            {info.title}
          </h2>
          <p className="text-sm text-zinc-300 leading-relaxed">
            {resetText ? `${info.body} Resets on ${resetText}.` : info.body}
          </p>
        </div>

        <div className="space-y-2.5">
          <button
            type="button"
            onClick={() => {
              const src = info.source;
              onClose();
              onUpgrade(src);
            }}
            className="flex min-h-12 w-full items-center justify-center rounded-2xl bg-wine px-4 py-3 text-sm font-semibold text-white shadow-[0_8px_24px_rgba(225,29,72,0.4)] hover:bg-wine-dark active:scale-[0.98]"
          >
            Try Plus free for 7 days
          </button>
          <button
            type="button"
            onClick={onClose}
            className="flex min-h-11 w-full items-center justify-center rounded-2xl border border-white/12 bg-surface-2 px-4 py-2.5 text-xs font-semibold text-zinc-300 hover:bg-white/10"
          >
            Maybe later
          </button>
        </div>
      </div>
    </div>
  );
}
