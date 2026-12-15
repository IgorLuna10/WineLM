import { useEffect, useState } from 'react';
import { PRIVACY_URL, TERMS_URL } from '../lib/config';
import { trackEvent } from '../lib/analytics';
import {
  fetchStorePackages,
  purchaseStorePackage,
  restoreStorePurchases,
  type StorePackage,
} from './purchases';

interface PaywallProps {
  isOpen: boolean;
  source?: string;
  isPlus: boolean;
  isSignedIn: boolean;
  onRequireSignIn: () => Promise<boolean>;
  onSynced: () => Promise<void>;
  onClose: () => void;
}

const BENEFITS = [
  {
    title: 'Scan freely',
    detail: 'Generous monthly scans for your cellar and wine shop visits (fair use applies).',
  },
  {
    title: 'Unlimited cellar & label photos',
    detail: 'Track every bottle with full-resolution front and back label photos.',
  },
  {
    title: 'Peak-window reminders',
    detail: 'Know the exact year to open every bottle at its best.',
  },
  {
    title: 'Tonight: what to open',
    detail: 'Deterministic dish-to-cellar matching based on structure and readiness.',
  },
  {
    title: 'Export & cellar insights',
    detail: 'Full tasting journal, cellar charts, and CSV / JSON exports.',
  },
];

