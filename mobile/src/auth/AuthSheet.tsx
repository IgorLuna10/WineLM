import { useEffect, useState } from 'react';
import { PRIVACY_URL, TERMS_URL } from '../lib/config';

interface AuthSheetProps {
  isOpen: boolean;
  reason?: string;
  onClose: () => void;
  onAppleSignIn: () => Promise<void>;
  onSendOtp: (email: string) => Promise<void>;
  onVerifyOtp: (email: string, code: string) => Promise<void>;
}

export default function AuthSheet({
  isOpen,
  reason,
  onClose,
  onAppleSignIn,
  onSendOtp,
  onVerifyOtp,
}: AuthSheetProps) {
  const [step, setStep] = useState<'choose' | 'email' | 'otp'>('choose');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resendCooldown, setResendCooldown] = useState(0);

  useEffect(() => {
    if (!isOpen) {
      setStep('choose');
      setEmail('');
      setCode('');
      setError(null);
      setBusy(false);
      setResendCooldown(0);
    }
  }, [isOpen]);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const t = setTimeout(() => setResendCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearTimeout(t);
  }, [resendCooldown]);

  if (!isOpen) return null;

  async function handleApple() {
    setBusy(true);
    setError(null);
    try {
      await onAppleSignIn();
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not sign in with Apple.');
    } finally {
      setBusy(false);
    }
  }

  async function handleSendOtp() {
    const trimmed = email.trim();
    if (!trimmed || !trimmed.includes('@')) {
      setError('Enter a valid email address.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onSendOtp(trimmed);
      setStep('otp');
      setResendCooldown(60);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not send code.');
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyOtp() {
    const clean = code.replace(/\D/g, '');
    if (clean.length !== 6) {
      setError('Enter the 6-digit code from your email.');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onVerifyOtp(email.trim(), clean);
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Invalid or expired code.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="auth-sheet-title"
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/75 backdrop-blur-md p-4"
    >
      <div className="w-full max-w-md rounded-[28px] bg-surface border border-white/12 p-6 shadow-2xl space-y-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="auth-sheet-title" className="text-xl font-serif font-semibold text-white">
              Sign in to WineLM
            </h2>
            <p className="mt-1 text-xs text-zinc-400 leading-relaxed">
              {reason || 'Keep your cellar safe and in sync across devices. No passwords, no ads.'}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close sign in"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white/10 text-zinc-300 hover:bg-white/15"
          >
            ✕
          </button>
        </div>

        {error && (
          <div role="alert" className="rounded-2xl bg-rose-950/60 border border-rose-500/30 p-3 text-xs text-rose-200">
            {error}
          </div>
        )}

        {step === 'choose' && (
          <div className="space-y-3">
            <button
              type="button"
              disabled={busy}
              onClick={handleApple}
              className="flex min-h-12 w-full items-center justify-center gap-2 rounded-2xl bg-white px-4 py-3 text-sm font-semibold text-black transition-all active:scale-[0.98] disabled:opacity-50"
            >
              <span aria-hidden="true"></span>
              <span>{busy ? 'Signing in…' : 'Continue with Apple'}</span>
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                setError(null);
                setStep('email');
              }}
              className="flex min-h-12 w-full items-center justify-center rounded-2xl border border-white/15 bg-surface-2 px-4 py-3 text-sm font-semibold text-white hover:bg-white/10 transition-all active:scale-[0.98]"
            >
              Continue with email
            </button>
          </div>
        )}

        {step === 'email' && (
          <div className="space-y-3">
            <label className="block">
              <span className="text-xs font-semibold text-zinc-400">Email address</span>
              <input
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="mt-1.5 w-full rounded-2xl border border-white/12 bg-surface-2 px-4 py-3 text-sm text-white placeholder:text-zinc-500 focus:border-wine focus:outline-none"
              />
            </label>
            <p className="text-[11px] text-zinc-400">
              We'll email you a 6-digit one-time code. No password required.
            </p>
            <div className="flex gap-2 pt-1">
              <button
                type="button"
                onClick={() => setStep('choose')}
                className="flex-1 rounded-2xl border border-white/12 bg-surface-2 py-3 text-xs font-semibold text-zinc-300"
              >
                Back
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleSendOtp}
                className="flex-1 rounded-2xl bg-wine py-3 text-xs font-semibold text-white shadow-[0_6px_18px_rgba(225,29,72,0.35)] disabled:opacity-50"
              >
                {busy ? 'Sending…' : 'Send code'}
              </button>
            </div>
          </div>
        )}

        {step === 'otp' && (
          <div className="space-y-3">
            <p className="text-xs text-zinc-300">
              Enter the 6-digit code sent to <span className="font-semibold text-white">{email}</span>
            </p>
            <input
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
              placeholder="000000"
              aria-label="6-digit verification code"
              className="w-full rounded-2xl border border-white/12 bg-surface-2 px-4 py-3.5 text-center font-mono text-2xl tracking-[0.4em] text-white placeholder:text-zinc-600 focus:border-wine focus:outline-none"
            />
            <div className="flex items-center justify-between text-xs">
              <button
                type="button"
                onClick={() => setStep('email')}
                className="text-zinc-400 hover:text-white underline underline-offset-2"
              >
                Change email
              </button>
              <button
                type="button"
                disabled={busy || resendCooldown > 0}
                onClick={handleSendOtp}
                className="text-wine-light disabled:text-zinc-500 font-semibold"
              >
                {resendCooldown > 0 ? `Resend in ${resendCooldown}s` : 'Resend code'}
              </button>
            </div>
            <button
              type="button"
              disabled={busy || code.length !== 6}
              onClick={handleVerifyOtp}
              className="flex min-h-12 w-full items-center justify-center rounded-2xl bg-wine py-3 text-sm font-semibold text-white shadow-[0_6px_18px_rgba(225,29,72,0.35)] disabled:opacity-50"
            >
              {busy ? 'Verifying…' : 'Verify & sign in'}
            </button>
          </div>
        )}

        <p className="pt-2 border-t border-white/10 text-center text-[11px] text-zinc-500">
          By continuing you agree to our{' '}
          <a href={TERMS_URL} target="_blank" rel="noreferrer" className="underline text-zinc-300">
            Terms
          </a>{' '}
          and{' '}
          <a href={PRIVACY_URL} target="_blank" rel="noreferrer" className="underline text-zinc-300">
            Privacy Policy
          </a>
          .
        </p>
      </div>
    </div>
  );
}
