import { Capacitor } from '@capacitor/core';
import { REVENUECAT_IOS_KEY } from '../lib/config';

export interface StorePackage {
  identifier: '$rc_annual' | '$rc_monthly' | string;
  productId: string;
  title: string;
  priceString: string;
  monthlyEquivalent?: string;
  periodLabel: string;
  trialEligible: boolean;
  trialLabel?: string;
  raw?: unknown;
}

interface NativePurchasesPlugin {
  configure(opts: { apiKey: string; appUserID?: string }): Promise<void>;
  logIn(opts: { appUserID: string }): Promise<unknown>;
  logOut(): Promise<unknown>;
  getOfferings(): Promise<{
    current?: {
      availablePackages?: Array<{
        identifier: string;
        product: {
          identifier: string;
          title: string;
          priceString: string;
          price: number;
          currencyCode?: string;
          introPrice?: { periodNumberOfUnits?: number; periodUnit?: string; price?: number } | null;
        };
      }>;
    };
  }>;
  purchasePackage(opts: { aPackage: unknown }): Promise<unknown>;
  restorePurchases(): Promise<unknown>;
}

function getNativePurchases(): NativePurchasesPlugin | null {
  if (!Capacitor.isNativePlatform()) return null;
  const plugins = (Capacitor as unknown as { Plugins?: Record<string, unknown> }).Plugins;
  const plugin = plugins?.Purchases as NativePurchasesPlugin | undefined;
  if (plugin && typeof plugin.configure === 'function') {
    return plugin;
  }
  return null;
}

let configured = false;

export async function configurePurchases(): Promise<void> {
  if (configured || !REVENUECAT_IOS_KEY) return;
  const native = getNativePurchases();
  if (!native) return;
  try {
    await native.configure({ apiKey: REVENUECAT_IOS_KEY });
    configured = true;
  } catch {
    // Non-fatal in simulator / preview
  }
}

export async function logInPurchases(userId: string): Promise<void> {
  const native = getNativePurchases();
  if (!native || !configured) return;
  try {
    await native.logIn({ appUserID: userId });
  } catch {
    // Non-fatal
  }
}

export async function logOutPurchases(): Promise<void> {
  const native = getNativePurchases();
  if (!native || !configured) return;
  try {
    await native.logOut();
  } catch {
    // Non-fatal
  }
}

export async function fetchStorePackages(): Promise<StorePackage[]> {
  const native = getNativePurchases();
  if (native && configured) {
    const offerings = await native.getOfferings();
    const pkgs = offerings?.current?.availablePackages ?? [];
    if (pkgs.length > 0) {
      return pkgs.map((p) => {
        const isAnnual = p.identifier === '$rc_annual' || p.product.identifier.includes('annual');
        const hasFreeTrial = Boolean(p.product.introPrice && (p.product.introPrice.price ?? 0) === 0);
        const monthlyEq =
          isAnnual && p.product.price > 0
            ? `${(p.product.price / 12).toFixed(2)} ${p.product.currencyCode ?? ''}/mo`.trim()
            : undefined;
        return {
          identifier: p.identifier,
          productId: p.product.identifier,
          title: isAnnual ? 'Annual' : 'Monthly',
          priceString: p.product.priceString,
          monthlyEquivalent: monthlyEq,
          periodLabel: isAnnual ? 'year' : 'month',
          trialEligible: isAnnual && hasFreeTrial,
          trialLabel: isAnnual && hasFreeTrial ? '7-day free trial' : undefined,
          raw: p,
        };
      });
    }
  }

  // Local preview / TestFlight sandbox fallback when StoreKit plugin isn't loaded on web
  return [
    {
      identifier: '$rc_annual',
      productId: 'com.igorluna.winelm.plus.annual',
      title: 'Annual',
      priceString: '€29.99',
      monthlyEquivalent: '€2.50/mo',
      periodLabel: 'year',
      trialEligible: true,
      trialLabel: '7-day free trial',
    },
    {
      identifier: '$rc_monthly',
      productId: 'com.igorluna.winelm.plus.monthly',
      title: 'Monthly',
      priceString: '€3.99',
      periodLabel: 'month',
      trialEligible: false,
    },
  ];
}

export async function purchaseStorePackage(pkg: StorePackage): Promise<'purchased' | 'cancelled'> {
  const native = getNativePurchases();
  if (!native || !pkg.raw) {
    throw new Error('In-App Purchases require the iOS App Store build.');
  }
  try {
    await native.purchasePackage({ aPackage: pkg.raw });
    return 'purchased';
  } catch (e: unknown) {
    const err = e as { userCancelled?: boolean; code?: string | number; message?: string };
    if (err?.userCancelled || err?.code === 1 || err?.code === 'PURCHASE_CANCELLED') {
      return 'cancelled';
    }
    throw new Error(err?.message || 'Purchase could not be completed. Please try again.');
  }
}

export async function restoreStorePurchases(): Promise<void> {
  const native = getNativePurchases();
  if (!native) {
    throw new Error('Restore Purchases is available in the iOS app.');
  }
  await native.restorePurchases();
}
