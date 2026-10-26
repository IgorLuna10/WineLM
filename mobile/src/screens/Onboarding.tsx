import { giveConsent } from '../lib/consent';
import { PRIVACY_URL } from '../lib/config';

export default function Onboarding({ onDone }: { onDone: () => void }) {
  return (
    <div className="flex min-h-dvh flex-col justify-center gap-6 bg-wine px-6 pt-[env(safe-area-inset-top)] pb-[env(safe-area-inset-bottom)] text-white">
      <h1 className="text-3xl font-semibold">WineLM</h1>
      <p className="text-base leading-relaxed">
        Photograph the front label of a wine (and the back, if you can) to get its factual fact sheet.
      </p>
      <div className="space-y-3 rounded-2xl bg-white/10 p-4 text-sm leading-relaxed backdrop-blur-sm">
        <p className="font-medium text-white/95">Privacy &amp; AI Disclosure</p>
        <p className="text-white/80">
          Your label photo is transmitted securely to our server and processed using Google's Gemini Vision AI solely to read optical label text.
        </p>
        <p className="text-white/80">
          We never sell your photos, use them for advertising, or track your identity.{' '}
          <a
            className="underline underline-offset-2"
            href={PRIVACY_URL}
            target="_blank"
            rel="noreferrer"
          >
            Privacy policy
          </a>
        </p>
      </div>
      <button
        className="min-h-12 w-full rounded-xl bg-white px-4 py-3 font-semibold text-wine shadow-sm active:opacity-90"
        onClick={async () => {
          await giveConsent();
          onDone();
        }}
      >
        Agree &amp; continue
      </button>
    </div>
  );
}
