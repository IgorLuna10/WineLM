import { useTutorialStore } from '../store/useTutorialStore';

export default function TutorialDebugBadge() {
  const debugEnabled = useTutorialStore((s) => s.debugEnabled);
  const debugInfo = useTutorialStore((s) => s.debugInfo);

  if (!debugEnabled || !debugInfo) return null;

  return (
    <div
      data-testid="tutorial-debug-badge"
      className="fixed left-3 z-[1000001] pointer-events-none px-2.5 py-1 rounded-full bg-black/80 text-white text-[11px] font-mono"
      style={{ top: 'calc(env(safe-area-inset-top, 0px) + 8px)' }}
    >
      {debugInfo.screen} · {debugInfo.step}/{debugInfo.total} · {debugInfo.target} ·{' '}
      {debugInfo.found ? 'found' : 'missing'}
    </div>
  );
}
