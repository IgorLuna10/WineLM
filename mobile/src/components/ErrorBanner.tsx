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
      className="flex items-center justify-between gap-3 rounded-xl bg-red-50 p-4 text-sm text-red-800"
    >
      <span className="flex-1">{message}</span>
      {onRetry && (
        <button
          onClick={onRetry}
          className="min-h-11 shrink-0 font-semibold underline"
        >
          Try again
        </button>
      )}
    </div>
  );
}
