import { useState } from 'react';
import { giveConsent } from '../lib/consent';
import { PRIVACY_URL, TERMS_URL } from '../lib/config';
import { LogoMark } from '../components/Logo';

export default function Onboarding({ onDone }: { onDone: () => void }) {
  const [ageConfirmed, setAgeConfirmed] = useState(false);
  const [aiConfirmed, setAiConfirmed] = useState(false);
  const canContinue = ageConfirmed && aiConfirmed;

  return (
    <div className="flex min-h-dvh flex-col justify-between bg-[radial-gradient(circle_at_50%_0%,rgba(225,29,72,0.28),#0A0A0F_55%)] px-6 pt-[calc(env(safe-area-inset-top)+2rem)] pb-[calc(env(safe-area-inset-bottom)+2rem)] text-white max-w-lg mx-auto">
      <main className="space-y-5">
        <header className="flex h-16 w-16 items-center justify-center rounded-3xl bg-wine-soft backdrop-blur-md border border-wine/35 shadow-[0_0_32px_rgba(225,29,72,0.3)]">
          <LogoMark size={36} variant="white" />
        </header>

        <div>
          <span className="rounded-full bg-wine-soft px-3 py-1 text-xs font-semibold tracking-wider uppercase text-wine-light border border-wine/30">
            Factual Wine Intelligence
          </span>
          <h1 className="mt-3 text-4xl font-serif font-semibold tracking-tight text-white">WineLM</h1>
          <p className="mt-2 text-base text-zinc-300 leading-relaxed font-light">
            Photograph a bottle label to instantly discover serving temperatures, glassware recommendations, flavor structures, and food pairings.
          </p>
        </div>

        {/* Apple Guideline 5.1.2(i) AI Transparency & Privacy Disclosure */}
        <section
          className="space-y-3 rounded-[28px] bg-surface p-5 text-xs leading-relaxed border border-white/10 shadow-xl"
          aria-label="Privacy and AI Disclosure"
        >
          <h2 className="text-sm font-bold text-white">Privacy &amp; AI Processing</h2>
          <p className="text-zinc-300">
            When you scan a wine label, your bottle photo is sent securely to{' '}
            <strong className="text-white">Google Gemini</strong> (a third-party AI service) strictly to read printed label text. We never sell your photos or data, and you can revoke AI processing anytime in Settings.
          </p>
          <p className="text-zinc-400">
            Optional account. No ads.{' '}
            <a
              className="underline underline-offset-4 text-wine-light font-medium hover:text-white rounded-xs"
              href={PRIVACY_URL}
              target="_blank"
              rel="noreferrer"
            >
              Privacy Policy
            </a>{' '}
            ·{' '}
            <a
              className="underline underline-offset-4 text-wine-light font-medium hover:text-white rounded-xs"
              href={TERMS_URL}
              target="_blank"
              rel="noreferrer"
            >
              Terms
            </a>
          </p>

          <div className="space-y-2.5 pt-2 border-t border-white/10">
            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={ageConfirmed}
                onChange={(e) => setAgeConfirmed(e.target.checked)}
                className="mt-0.5 h-5 w-5 shrink-0 rounded accent-wine"
              />
              <span className="text-xs text-zinc-200 leading-snug">
                I'm of legal drinking age where I live.
              </span>
            </label>

            <label className="flex items-start gap-3 cursor-pointer">
              <input
                type="checkbox"
                checked={aiConfirmed}
                onChange={(e) => setAiConfirmed(e.target.checked)}
                className="mt-0.5 h-5 w-5 shrink-0 rounded accent-wine"
              />
              <span className="text-xs text-zinc-200 leading-snug">
                I allow WineLM to send my label photos to Google Gemini to extract wine facts.
              </span>
            </label>
          </div>
        </section>
      </main>

      <footer className="space-y-3 pt-6">
        <button
          type="button"
          disabled={!canContinue}
          className="flex min-h-14 w-full items-center justify-center rounded-2xl bg-wine px-6 py-4 text-base font-bold text-white shadow-[0_8px_28px_rgba(225,29,72,0.45)] transition-all active:scale-[0.98] hover:bg-wine-dark focus-visible:ring-2 focus-visible:ring-white disabled:opacity-40 disabled:shadow-none"
          onClick={async () => {
            await giveConsent(true);
            onDone();
          }}
        >
          Agree &amp; continue
        </button>
        <p className="text-center text-[11px] text-zinc-500">Enjoy responsibly.</p>
      </footer>
    </div>
  );
}
