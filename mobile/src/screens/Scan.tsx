import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Camera, CameraResultType, CameraSource } from '@capacitor/camera';
import { Haptics, ImpactStyle } from '@capacitor/haptics';
import { explain } from '../api/client';
import { friendlyError } from '../api/errors';
import { PRIVACY_URL } from '../lib/config';
import { CameraIcon } from '../components/Icons';
import { LogoMark, Wordmark } from '../components/Logo';
import SettingsModal from '../components/SettingsModal';

type Shot = { url: string; blob: Blob };

async function pick(): Promise<Shot | null> {
  try {
    const p = await Camera.getPhoto({
      source: CameraSource.Prompt,
      resultType: CameraResultType.Uri,
      quality: 80,
      width: 1280,
      correctOrientation: true,
    });
    if (!p.webPath) return null;
    const blob = await (await fetch(p.webPath)).blob();
    try {
      await Haptics.impact({ style: ImpactStyle.Light });
    } catch {
      // Haptics not available on web or simulator
    }
    return { url: p.webPath, blob };
  } catch {
    return null; // User cancelled
  }
}

export default function Scan() {
  const nav = useNavigate();
  const [front, setFront] = useState<Shot | null>(null);
  const [back, setBack] = useState<Shot | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);

  async function submit() {
    if (!front) return;
    setBusy(true);
    setError(null);
    try {
      const result = await explain(front.blob, back?.blob);
      nav('/result', { state: { result } });
    } catch (e) {
      setError(friendlyError(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-[calc(100dvh-11rem)] flex-col justify-between py-1 max-w-lg mx-auto">
      {/* Top group: Header, Titles, Front Hero Slot, Back Slim Row */}
      <div className="space-y-4">
        {/* Header: Logo mark + Wordmark + Settings */}
        <header className="flex items-center justify-between gap-2 pt-0.5">
          <div className="flex items-center gap-2">
            <LogoMark size={26} variant="burgundy" />
            <Wordmark className="text-xl text-stone-900" />
          </div>
          <button
            type="button"
            onClick={() => setSettingsOpen(true)}
            aria-label="Settings"
            className="min-h-10 rounded-full border border-stone-200 bg-white px-3 py-1.5 text-xs font-semibold text-stone-600 hover:bg-stone-50 focus-visible:ring-2 focus-visible:ring-wine"
          >
            Settings
          </button>
        </header>

        {/* Title & Subtitle */}
        <div className="space-y-1">
          <h1 className="text-2xl font-serif font-semibold tracking-tight text-stone-900">
            Scan a bottle
          </h1>
          <p className="text-sm text-stone-600 font-normal leading-relaxed">
            Photograph the front label. Add the back for a more accurate result.
          </p>
        </div>

        {/* Front Label: Hero Slot */}
        <button
          type="button"
          data-tour="frontLabel"
          onClick={async () => {
            const shot = await pick();
            if (shot) setFront(shot);
          }}
          aria-label={front ? 'Replace front label photo' : 'Add front label photo'}
          className={`relative flex aspect-[1/1] max-h-[38vh] w-full flex-col items-center justify-center overflow-hidden rounded-3xl transition-all active:scale-[0.99] shadow-xs focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 ${
            front
              ? 'bg-stone-950 border border-stone-200/80'
              : 'border-2 border-dashed border-stone-300 bg-white hover:border-wine/50 hover:bg-rose-50/20'
          }`}
        >
          {front ? (
            <>
              <img
                src={front.url}
                alt="Front label"
                className="h-full w-full object-cover"
              />
              <span className="absolute bottom-3.5 right-3.5 inline-flex items-center rounded-full bg-stone-900/80 px-3.5 py-1 text-xs font-semibold text-white shadow-sm backdrop-blur-md">
                Retake
              </span>
            </>
          ) : (
            <>
              {/* Scan-corner brackets */}
              <div className="pointer-events-none absolute inset-0 p-3.5" aria-hidden="true">
                <svg className="absolute top-3.5 left-3.5 h-6 w-6 text-wine" viewBox="0 0 24 24" fill="none">
                  <path d="M3 14V7a4 4 0 0 1 4-4h7" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
                </svg>
                <svg className="absolute top-3.5 right-3.5 h-6 w-6 text-wine" viewBox="0 0 24 24" fill="none">
                  <path d="M10 3h7a4 4 0 0 1 4 4v7" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
                </svg>
                <svg className="absolute bottom-3.5 left-3.5 h-6 w-6 text-wine" viewBox="0 0 24 24" fill="none">
                  <path d="M3 10v7a4 4 0 0 0 4 4h7" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
                </svg>
                <svg className="absolute bottom-3.5 right-3.5 h-6 w-6 text-wine" viewBox="0 0 24 24" fill="none">
                  <path d="M10 21h7a4 4 0 0 0 4-4v-7" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
                </svg>
              </div>

              {/* Centered camera icon & text */}
              <div className="flex flex-col items-center gap-2.5 text-center px-4">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-rose-50 text-wine border border-rose-100/70 shadow-xs">
                  <CameraIcon className="h-6 w-6" />
                </div>
                <div>
                  <p className="text-base font-semibold text-stone-900">Front label</p>
                  <p className="mt-0.5 text-xs font-medium text-stone-500">
                    Tap to take or choose a photo
                  </p>
                </div>
              </div>
            </>
          )}
        </button>

        {/* Back Label: Slim Row Below */}
        <button
          type="button"
          data-tour="backLabel"
          onClick={async () => {
            const shot = await pick();
            if (shot) setBack(shot);
          }}
          aria-label={back ? 'Replace back label photo' : 'Add back label photo (optional)'}
          className="group flex min-h-[56px] w-full items-center justify-between rounded-2xl border border-stone-200/90 bg-white p-3 text-left shadow-xs transition-colors hover:bg-stone-50/90 active:scale-[0.99] focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2"
        >
          {back ? (
            <>
              <div className="flex items-center gap-3 min-w-0">
                <img
                  src={back.url}
                  alt="Back label thumbnail"
                  className="h-10 w-10 shrink-0 rounded-xl object-cover border border-stone-200"
                />
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-stone-900 truncate">Back label</p>
                  <p className="text-xs text-stone-500 truncate">Captured · improves accuracy</p>
                </div>
              </div>
              <span className="rounded-full bg-stone-100 px-3 py-1 text-xs font-semibold text-stone-600 group-hover:bg-stone-200 transition-colors">
                Replace
              </span>
            </>
          ) : (
            <>
              <div className="flex items-center gap-3 min-w-0">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-stone-100 text-stone-500">
                  <CameraIcon className="h-5 w-5" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-stone-900">Back label</p>
                  <p className="text-xs text-stone-500">Optional · improves accuracy</p>
                </div>
              </div>
              <span className="inline-flex items-center gap-1 text-xs font-semibold text-wine bg-rose-50 border border-rose-100 px-3 py-1 rounded-full">
                + Add
              </span>
            </>
          )}
        </button>

        {/* Error Alert */}
        {error && (
          <div role="alert" className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900 shadow-xs">
            <div className="flex items-start justify-between gap-3">
              <span className="leading-relaxed">{error}</span>
              <button
                type="button"
                className="min-h-11 shrink-0 font-bold underline hover:text-red-950 focus-visible:ring-2 focus-visible:ring-red-600 focus-visible:ring-offset-2 rounded-sm"
                onClick={submit}
              >
                Try again
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Bottom group: Primary Action Button & Footer */}
      <div className="space-y-3 pt-4">
        <div className="sr-only" role="status" aria-live="polite">
          {busy ? 'Reading the label and identifying wine facts…' : ''}
        </div>
        <button
          type="button"
          data-tour="identifyButton"
          disabled={!front || busy}
          aria-busy={busy}
          onClick={submit}
          className="flex min-h-14 w-full items-center justify-center gap-2.5 rounded-2xl bg-wine px-4 py-3.5 text-base font-semibold text-white shadow-sm transition-all hover:bg-wine-dark active:scale-[0.98] focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 disabled:opacity-40 disabled:pointer-events-none"
        >
          {busy ? (
            <>
              <svg
                className="h-5 w-5 animate-spin text-white"
                xmlns="http://www.w3.org/2000/svg"
                fill="none"
                viewBox="0 0 24 24"
                aria-hidden="true"
              >
                <circle
                  className="opacity-25"
                  cx="12"
                  cy="12"
                  r="10"
                  stroke="currentColor"
                  strokeWidth="4"
                />
                <path
                  className="opacity-75"
                  fill="currentColor"
                  d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z"
                />
              </svg>
              <span>Reading the label…</span>
            </>
          ) : (
            <span>Identify this wine</span>
          )}
        </button>

        <footer className="text-center text-xs text-stone-500 leading-normal">
          <span>Your photo is only used to read the label. </span>
          <a
            href={PRIVACY_URL}
            target="_blank"
            rel="noreferrer"
            className="underline underline-offset-2 hover:text-stone-700 transition-colors focus-visible:ring-1 focus-visible:ring-wine rounded-xs"
          >
            Privacy policy
          </a>
        </footer>
      </div>

      <SettingsModal isOpen={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </div>
  );
}
