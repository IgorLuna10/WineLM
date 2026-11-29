export interface TutorialStep {
  target: string;
  text: string;
  side?: 'top' | 'bottom' | 'left' | 'right';
}

export const TUTORIAL_TEXT = {
  welcomeTitle: 'Welcome to WineLM',
  welcomeBody: 'Snap a bottle, get its fact sheet. Every fact says how sure WineLM is.',
  showMe: 'Show me',
  skipAllTips: 'Skip all tips',
  replayTutorial: 'Replay tutorial',
  next: 'Next',
  done: 'Done',
  skip: 'Skip',
};

// Note: WineLM mobile does not currently include a barcode scanner, an eAmbrosia confidence
// legend, inline field editing, or offline history search — those steps are omitted per §3.1.
export const TOURS_BY_SCREEN: Record<string, TutorialStep[]> = {
  scan: [
    {
      target: 'frontLabel',
      text: 'Photograph the front label straight on, filling the frame.',
      side: 'bottom',
    },
    {
      target: 'backLabel',
      text: 'Then the back label. It usually names the producer and the appellation.',
      side: 'bottom',
    },
    {
      target: 'identifyButton',
      text: 'Tap Identify this wine to read the bottle and build your tasting sheet.',
      side: 'top',
    },
    {
      target: 'historyTab',
      text: 'All your past bottle scans are saved here in History.',
      side: 'top',
    },
    {
      target: 'cellarTab',
      text: 'Keep track of bottles you own in your Cellar.',
      side: 'top',
    },
  ],
  result: [
    {
      target: 'confidenceBadge',
      text: 'Each fact shows how sure WineLM is.',
      side: 'bottom',
    },
    {
      target: 'fieldDetail',
      text: 'Review serving advice, flavor structure, food pairings, and any unconfirmed details below.',
      side: 'bottom',
    },
  ],
};

export const ALL_TOUR_SCREENS = Object.keys(TOURS_BY_SCREEN);
