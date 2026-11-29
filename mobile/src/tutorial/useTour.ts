import { useEffect, useRef } from 'react';
import { driver, type Driver } from 'driver.js';
import 'driver.js/dist/driver.css';
import { TOURS_BY_SCREEN } from './tutorialContent';
import { useTutorialStore } from '../store/useTutorialStore';

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export function waitForTourTarget(targetId: string, timeoutMs = 1000): Promise<Element | null> {
  return new Promise((resolve) => {
    if (typeof document === 'undefined') {
      resolve(null);
      return;
    }
    const selector = `[data-tour="${targetId}"]`;
    const immediate = document.querySelector(selector);
    if (immediate) {
      resolve(immediate);
      return;
    }

    let settled = false;
    const observer = new MutationObserver(() => {
      const found = document.querySelector(selector);
      if (found) cleanup(found);
    });

    const cleanup = (el: Element | null) => {
      if (settled) return;
      settled = true;
      observer.disconnect();
      clearTimeout(timer);
      resolve(el);
    };

    observer.observe(document.body, { childList: true, subtree: true });
    const timer = setTimeout(() => cleanup(document.querySelector(selector)), timeoutMs);
  });
}

export function useTour(screenId: string, { enabled = true } = {}): void {
  const hydrated = useTutorialStore((s) => s.hydrated);
  const skippedAll = useTutorialStore((s) => s.skippedAll);
  const showsWelcomeCard = useTutorialStore((s) => s.showsWelcomeCard);
  const doneForScreen = useTutorialStore((s) => Boolean(s.done[screenId]));
  const activeScreen = useTutorialStore((s) => s.activeScreen);
  const stepIndex = useTutorialStore((s) => s.stepIndex);
  const generation = useTutorialStore((s) => s.generation);

  const startTourIfNeeded = useTutorialStore((s) => s.startTourIfNeeded);
  const advance = useTutorialStore((s) => s.advance);
  const skip = useTutorialStore((s) => s.skip);
  const setDebugInfo = useTutorialStore((s) => s.setDebugInfo);

  const driverRef = useRef<Driver | null>(null);

  const destroyDriver = () => {
    if (driverRef.current) {
      try {
        driverRef.current.destroy();
      } catch {
        // Ignore teardown race
      }
      driverRef.current = null;
    }
  };

  useEffect(() => {
    if (!enabled || !hydrated || skippedAll || showsWelcomeCard || doneForScreen) return;
    startTourIfNeeded(screenId);
  }, [
    enabled,
    hydrated,
    skippedAll,
    showsWelcomeCard,
    doneForScreen,
    generation,
    screenId,
    startTourIfNeeded,
  ]);

  useEffect(() => {
    if (!enabled || activeScreen !== screenId) {
      destroyDriver();
      return;
    }

    const steps = TOURS_BY_SCREEN[screenId] || [];
    const step = steps[stepIndex];
    if (!step) {
      destroyDriver();
      return;
    }

    let cancelled = false;

    waitForTourTarget(step.target, 1000).then((el) => {
      if (cancelled) return;
      if (!el) {
        setDebugInfo({
          screen: screenId,
          step: stepIndex + 1,
          total: steps.length,
          target: step.target,
          found: false,
        });
        void advance();
        return;
      }

      const reduced = prefersReducedMotion();
      try {
        el.scrollIntoView({
          behavior: reduced ? 'auto' : 'smooth',
          block: 'center',
          inline: 'nearest',
        });
      } catch {
        // jsdom fallback
      }

      setDebugInfo({
        screen: screenId,
        step: stepIndex + 1,
        total: steps.length,
        target: step.target,
        found: true,
      });

      destroyDriver();

      const isLast = stepIndex + 1 >= steps.length;
      const drv = driver({
        animate: !reduced,
        allowClose: false,
        overlayOpacity: 0.62,
        disableActiveInteraction: true,
        stagePadding: 8,
        stageRadius: 14,
        popoverClass: 'winelm-tour-popover',
        showProgress: true,
        progressText: `${stepIndex + 1} of ${steps.length}`,
        showButtons: ['previous', 'next'],
        prevBtnText: 'Skip',
        nextBtnText: isLast ? 'Done' : 'Next',
        doneBtnText: 'Done',
        onPrevClick: () => {
          void skip();
        },
        onNextClick: () => {
          void advance();
        },
        onPopoverRender: (popover) => {
          if (popover.previousButton) {
            popover.previousButton.disabled = false;
            popover.previousButton.classList.remove('driver-popover-btn-disabled');
            popover.previousButton.setAttribute('aria-label', 'Skip tutorial');
            popover.previousButton.setAttribute('data-testid', 'tour-skip');
          }
          if (popover.nextButton) {
            popover.nextButton.setAttribute('aria-label', isLast ? 'Done' : 'Next tip');
            popover.nextButton.setAttribute('data-testid', 'tour-next');
          }
          if (popover.wrapper) {
            popover.wrapper.setAttribute('role', 'dialog');
            popover.wrapper.setAttribute('aria-label', `Tutorial tip ${stepIndex + 1} of ${steps.length}`);
            popover.wrapper.setAttribute('tabindex', '-1');
            popover.wrapper.focus({ preventScroll: true });
          }
        },
      });

      driverRef.current = drv;
      drv.highlight({
        element: el,
        popover: {
          description: step.text,
          side: step.side ?? 'bottom',
          align: 'center',
          showProgress: true,
          progressText: `${stepIndex + 1} of ${steps.length}`,
          showButtons: ['previous', 'next'],
          prevBtnText: 'Skip',
          nextBtnText: isLast ? 'Done' : 'Next',
          onPrevClick: () => {
            void skip();
          },
          onNextClick: () => {
            void advance();
          },
          onPopoverRender: (popover) => {
            if (popover.previousButton) {
              popover.previousButton.disabled = false;
              popover.previousButton.classList.remove('driver-popover-btn-disabled');
              popover.previousButton.setAttribute('aria-label', 'Skip tutorial');
              popover.previousButton.setAttribute('data-testid', 'tour-skip');
            }
            if (popover.nextButton) {
              popover.nextButton.setAttribute('aria-label', isLast ? 'Done' : 'Next tip');
              popover.nextButton.setAttribute('data-testid', 'tour-next');
            }
            if (popover.wrapper) {
              popover.wrapper.setAttribute('role', 'dialog');
              popover.wrapper.setAttribute('aria-label', `Tutorial tip ${stepIndex + 1} of ${steps.length}`);
              popover.wrapper.setAttribute('tabindex', '-1');
              popover.wrapper.focus({ preventScroll: true });
            }
          },
        },
      });
    });

    return () => {
      cancelled = true;
      destroyDriver();
    };
  }, [enabled, activeScreen, screenId, stepIndex, advance, skip, setDebugInfo]);
}
