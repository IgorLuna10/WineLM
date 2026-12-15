import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Camera, CameraResultType, CameraSource } from '@capacitor/camera';
import { Haptics, ImpactStyle } from '@capacitor/haptics';
import { explain } from '../api/client';
import { ApiError, friendlyError } from '../api/errors';
import { PRIVACY_URL } from '../lib/config';
import { hasAiConsent } from '../lib/consent';
import QuotaPill from '../billing/QuotaPill';
import { useEntitlements } from '../billing/useEntitlements';
import ReadingOverlay from '../design/components/ReadingOverlay';
import { hapticPrimary, hapticSuccess, hapticWarning } from '../lib/haptics';
import { trackEvent } from '../lib/analytics';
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
  const { plan, scanQuota, billingIssue, openPaywall, openUpgradeSheet, openAuthSheet, refreshMe } =
    useEntitlements();
  const [front, setFront] = useState<Shot | null>(null);
  const [back, setBack] = useState<Shot | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [aiAllowed, setAiAllowed] = useState(true);

  useEffect(() => {
    hasAiConsent().then(setAiAllowed).catch(() => {});
  }, []);

  async function submit() {
    if (!front) return;
    if (!aiAllowed) {
      void hapticWarning();
      setError('AI label processing is turned off in Settings. Re-enable it to scan bottles.');
      return;
    }
    void hapticPrimary();
    setBusy(true);
    setError(null);
    const photosCount = back ? 2 : 1;
    const startedAt = Date.now();
    void trackEvent('scan_start', { photos: photosCount });
    try {
      const result = await explain(front.blob, back?.blob);
      void hapticSuccess();
      void trackEvent('scan_success', {
        tier: result.summary.tier,
        photos: photosCount,
        latency_ms: Date.now() - startedAt,
      });
      void refreshMe();
      nav('/result', { state: { result } });
    } catch (e) {
      void hapticWarning();
      if (e instanceof ApiError && e.status === 402 && e.code === 'quota_exceeded') {
        void trackEvent('quota_block_shown', { plan, kind: 'scan' });
        const limitNum = Number(e.extras?.limit ?? (plan === 'guest' ? 3 : 10));
        const resetsAt = (e.extras?.resets_at as string | null | undefined) ?? null;
        if (plan === 'guest') {
          openAuthSheet('You used your 3 free guest scans. Sign in for 10 free scans every month.');
        } else {
          openUpgradeSheet({
            source: 'quota_scan',
            title: `You've used your ${limitNum} free scans`,
            body: 'Plus lets you scan freely and keeps every bottle in your cellar.',
            resetsAt,
          });
        }
        void refreshMe();
      } else {
        void trackEvent('scan_fail', { code: e instanceof ApiError ? e.code : 'unknown' });
        setError(friendlyError(e));
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-[calc(100dvh-11rem)] flex-col justify-between py-1 max-w-lg mx-auto">
      <div className="space-y-4">
        {/* Header: Logo mark + Wordmark + Settings */}
        <header className="flex items-center justify-between gap-2 pt-0.5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-wine-soft border border-wine/30">
              <LogoMark size={22} variant="burgundy" />
            </div>
            <Wordmark className="text-xl text-white" />
          </div>
          <button
            type="button"
            onClick={() => setSettingsOpen(true)}
            aria-label="Settings"
            className="min-h-10 rounded-full border border-white/10 bg-surface px-3.5 py-1.5 text-xs font-semibold text-zinc-300 hover:bg-surface-2 hover:text-white transition-colors focus-visible:ring-2 focus-visible:ring-wine"
          >
            Settings
          </button>
        </header>

        {/* Title & Subtitle */}
        <div className="space-y-2 pt-1">
          <h1 className="text-3xl font-serif font-semibold tracking-tight text-white">
            Scan a bottle
          </h1>
          <p className="text-sm text-zinc-400 font-normal leading-relaxed">
            Photograph the front label. Add the back for a more accurate result.
          </p>
          {billingIssue && (
            <div className="rounded-2xl bg-amber-500/15 border border-amber-400/30 px-3.5 py-2.5 text-xs text-amber-200">
              There's a problem with your payment. Update it in iOS Settings.
            </div>
          )}
          {scanQuota && (
            <div className="pt-0.5">
              <QuotaPill
                plan={plan}
                used={scanQuota.used}
                limit={scanQuota.limit}
                remaining={scanQuota.remaining}
                onTap={() =>
                  plan === 'guest'
                    ? openAuthSheet('Sign in for 10 free scans every month and cellar sync.')
                    : openPaywall('quota_pill')
                }
              />
            </div>
          )}
        </div>

        {/* Front Label: Oversized Dark Vibe Viewfinder */}
        <button
          type="button"
          data-tour="frontLabel"
          onClick={async () => {
            const shot = await pick();
            if (shot) setFront(shot);
          }}
          aria-label={front ? 'Replace front label photo' : 'Add front label photo'}
          className={`relative flex aspect-[1/1] max-h-[38vh] w-full flex-col items-center justify-center overflow-hidden rounded-[28px] transition-all active:scale-[0.99] focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 focus-visible:ring-offset-canvas ${
            front
              ? 'bg-black border border-white/15 shadow-2xl'
              : 'border border-white/10 bg-gradient-to-b from-surface to-[#101018] hover:border-wine/40 shadow-[inset_0_1px_0_rgba(255,255,255,0.06)]'
          }`}
        >
          {front ? (
            <>
              <img
                src={front.url}
                alt="Front label"
                className="h-full w-full object-cover"
              />
              <span className="absolute bottom-3.5 right-3.5 inline-flex items-center rounded-full bg-black/75 border border-white/15 px-3.5 py-1.5 text-xs font-semibold text-white shadow-lg backdrop-blur-md">
                Retake
              </span>
            </>
          ) : (
            <>
              {/* Subtle radial wine glow behind viewfinder */}
              <div
                className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_50%_45%,rgba(225,29,72,0.14),transparent_65%)]"
                aria-hidden="true"
              />
              {/* Scan-corner brackets */}
              <div className="pointer-events-none absolute inset-0 p-4" aria-hidden="true">
                <svg className="absolute top-4 left-4 h-7 w-7 text-wine" viewBox="0 0 24 24" fill="none">
                  <path d="M3 14V7a4 4 0 0 1 4-4h7" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
                </svg>
                <svg className="absolute top-4 right-4 h-7 w-7 text-wine" viewBox="0 0 24 24" fill="none">
                  <path d="M10 3h7a4 4 0 0 1 4 4v7" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
                </svg>
                <svg className="absolute bottom-4 left-4 h-7 w-7 text-wine" viewBox="0 0 24 24" fill="none">
                  <path d="M3 10v7a4 4 0 0 0 4 4h7" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
                </svg>
                <svg className="absolute bottom-4 right-4 h-7 w-7 text-wine" viewBox="0 0 24 24" fill="none">
                  <path d="M10 21h7a4 4 0 0 0 4-4v-7" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
                </svg>
              </div>

              {/* Centered camera icon & text */}
              <div className="relative flex flex-col items-center gap-3 text-center px-4">
                <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-wine-soft text-wine-light border border-wine/30 shadow-[0_0_28px_rgba(225,29,72,0.22)]">
                  <CameraIcon className="h-7 w-7" />
                </div>
                <div>
                  <p className="text-base font-semibold text-white">Front label</p>
                  <p className="mt-0.5 text-xs font-medium text-zinc-400">
                    Tap to take or choose a photo
                  </p>
                </div>
              </div>
            </>
          )}
        </button>

        {/* Back Label: Sleek Dark Card Row */}
        <button
          type="button"
          data-tour="backLabel"
          onClick={async () => {
            const shot = await pick();
            if (shot) setBack(shot);
          }}
          aria-label={back ? 'Replace back label photo' : 'Add back label photo (optional)'}
          className="group flex min-h-[60px] w-full items-center justify-between rounded-[22px] border border-white/10 bg-surface p-3.5 text-left transition-colors hover:bg-surface-2 active:scale-[0.99] focus-visible:ring-2 focus-visible:ring-wine"
        >
          {back ? (
            <>
              <div className="flex items-center gap-3 min-w-0">
                <img
                  src={back.url}
                  alt="Back label thumbnail"
                  className="h-10 w-10 shrink-0 rounded-xl object-cover border border-white/15"
                />
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-white truncate">Back label</p>
                  <p className="text-xs text-emerald-400 truncate">Captured · improves accuracy</p>
                </div>
              </div>
              <span className="rounded-full bg-surface-2 border border-white/10 px-3 py-1 text-xs font-semibold text-zinc-300 group-hover:text-white transition-colors">
                Replace
              </span>
            </>
          ) : (
            <>
              <div className="flex items-center gap-3 min-w-0">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-surface-2 text-zinc-400 border border-white/8">
                  <CameraIcon className="h-5 w-5" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-white">Back label</p>
                  <p className="text-xs text-zinc-400">Optional · improves accuracy</p>
                </div>
              </div>
              <span className="inline-flex items-center gap-1 text-xs font-semibold text-wine-light bg-wine-soft border border-wine/30 px-3 py-1 rounded-full">
                + Add
              </span>
            </>
          )}
        </button>

        {/* Error Alert */}
        {error && (
          <div role="alert" className="rounded-2xl border border-rose-500/30 bg-rose-950/50 p-4 text-sm text-rose-100">
            <div className="flex items-start justify-between gap-3">
              <span className="leading-relaxed">{error}</span>
              <button
                type="button"
                className="min-h-11 shrink-0 font-bold text-rose-200 underline hover:text-white rounded-sm"
                onClick={submit}
              >
                Try again
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Bottom group: Glowing Primary Action Button & Footer */}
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
          className="flex min-h-14 w-full items-center justify-center gap-2.5 rounded-2xl bg-wine px-4 py-3.5 text-base font-semibold text-white shadow-[0_8px_28px_rgba(225,29,72,0.4)] transition-all hover:bg-wine-dark active:scale-[0.98] focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-offset-2 focus-visible:ring-offset-canvas disabled:opacity-35 disabled:shadow-none disabled:pointer-events-none"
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

        <footer className="text-center text-xs text-zinc-500 leading-normal">
          <span>Your photo is only used to read the label. </span>
          <a
            href={PRIVACY_URL}
            target="_blank"
            rel="noreferrer"
            className="text-zinc-400 underline underline-offset-2 hover:text-zinc-200 transition-colors rounded-xs"
          >
            Privacy policy
          </a>
        </footer>
      </div>

      <ReadingOverlay visible={busy} />

      <SettingsModal
        isOpen={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        onAiConsentChanged={setAiAllowed}
      />
    </div>
  );
}
