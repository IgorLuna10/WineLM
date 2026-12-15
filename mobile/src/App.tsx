import { useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route, useLocation, useNavigate } from 'react-router-dom';
import { hasConsent } from './lib/consent';
import { trackEvent } from './lib/analytics';
import { AuthProvider } from './auth/AuthProvider';
import Onboarding from './screens/Onboarding';
import TabBar from './components/TabBar';
import Home from './screens/Home';
import Scan from './screens/Scan';
import Result from './screens/Result';
import History from './screens/History';
import Cellar from './screens/Cellar';
import Tonight from './screens/Tonight';
import Me from './screens/Me';
import WelcomeModal from './tutorial/WelcomeModal';
import TutorialDebugBadge from './tutorial/TutorialDebugBadge';
import { useTour } from './tutorial/useTour';
import { registerReplayNavigateHome, useTutorialStore } from './store/useTutorialStore';

function TutorialCoordinator() {
  const location = useLocation();
  const navigate = useNavigate();
  const hydrate = useTutorialStore((s) => s.hydrate);

  useEffect(() => {
    void hydrate();
    registerReplayNavigateHome(() => {
      navigate('/');
    });
  }, [hydrate, navigate]);

  useTour('scan', { enabled: location.pathname === '/' });
  useTour('result', { enabled: location.pathname === '/result' });

  return (
    <>
      <WelcomeModal />
      <TutorialDebugBadge />
    </>
  );
}

export default function App() {
  const [ready, setReady] = useState(false);
  const [consent, setConsent] = useState(false);

  useEffect(() => {
    void trackEvent('app_open');
    hasConsent().then((c) => {
      setConsent(c);
      setReady(true);
    });
  }, []);

  if (!ready) return null;
  if (!consent) {
    return (
      <Onboarding
        onDone={() => {
          void trackEvent('onboarding_complete');
          setConsent(true);
        }}
      />
    );
  }

  return (
    <AuthProvider>
      <BrowserRouter>
        <div className="flex min-h-dvh flex-col bg-canvas text-zinc-100 pt-[max(env(safe-area-inset-top),0.75rem)] antialiased">
          <a
            href="#main-mobile-content"
            className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-wine focus:px-4 focus:py-2 focus:text-white focus:shadow-lg focus:outline-none focus:ring-2 focus:ring-white"
          >
            Skip to content
          </a>
          <main id="main-mobile-content" className="flex-1 overflow-y-auto px-4 pb-32">
            <Routes>
              <Route path="/" element={<Scan />} />
              <Route path="/home" element={<Home />} />
              <Route path="/result" element={<Result />} />
              <Route path="/history" element={<History />} />
              <Route path="/cellar" element={<Cellar />} />
              <Route path="/tonight" element={<Tonight />} />
              <Route path="/me" element={<Me />} />
            </Routes>
          </main>
          <TabBar />
          <TutorialCoordinator />
        </div>
      </BrowserRouter>
    </AuthProvider>
  );
}
