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
      className="flex items-start justify-between gap-3 rounded-2xl border border-red-200/80 bg-red-50/90 p-4 text-sm text-red-900 shadow-sm"
    >
      <div className="flex items-start gap-2.5 min-w-0 flex-1">
        <AlertTriangleIcon className="h-5 w-5 text-red-600 shrink-0 mt-0.5" />
        <span className="leading-snug">{message}</span>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="min-h-10 shrink-0 rounded-lg px-2.5 py-1 text-xs font-bold text-red-900 underline underline-offset-2 hover:bg-red-100/60 transition-colors"
        >
          Try again
        </button>
      )}
    </div>
  );
}