export default function Paywall({
  isOpen,
  source,
  isPlus,
  isSignedIn,
  onRequireSignIn,
  onSynced,
  onClose,
}: PaywallProps) {
  const [packages, setPackages] = useState<StorePackage[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedId, setSelectedId] = useState<string>('$rc_annual');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    void trackEvent('paywall_view', { source: source ?? 'direct' });
    let alive = true;
    setLoading(true);
    setError(null);
    setNotice(null);
    fetchStorePackages()
      .then((pkgs) => {
        if (!alive) return;
        setPackages(pkgs);
        const annual = pkgs.find((p) => p.identifier === '$rc_annual');
        setSelectedId(annual ? annual.identifier : pkgs[0]?.identifier ?? '$rc_annual');
      })
      .catch(() => {
        if (alive) setError('Could not load subscription plans. Check your connection and try again.');
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [isOpen]);

  if (!isOpen) return null;

  const selectedPkg = packages.find((p) => p.identifier === selectedId) ?? packages[0];

  async function handlePurchase() {
    if (!selectedPkg || busy) return;
    setError(null);
    setNotice(null);

    if (!isSignedIn) {
      const authed = await onRequireSignIn();
      if (!authed) return;
    }

    setBusy(true);
    try {
      const outcome = await purchaseStorePackage(selectedPkg);
      if (outcome === 'purchased') {
        void trackEvent('purchase_success', { package: selectedPkg.identifier });
        await onSynced();
        onClose();
      } else if (outcome === 'cancelled') {
        void trackEvent('purchase_cancel', { package: selectedPkg.identifier });
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Purchase failed. Please try again.');
    } finally {
      setBusy(false);
    }
  }

  async function handleRestore() {
    if (busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      void trackEvent('restore_tap');
      await restoreStorePurchases();
      await onSynced();
      void trackEvent('restore_success');
      setNotice('Purchases restored.');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not restore purchases.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="paywall-title"
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/80 backdrop-blur-md p-4 overflow-y-auto"
    >
      <div className="relative w-full max-w-md rounded-[30px] bg-surface border border-white/12 p-6 shadow-2xl space-y-5 max-h-[92dvh] overflow-y-auto">
        {/* Immediate visible close button top-left (§6.4) */}
        <div className="flex items-center justify-between">
          <button
            type="button"
            onClick={onClose}
            aria-label="Close paywall"
            className="flex h-9 w-9 items-center justify-center rounded-full bg-white/10 text-zinc-200 hover:bg-white/15"
          >
            ✕
          </button>
          <span className="rounded-full bg-amber-500/15 border border-amber-400/30 px-3 py-1 text-[11px] font-semibold text-amber-200">
            WineLM Plus
          </span>
        </div>

        {/* Hero */}
        <div className="rounded-[24px] bg-[radial-gradient(circle_at_50%_0%,rgba(225,29,72,0.35),#14141D_75%)] border border-wine/25 p-5 text-center space-y-1.5">
          <h2 id="paywall-title" className="text-2xl font-serif font-semibold text-white">
            WineLM Plus
          </h2>
          <p className="text-sm text-zinc-300">
            Know every bottle. Drink it at its best.
          </p>
        </div>

        {isPlus ? (
          <div className="rounded-2xl bg-emerald-500/15 border border-emerald-500/30 p-4 text-center space-y-2">
            <p className="text-sm font-semibold text-emerald-300">You already have WineLM Plus</p>
            <p className="text-xs text-zinc-300">
              Manage or cancel your subscription anytime in iOS Settings → Apple Account → Subscriptions.
            </p>
          </div>
        ) : (
          <>
            {/* 5 Benefits */}
            <ul className="space-y-2.5 text-xs">
              {BENEFITS.map((b) => (
                <li key={b.title} className="flex items-start gap-2.5">
                  <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-wine-soft text-wine-light border border-wine/30 text-[10px] font-bold">
                    ✓
                  </span>
                  <div>
                    <p className="font-semibold text-white">{b.title}</p>
                    <p className="text-zinc-400 leading-relaxed">{b.detail}</p>
                  </div>
                </li>
              ))}
            </ul>

            {/* Plan Cards */}
            {loading ? (
              <div className="grid grid-cols-2 gap-2.5" aria-label="Loading plans">
                <div className="h-28 rounded-2xl bg-surface-2 animate-pulse border border-white/8" />
                <div className="h-28 rounded-2xl bg-surface-2 animate-pulse border border-white/8" />
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-2.5" role="radiogroup" aria-label="Subscription plans">
                {packages.map((pkg) => {
                  const selected = pkg.identifier === selectedPkg?.identifier;
                  const isAnnual = pkg.identifier === '$rc_annual';
                  return (
                    <button
                      key={pkg.identifier}
                      type="button"
                      role="radio"
                      aria-checked={selected}
                      onClick={() => setSelectedId(pkg.identifier)}
                      className={`relative flex flex-col justify-between rounded-2xl border p-3.5 text-left transition-all ${
                        selected
                          ? 'bg-wine-soft border-wine shadow-[0_0_20px_rgba(225,29,72,0.25)]'
                          : 'bg-surface-2 border-white/10 hover:border-white/20'
                      }`}
                    >
                      {isAnnual && (
                        <span className="self-start rounded-full bg-amber-400/20 border border-amber-400/35 px-2 py-0.5 text-[10px] font-bold text-amber-200">
                          Best value · Save 37%
                        </span>
                      )}
                      <div className="mt-2">
                        <p className="text-xs font-semibold text-zinc-300">{pkg.title}</p>
                        <p className="mt-0.5 text-lg font-bold tabular-nums text-white">
                          {pkg.priceString}
                          <span className="text-xs font-normal text-zinc-400">/{pkg.periodLabel}</span>
                        </p>
                        {pkg.monthlyEquivalent && (
                          <p className="text-[11px] text-zinc-400 tabular-nums">{pkg.monthlyEquivalent}</p>
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>
            )}

            {error && (
              <p role="alert" className="rounded-xl bg-rose-950/60 border border-rose-500/30 p-3 text-xs text-rose-200">
                {error}
              </p>
            )}
            {notice && (
              <p role="status" className="rounded-xl bg-emerald-500/15 border border-emerald-500/30 p-3 text-xs text-emerald-200">
                {notice}
              </p>
            )}

            {/* Trial-aware CTA & mandatory Apple 3.1.2 renewal disclosure */}
            <div className="space-y-2">
              <button
                type="button"
                disabled={busy || loading || !selectedPkg}
                onClick={handlePurchase}
                className="flex min-h-13 w-full items-center justify-center rounded-2xl bg-wine px-4 py-3.5 text-sm font-bold text-white shadow-[0_8px_28px_rgba(225,29,72,0.45)] hover:bg-wine-dark active:scale-[0.98] disabled:opacity-50"
              >
                {busy
                  ? 'Processing…'
                  : selectedPkg?.trialEligible
                    ? 'Start free trial'
                    : 'Continue'}
              </button>
              {selectedPkg && (
                <p className="text-center text-[11px] text-zinc-400 leading-relaxed">
                  {selectedPkg.trialEligible
                    ? `7 days free, then ${selectedPkg.priceString}/${selectedPkg.periodLabel}. Auto-renews. Cancel anytime in iOS Settings.`
                    : `${selectedPkg.priceString}/${selectedPkg.periodLabel}. Auto-renews. Cancel anytime in iOS Settings.`}
                </p>
              )}
            </div>
          </>
        )}

        {/* Mandatory Footer (§6.4 & §6.6) */}
        <footer className="flex items-center justify-center gap-3 pt-2 border-t border-white/10 text-[11px] text-zinc-400">
          <button
            type="button"
            disabled={busy}
            onClick={handleRestore}
            className="underline underline-offset-2 hover:text-white"
          >
            Restore purchases
          </button>
          <span aria-hidden="true">·</span>
          <a href={TERMS_URL} target="_blank" rel="noreferrer" className="underline underline-offset-2 hover:text-white">
            Terms
          </a>
          <span aria-hidden="true">·</span>
          <a href={PRIVACY_URL} target="_blank" rel="noreferrer" className="underline underline-offset-2 hover:text-white">
            Privacy
          </a>
        </footer>
      </div>
    </div>
  );
}
