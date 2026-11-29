import { create } from 'zustand';
import { Preferences } from '@capacitor/preferences';
import { ALL_TOUR_SCREENS, TOURS_BY_SCREEN } from '../tutorial/tutorialContent';

export const TOUR_VERSION = 'v1';
export const SKIPPED_ALL_KEY = 'tutorial.skippedAll';
export const WELCOME_DONE_KEY = `tour.welcome.${TOUR_VERSION}.done`;

export function screenDoneKey(screenId: string): string {
  return `tour.${screenId}.${TOUR_VERSION}.done`;
}

export interface TutorialKVStore {
  get: (key: string) => Promise<string | null>;
  set: (key: string, value: string) => Promise<void>;
  remove: (key: string) => Promise<void>;
}

let storageImpl: TutorialKVStore = {
  get: async (key) => {
    const { value } = await Preferences.get({ key });
    return value;
  },
  set: async (key, value) => {
    await Preferences.set({ key, value: String(value) });
  },
  remove: async (key) => {
    await Preferences.remove({ key });
  },
};

export function setTutorialStorageForTests(custom: TutorialKVStore): void {
  storageImpl = custom;
}

export function createMemoryTutorialStorage(): TutorialKVStore {
  const map = new Map<string, string>();
  return {
    get: async (key) => (map.has(key) ? map.get(key)! : null),
    set: async (key, value) => {
      map.set(key, String(value));
    },
    remove: async (key) => {
      map.delete(key);
    },
  };
}

function getQueryFlags() {
  if (typeof window === 'undefined') {
    return { debug: false, reset: false, disable: false };
  }
  const params = new URLSearchParams(window.location.search);
  return {
    debug: params.has('tutorialDebug') && params.get('tutorialDebug') !== '0',
    reset: params.has('resetTutorial') && params.get('resetTutorial') !== '0',
    disable: params.has('disableTutorial') && params.get('disableTutorial') !== '0',
  };
}

let onReplayNavigateHome: (() => void) | null = null;
export function registerReplayNavigateHome(fn: (() => void) | null): void {
  onReplayNavigateHome = fn;
}

export interface TutorialDebugInfo {
  screen: string;
  step: number;
  total: number;
  target: string;
  found: boolean;
}

interface TutorialStoreState {
  hydrated: boolean;
  done: Record<string, boolean>;
  skippedAll: boolean;
  welcomeDone: boolean;
  showsWelcomeCard: boolean;
  activeScreen: string | null;
  stepIndex: number;
  generation: number;
  debugEnabled: boolean;
  debugInfo: TutorialDebugInfo | null;
  hydrate: () => Promise<void>;
  acceptWelcome: () => Promise<void>;
  skipAllTips: () => Promise<void>;
  startTourIfNeeded: (screenId: string) => boolean;
  advance: () => Promise<void>;
  skip: () => Promise<void>;
  completeScreen: (screenId: string) => Promise<void>;
  setDebugInfo: (info: TutorialDebugInfo | null) => void;
  clearAllFlags: () => Promise<void>;
  replay: () => Promise<void>;
}

export const useTutorialStore = create<TutorialStoreState>((set, get) => ({
  hydrated: false,
  done: {},
  skippedAll: false,
  welcomeDone: false,
  showsWelcomeCard: false,
  activeScreen: null,
  stepIndex: 0,
  generation: 0,
  debugEnabled: getQueryFlags().debug,
  debugInfo: null,

  hydrate: async () => {
    const flags = getQueryFlags();
    if (flags.reset) {
      await get().clearAllFlags();
    }
    if (flags.disable) {
      await storageImpl.set(SKIPPED_ALL_KEY, 'true');
    }

    const skippedRaw = await storageImpl.get(SKIPPED_ALL_KEY);
    const welcomeRaw = await storageImpl.get(WELCOME_DONE_KEY);

    const doneMap: Record<string, boolean> = {};
    for (const screen of ALL_TOUR_SCREENS) {
      const val = await storageImpl.get(screenDoneKey(screen));
      if (val === 'true') doneMap[screen] = true;
    }

    const skippedAll = skippedRaw === 'true';
    const welcomeDone = welcomeRaw === 'true';

    set({
      hydrated: true,
      done: doneMap,
      skippedAll,
      welcomeDone,
      showsWelcomeCard: !skippedAll && !welcomeDone,
      debugEnabled: flags.debug,
    });
  },

  acceptWelcome: async () => {
    await storageImpl.set(WELCOME_DONE_KEY, 'true');
    set({
      welcomeDone: true,
      showsWelcomeCard: false,
      activeScreen: 'scan',
      stepIndex: 0,
    });
  },

  skipAllTips: async () => {
    await storageImpl.set(SKIPPED_ALL_KEY, 'true');
    await storageImpl.set(WELCOME_DONE_KEY, 'true');
    set({
      skippedAll: true,
      welcomeDone: true,
      showsWelcomeCard: false,
      activeScreen: null,
      stepIndex: 0,
      debugInfo: null,
    });
  },

  startTourIfNeeded: (screenId) => {
    const state = get();
    if (!state.hydrated || state.skippedAll || state.showsWelcomeCard) return false;
    if (state.done[screenId]) return false;
    if (state.activeScreen === screenId) return true;
    if (state.activeScreen !== null) return false;

    const steps = TOURS_BY_SCREEN[screenId] || [];
    if (steps.length === 0) return false;

    set({ activeScreen: screenId, stepIndex: 0 });
    return true;
  },

  advance: async () => {
    const { activeScreen, stepIndex } = get();
    if (!activeScreen) return;
    const steps = TOURS_BY_SCREEN[activeScreen] || [];
    if (stepIndex + 1 < steps.length) {
      set({ stepIndex: stepIndex + 1 });
    } else {
      await get().completeScreen(activeScreen);
    }
  },

  skip: async () => {
    const { activeScreen } = get();
    if (!activeScreen) return;
    await get().completeScreen(activeScreen);
  },

  completeScreen: async (screenId) => {
    await storageImpl.set(screenDoneKey(screenId), 'true');
    set((s) => ({
      done: { ...s.done, [screenId]: true },
      activeScreen: s.activeScreen === screenId ? null : s.activeScreen,
      stepIndex: s.activeScreen === screenId ? 0 : s.stepIndex,
      debugInfo: s.activeScreen === screenId ? null : s.debugInfo,
    }));
  },

  setDebugInfo: (info) => set({ debugInfo: info }),

  clearAllFlags: async () => {
    await storageImpl.remove(SKIPPED_ALL_KEY);
    await storageImpl.remove(WELCOME_DONE_KEY);
    for (const screen of ALL_TOUR_SCREENS) {
      await storageImpl.remove(screenDoneKey(screen));
    }
  },

  replay: async () => {
    await get().clearAllFlags();
    if (onReplayNavigateHome) {
      onReplayNavigateHome();
    }
    set((s) => ({
      done: {},
      skippedAll: false,
      welcomeDone: false,
      showsWelcomeCard: true,
      activeScreen: null,
      stepIndex: 0,
      generation: s.generation + 1,
      debugInfo: null,
    }));
  },
}));
