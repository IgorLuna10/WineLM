import { useEffect, useState } from 'react';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { hasConsent } from './lib/consent';
import Onboarding from './screens/Onboarding';
import TabBar from './components/TabBar';
import Scan from './screens/Scan';
import Result from './screens/Result';
import History from './screens/History';
import Cellar from './screens/Cellar';

export default function App() {
  const [ready, setReady] = useState(false);
  const [consent, setConsent] = useState(false);

  useEffect(() => {
    hasConsent().then((c) => {
      setConsent(c);
      setReady(true);
    });
  }, []);

  if (!ready) return null;
  if (!consent) return <Onboarding onDone={() => setConsent(true)} />;

  return (
    <BrowserRouter>
      <div className="flex min-h-dvh flex-col bg-stone-50 text-stone-900 pt-[env(safe-area-inset-top)]">
        <main className="flex-1 overflow-y-auto px-4 pb-24">
          <Routes>
            <Route path="/" element={<Scan />} />
            <Route path="/result" element={<Result />} />
            <Route path="/history" element={<History />} />
            <Route path="/cellar" element={<Cellar />} />
          </Routes>
        </main>
        <TabBar />
      </div>
    </BrowserRouter>
  );
}
