import { AlertTriangleIcon } from './Icons';

export default function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex items-start justify-between gap-3 rounded-2xl border border-rose-500/30 bg-rose-950/50 p-4 text-sm text-rose-100 shadow-lg"
    >
      <div className="flex items-start gap-2.5 min-w-0 flex-1">
        <AlertTriangleIcon className="h-5 w-5 text-rose-400 shrink-0 mt-0.5" />
        <span className="leading-snug">{message}</span>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="min-h-10 shrink-0 rounded-lg px-2.5 py-1 text-xs font-bold text-rose-200 underline underline-offset-2 hover:bg-rose-500/20 transition-colors"
        >
          Try again
        </button>
      )}
    </div>
  );
}
