import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Camera, CameraResultType, CameraSource } from '@capacitor/camera';
import { Haptics, ImpactStyle } from '@capacitor/haptics';
import { explain } from '../api/client';
import { friendlyError } from '../api/errors';
import { PRIVACY_URL } from '../lib/config';

type Shot = { url: string; blob: Blob };

type SlotProps = {
  label: string;
  shot: Shot | null;
  onPick: () => void;
};

function Slot({ label, shot, onPick }: SlotProps) {
  return (
    <button
      type="button"
      onClick={onPick}
      aria-label={shot ? `Replace ${label} photo` : `Add ${label} photo`}
      className="flex min-h-40 w-full items-center justify-center overflow-hidden rounded-2xl border-2 border-dashed border-stone-300 bg-white shadow-sm transition-colors active:bg-stone-50"
    >
      {shot ? (
        <img
          src={shot.url}
          alt={`${label} label`}
          className="h-40 w-full object-cover"
        />
      ) : (
        <div className="flex flex-col items-center gap-1.5 py-6 text-stone-500">
          <span className="text-2xl font-light">+</span>
          <span className="text-sm font-medium">{label} label</span>
        </div>
      )}
    </button>
  );
}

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
    <div className="space-y-5 py-4">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-stone-900">Scan a bottle</h1>
        <p className="mt-1 text-sm text-stone-600">
          Photograph the label to view serving advice, flavor profile, and food pairings.
        </p>
      </div>

      <div className="space-y-3">
        <Slot
          label="Front"
          shot={front}
          onPick={async () => {
            const shot = await pick();
            if (shot) setFront(shot);
          }}
        />
        <Slot
          label="Back (optional)"
          shot={back}
          onPick={async () => {
            const shot = await pick();
            if (shot) setBack(shot);
          }}
        />
      </div>

      {error && (
        <div role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-800">
          <div className="flex items-start justify-between gap-3">
            <span>{error}</span>
            <button
              type="button"
              className="min-h-11 shrink-0 font-semibold underline"
              onClick={submit}
            >
              Try again
            </button>
          </div>
        </div>
      )}

      <button
        type="button"
        disabled={!front || busy}
        onClick={submit}
        className="min-h-12 w-full rounded-xl bg-wine px-4 py-3 font-semibold text-white shadow-sm transition-opacity disabled:opacity-40"
      >
        {busy ? 'Reading the label…' : 'Identify this wine'}
      </button>

      <footer className="pt-2 text-center text-xs text-stone-400">
        <a
          href={PRIVACY_URL}
          target="_blank"
          rel="noreferrer"
          className="underline hover:text-stone-600"
        >
          Privacy policy
        </a>
      </footer>
    </div>
  );
}
