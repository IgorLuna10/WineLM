interface QuotaPillProps {
  plan: 'guest' | 'free' | 'plus';
  used?: number;
  limit?: number;
  remaining?: number;
  onTap: () => void;
}

export default function QuotaPill({
  plan,
  used = 0,
  limit = 0,
  remaining,
  onTap,
}: QuotaPillProps) {
  if (plan === 'plus') {
    return (
      <button
        type="button"
        onClick={onTap}
        className="inline-flex items-center gap-1.5 rounded-full bg-amber-500/12 border border-amber-400/30 px-3 py-1 text-[11px] font-semibold text-amber-200 transition-colors hover:bg-amber-500/20"
      >
        <span className="h-1.5 w-1.5 rounded-full bg-amber-300" aria-hidden="true" />
        <span>WineLM Plus</span>
      </button>
    );
  }

  const effectiveLimit = limit > 0 ? limit : plan === 'guest' ? 3 : 10;
  const left = remaining !== undefined ? Math.max(0, remaining) : Math.max(0, effectiveLimit - used);
  const low = left <= Math.max(1, Math.floor(effectiveLimit * 0.2));

  const label =
    plan === 'guest'
      ? `${left} free ${left === 1 ? 'scan' : 'scans'} left. Sign in for 10 every month.`
      : `${left} of ${effectiveLimit} scans left`;

  return (
    <button
      type="button"
      data-tour="quotaPill"
      onClick={onTap}
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors ${
        low
          ? 'bg-amber-500/15 border-amber-500/35 text-amber-200 hover:bg-amber-500/20'
          : 'bg-surface border-white/10 text-zinc-300 hover:bg-surface-2'
      }`}
    >
      <span
        className={`h-1.5 w-1.5 shrink-0 rounded-full ${low ? 'bg-amber-400' : 'bg-wine-light'}`}
        aria-hidden="true"
      />
      <span className="truncate">{label}</span>
    </button>
  );
}
