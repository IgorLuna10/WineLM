import { Capacitor } from '@capacitor/core';
import { getSupabaseClient } from './supabase';

export interface AppleSignInResult {
  displayName?: string;
  authorizationCode?: string;
}

interface NativeApplePlugin {
  authorize(options: {
    clientId?: string;
    redirectURI?: string;
    scopes?: string;
    nonce?: string;
  }): Promise<{
    response: {
      identityToken?: string;
      authorizationCode?: string;
      givenName?: string | null;
      familyName?: string | null;
    };
  }>;
}

/** Generates a random raw nonce and its hex SHA-256 digest for Sign in with Apple (§3.3). */
export async function generateNoncePair(): Promise<{ rawNonce: string; hashedNonce: string }> {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  const rawNonce = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(rawNonce));
  const hashedNonce = Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
  return { rawNonce, hashedNonce };
}

export function isNativeAppleSignInAvailable(): boolean {
  if (!Capacitor.isNativePlatform()) return false;
  const plugins = (Capacitor as unknown as { Plugins?: Record<string, unknown> }).Plugins;
  const plugin = plugins?.SignInWithApple as NativeApplePlugin | undefined;
  return Boolean(plugin && typeof plugin.authorize === 'function');
}

/**
 * Runs the native Sign in with Apple ID-token flow with Supabase Auth.
 * Returns the first-login display name (if Apple provided it) and authorizationCode
 * so the backend can store an encrypted refresh token for Guideline 5.1.1(v) revocation.
 */
export async function performAppleSignIn(): Promise<AppleSignInResult> {
  const supabase = getSupabaseClient();
  if (!supabase) {
    throw new Error('Accounts are not configured yet on this build.');
  }

  const plugins = (Capacitor as unknown as { Plugins?: Record<string, unknown> }).Plugins;
  const applePlugin = plugins?.SignInWithApple as NativeApplePlugin | undefined;
  if (!applePlugin || typeof applePlugin.authorize !== 'function') {
    throw new Error('Sign in with Apple requires the iOS app. You can continue with Email OTP below.');
  }

  const { rawNonce, hashedNonce } = await generateNoncePair();
  const { response } = await applePlugin.authorize({
    clientId: 'com.igorluna.winelm',
    scopes: 'email name',
    nonce: hashedNonce,
  });

  if (!response?.identityToken) {
    throw new Error('Apple Sign-In did not return an identity token.');
  }

  const { error } = await supabase.auth.signInWithIdToken({
    provider: 'apple',
    token: response.identityToken,
    nonce: rawNonce,
  });

  if (error) {
    throw new Error(error.message || 'Could not complete Sign in with Apple.');
  }

  const nameParts = [response.givenName, response.familyName].filter(Boolean);
  return {
    displayName: nameParts.length > 0 ? nameParts.join(' ') : undefined,
    authorizationCode: response.authorizationCode,
  };
}
