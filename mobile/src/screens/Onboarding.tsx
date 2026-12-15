import { giveConsent } from '../lib/consent';
import { PRIVACY_URL } from '../lib/config';
import { LogoMark } from '../components/Logo';

export default function Onboarding({ onDone }: { onDone: () => void }) {
  return (
    <div className="flex min-h-dvh flex-col justify-between bg-[radial-gradient(circle_at_50%_0%,rgba(225,29,72,0.28),#0A0A0F_55%)] px-6 pt-[calc(env(safe-area-inset-top)+2rem)] pb-[calc(env(safe-area-inset-bottom)+2rem)] text-white max-w-lg mx-auto">
      <main className="space-y-6">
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

        <section className="space-y-3 rounded-[28px] bg-surface p-5 text-xs leading-relaxed border border-white/10 shadow-xl" aria-label="Privacy Disclosure">
          <h2 className="text-sm font-bold text-white">Privacy &amp; AI Transparency</h2>
          <p className="text-zinc-300">
            Your bottle photos are transmitted securely and analyzed with computer vision purely to extract label facts and terroir data.
          </p>
          <p className="text-zinc-300">
            Accounts optional. No ads. We never sell your photos or data.{' '}
            <a
              className="underline underline-offset-4 text-wine-light font-medium hover:text-white rounded-xs"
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
          className="flex min-h-14 w-full items-center justify-center rounded-2xl bg-wine px-6 py-4 text-base font-bold text-white shadow-[0_8px_28px_rgba(225,29,72,0.45)] transition-all active:scale-[0.98] hover:bg-wine-dark focus-visible:ring-2 focus-visible:ring-white"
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
