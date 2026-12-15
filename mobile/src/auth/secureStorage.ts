import { Capacitor } from '@capacitor/core';
import { Preferences } from '@capacitor/preferences';

/**
 * Keychain-first secure storage adapter for auth tokens & persistent device ID (§3.3).
 *
 * Uses native iOS Keychain when a Capacitor SecureStorage plugin is registered
 * (e.g. @aparajita/capacitor-secure-storage), and falls back cleanly to
 * @capacitor/preferences on web/test environments.
 */
interface NativeSecureStoragePlugin {
  get(opts: { key: string }): Promise<{ value: string | null }>;
  set(opts: { key: string; value: string }): Promise<void>;
  remove(opts: { key: string }): Promise<void>;
}

function getNativeSecureStorage(): NativeSecureStoragePlugin | null {
  if (!Capacitor.isNativePlatform()) return null;
  const plugins = (Capacitor as unknown as { Plugins?: Record<string, unknown> }).Plugins;
  const plugin = (plugins?.SecureStorage ?? plugins?.SecureStoragePlugin) as
    | NativeSecureStoragePlugin
    | undefined;
  if (plugin && typeof plugin.get === 'function' && typeof plugin.set === 'function') {
    return plugin;
  }
  return null;
}

export const secureStorage = {
  async getItem(key: string): Promise<string | null> {
    const native = getNativeSecureStorage();
    if (native) {
      try {
        const res = await native.get({ key });
        if (res?.value != null) return res.value;
      } catch {
        // Key may not exist in Keychain yet; check Preferences migration fallback
      }
    }
    const pref = await Preferences.get({ key });
    return pref.value ?? null;
  },

  async setItem(key: string, value: string): Promise<void> {
    const native = getNativeSecureStorage();
    if (native) {
      try {
        await native.set({ key, value });
        return;
      } catch {
        // Fallback to Preferences if Keychain unavailable
      }
    }
    await Preferences.set({ key, value });
  },

  async removeItem(key: string): Promise<void> {
    const native = getNativeSecureStorage();
    if (native) {
      try {
        await native.remove({ key });
      } catch {
        // Ignore missing Keychain entry
      }
    }
    await Preferences.remove({ key });
  },
};
