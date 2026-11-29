import { giveConsent } from '../lib/consent';
import { PRIVACY_URL } from '../lib/config';
import { LogoMark } from '../components/Logo';

export default function Onboarding({ onDone }: { onDone: () => void }) {
  return (
    <div className="flex min-h-dvh flex-col justify-between bg-gradient-to-b from-stone-900 via-[#500c1e] to-wine px-6 pt-[calc(env(safe-area-inset-top)+2rem)] pb-[calc(env(safe-area-inset-bottom)+2rem)] text-white max-w-lg mx-auto">
      <main className="space-y-6">
        <header className="flex h-16 w-16 items-center justify-center rounded-3xl bg-white/10 backdrop-blur-md border border-white/20 shadow-lg">
          <LogoMark size={36} variant="white" />
        </header>

        <div>
          <span className="rounded-full bg-white/15 px-3 py-1 text-xs font-semibold tracking-wider uppercase text-rose-200 backdrop-blur-sm border border-white/10">
            Factual Wine Intelligence
          </span>
          <h1 className="mt-3 text-3xl font-serif font-semibold tracking-tight">WineLM</h1>
          <p className="mt-2 text-base text-white/90 leading-relaxed font-light">
            Photograph a bottle label to instantly discover serving temperatures, glassware recommendations, flavor structures, and food pairings.
          </p>
        </div>

        <section className="space-y-3 rounded-3xl bg-white/10 p-5 text-xs leading-relaxed backdrop-blur-md border border-white/15 shadow-xs" aria-label="Privacy Disclosure">
          <h2 className="text-sm font-bold text-white">Privacy &amp; AI Transparency</h2>
          <p className="text-white/85">
            Your bottle photos are transmitted securely and analyzed with computer vision purely to extract label facts and terroir data.
          </p>
          <p className="text-white/85">
            We never sell your photos, monetize your scans, or use your identity for advertising.{' '}
            <a
              className="underline underline-offset-4 text-white font-medium hover:text-rose-200 focus-visible:ring-1 focus-visible:ring-white rounded-xs"
              href={PRIVACY_URL}
              target="_blank"
              rel="noreferrer"
            >
              Read full privacy policy
            </a>
          </p>
        </section>
      </main>

      <footer className="pt-6">
        <button
          type="button"
          className="flex min-h-14 w-full items-center justify-center rounded-2xl bg-white px-6 py-4 text-base font-bold text-wine shadow-xl transition-all active:scale-[0.98] hover:bg-rose-50 focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2"
          onClick={async () => {
            await giveConsent();
            onDone();
          }}
        >
          Agree &amp; continue
        </button>
      </footer>
    </div>
  );
}
