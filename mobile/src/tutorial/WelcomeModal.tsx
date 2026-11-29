import { useEffect, useRef } from 'react';
import { TUTORIAL_TEXT } from './tutorialContent';
import { useTutorialStore } from '../store/useTutorialStore';
import { LogoMark } from '../components/Logo';

export default function WelcomeModal() {
  const showsWelcomeCard = useTutorialStore((s) => s.showsWelcomeCard);
  const acceptWelcome = useTutorialStore((s) => s.acceptWelcome);
  const skipAllTips = useTutorialStore((s) => s.skipAllTips);
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (showsWelcomeCard) {
      headingRef.current?.focus({ preventScroll: true });
    }
  }, [showsWelcomeCard]);

  if (!showsWelcomeCard) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="winelm-welcome-title"
      className="fixed inset-0 z-[10050] flex items-center justify-center bg-black/60 backdrop-blur-sm p-6"
    >
      <div className="w-full max-w-[360px] rounded-3xl bg-white border border-stone-200 p-6 shadow-2xl space-y-4 text-left">
        <div className="flex items-center gap-3">
          <LogoMark size={32} variant="burgundy" />
          <h2
            id="winelm-welcome-title"
            ref={headingRef}
            tabIndex={-1}
            className="text-xl font-serif font-semibold text-stone-900 focus:outline-none"
          >
            {TUTORIAL_TEXT.welcomeTitle}
          </h2>
        </div>

        <p className="text-sm text-stone-600 leading-relaxed">
          {TUTORIAL_TEXT.welcomeBody}
        </p>

        <div className="flex items-center justify-between gap-3 pt-1">
          <button
            type="button"
            onClick={() => void skipAllTips()}
            data-testid="welcome-skip-all"
            className="px-4 py-2.5 rounded-xl border border-stone-200 bg-stone-100 text-sm font-semibold text-stone-700 hover:bg-stone-200"
          >
            {TUTORIAL_TEXT.skipAllTips}
          </button>
          <button
            type="button"
            onClick={() => void acceptWelcome()}
            data-testid="welcome-show-me"
            className="px-5 py-2.5 rounded-xl bg-wine text-sm font-semibold text-white shadow-xs hover:bg-wine-dark"
          >
            {TUTORIAL_TEXT.showMe}
          </button>
        </div>
      </div>
    </div>
  );
}
