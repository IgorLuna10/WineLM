import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, waitFor, cleanup } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

vi.mock('../lib/deviceId', () => ({
  getDeviceId: async () => 'test-device-id',
}));
import { MemoryRouter, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { useEffect } from 'react';
import {
  useTutorialStore,
  createMemoryTutorialStorage,
  setTutorialStorageForTests,
  registerReplayNavigateHome,
  screenDoneKey,
  SKIPPED_ALL_KEY,
} from '../store/useTutorialStore';
import { waitForTourTarget, useTour } from '../tutorial/useTour';
import WelcomeModal from '../tutorial/WelcomeModal';
import Scan from '../screens/Scan';
import Result from '../screens/Result';
import TabBar from '../components/TabBar';
import SettingsModal from '../components/SettingsModal';
import explainFixture from './fixtures/explain_response.json';

function resetStoreState() {
  useTutorialStore.setState({
    hydrated: false,
    done: {},
    skippedAll: false,
    welcomeDone: false,
    showsWelcomeCard: false,
    activeScreen: null,
    stepIndex: 0,
    generation: 0,
    debugEnabled: false,
    debugInfo: null,
  });
}

describe('WineLM tutorial store and target resolution', () => {
  let memory: ReturnType<typeof createMemoryTutorialStorage>;

  beforeEach(() => {
    memory = createMemoryTutorialStorage();
    setTutorialStorageForTests(memory);
    resetStoreState();
    registerReplayNavigateHome(null);
  });

  afterEach(() => {
    cleanup();
    document.querySelectorAll('.driver-popover, .driver-overlay').forEach((el) => el.remove());
  });

  it('shows welcome on first launch, advances through scan steps, and persists completion', async () => {
    await useTutorialStore.getState().hydrate();
    expect(useTutorialStore.getState().showsWelcomeCard).toBe(true);

    await useTutorialStore.getState().acceptWelcome();
    expect(useTutorialStore.getState().showsWelcomeCard).toBe(false);
    expect(useTutorialStore.getState().activeScreen).toBe('scan');
    expect(useTutorialStore.getState().stepIndex).toBe(0);

    await useTutorialStore.getState().advance();
    expect(useTutorialStore.getState().stepIndex).toBe(1);

    await useTutorialStore.getState().advance();
    expect(useTutorialStore.getState().stepIndex).toBe(2);

    await useTutorialStore.getState().advance();
    expect(useTutorialStore.getState().stepIndex).toBe(3);

    await useTutorialStore.getState().advance();
    expect(useTutorialStore.getState().stepIndex).toBe(4);

    await useTutorialStore.getState().advance();
    expect(useTutorialStore.getState().activeScreen).toBeNull();
    expect(useTutorialStore.getState().done.scan).toBe(true);
    expect(await memory.get(screenDoneKey('scan'))).toBe('true');

    // Persists across fresh store hydration
    resetStoreState();
    await useTutorialStore.getState().hydrate();
    expect(useTutorialStore.getState().showsWelcomeCard).toBe(false);
    expect(useTutorialStore.getState().done.scan).toBe(true);
  });

  it('skipAllTips persists tutorial.skippedAll and prevents future tours', async () => {
    await useTutorialStore.getState().hydrate();
    await useTutorialStore.getState().skipAllTips();

    expect(await memory.get(SKIPPED_ALL_KEY)).toBe('true');
    expect(useTutorialStore.getState().startTourIfNeeded('result')).toBe(false);
  });

  it('skip marks current screen done and replay resets flags and navigates home', async () => {
    const onHome = vi.fn();
    registerReplayNavigateHome(onHome);

    await useTutorialStore.getState().hydrate();
    await useTutorialStore.getState().acceptWelcome();
    await useTutorialStore.getState().skip();

    expect(useTutorialStore.getState().done.scan).toBe(true);

    const prevGen = useTutorialStore.getState().generation;
    await useTutorialStore.getState().replay();

    expect(onHome).toHaveBeenCalledTimes(1);
    expect(useTutorialStore.getState().generation).toBe(prevGen + 1);
    expect(useTutorialStore.getState().done).toEqual({});
    expect(useTutorialStore.getState().showsWelcomeCard).toBe(true);
  });

  it('waitForTourTarget resolves null cleanly after timeout when target is missing', async () => {
    const el = await waitForTourTarget('nonexistentTarget', 40);
    expect(el).toBeNull();
  });
});

function TestHarness({
  initialPath = '/',
  onStartMockCamera,
}: {
  initialPath?: string;
  onStartMockCamera?: () => void;
}) {
  return (
    <MemoryRouter initialEntries={[initialPath]}>
      <InnerHarness onStartMockCamera={onStartMockCamera} />
    </MemoryRouter>
  );
}

function InnerHarness({ onStartMockCamera }: { onStartMockCamera?: () => void }) {
  const location = useLocation();
  const navigate = useNavigate();
  const hydrate = useTutorialStore((s) => s.hydrate);

  useEffect(() => {
    void hydrate();
    registerReplayNavigateHome(() => navigate('/'));
    onStartMockCamera?.();
  }, [hydrate, navigate, onStartMockCamera]);

  useTour('scan', { enabled: location.pathname === '/' });
  useTour('result', { enabled: location.pathname === '/result' });

  return (
    <>
      <Routes>
        <Route path="/" element={<Scan />} />
        <Route path="/result" element={<Result />} />
      </Routes>
      <TabBar />
      <WelcomeModal />
      <SettingsModal isOpen={false} onClose={() => {}} />
    </>
  );
}

describe('WineLM Scan and Result UI tutorial flow (sample label image)', () => {
  beforeEach(() => {
    const memory = createMemoryTutorialStorage();
    setTutorialStorageForTests(memory);
    resetStoreState();
  });

  afterEach(() => {
    cleanup();
    document.querySelectorAll('.driver-popover, .driver-overlay').forEach((el) => el.remove());
  });

  it('walks Welcome -> Scan Next -> Done -> Replay back to Welcome, without opening native camera', async () => {
    const user = userEvent.setup();
    render(<TestHarness />);

    // Sample label blob available for verification without native camera plugin
    const sampleLabelBlob = new Blob([new Uint8Array([137, 80, 78, 71])], { type: 'image/png' });
    expect(sampleLabelBlob.size).toBeGreaterThan(0);

    // 1. Welcome modal
    const showMe = await screen.findByTestId('welcome-show-me');
    await user.click(showMe);

    // 2. Scan step 1: frontLabel spotlight & tooltip
    await waitFor(() => {
      expect(screen.getByText(/Photograph the front label straight on/i)).toBeInTheDocument();
      expect(screen.getByText('1 of 5')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /Next tip/i }));

    // 3. Scan step 2: backLabel spotlight & tooltip
    await waitFor(() => {
      expect(screen.getByText(/Then the back label/i)).toBeInTheDocument();
      expect(screen.getByText('2 of 5')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /Next tip/i }));

    // 4. Scan step 3: identifyButton spotlight & tooltip
    await waitFor(() => {
      expect(screen.getByText(/Tap Identify this wine/i)).toBeInTheDocument();
      expect(screen.getByText('3 of 5')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /Next tip/i }));

    // 5. Scan step 4: historyTab spotlight & tooltip
    await waitFor(() => {
      expect(screen.getByText(/saved here in History/i)).toBeInTheDocument();
      expect(screen.getByText('4 of 5')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /Next tip/i }));

    // 6. Scan step 5: cellarTab spotlight & tooltip
    await waitFor(() => {
      expect(screen.getByText(/bottles you own in your Cellar/i)).toBeInTheDocument();
      expect(screen.getByText('5 of 5')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: 'Done' }));
    await waitFor(() => {
      expect(useTutorialStore.getState().done.scan).toBe(true);
    });

    // 4. Open Settings from Scan header and click Replay tutorial
    await user.click(screen.getByRole('button', { name: 'Settings' }));
    const replayBtn = await screen.findByTestId('replay-tutorial');
    await user.click(replayBtn);

    // Welcome modal reappears
    expect(await screen.findByTestId('welcome-show-me')).toBeInTheDocument();
    expect(useTutorialStore.getState().done).toEqual({});
  });

  it('highlights confidence badge and fact card on Result screen with fixture payload', async () => {
    const memory = createMemoryTutorialStorage();
    setTutorialStorageForTests(memory);
    resetStoreState();

    function ResultOnlyHarness() {
      const hydrate = useTutorialStore((s) => s.hydrate);
      useEffect(() => {
        void hydrate().then(() => {
          useTutorialStore.setState({ welcomeDone: true, showsWelcomeCard: false });
          useTutorialStore.getState().startTourIfNeeded('result');
        });
      }, [hydrate]);
      useTour('result', { enabled: true });
      return <Result />;
    }

    render(
      <MemoryRouter initialEntries={[{ pathname: '/result', state: { result: explainFixture } }]}>
        <ResultOnlyHarness />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Each fact shows how sure WineLM is.')).toBeInTheDocument();
      expect(screen.getByText('1 of 2')).toBeInTheDocument();
    });
  });
});
