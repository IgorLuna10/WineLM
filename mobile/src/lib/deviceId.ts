import { Preferences } from '@capacitor/preferences';
import { v4 as uuid } from 'uuid';
import { secureStorage } from '../auth/secureStorage';

const DEVICE_ID_KEY = 'device_id';

/**
 * Returns the persistent install device UUID, backed by iOS Keychain via secureStorage (§3.3).
 * Automatically migrates any pre-existing ID from Capacitor Preferences.
 */
export async function getDeviceId(): Promise<string> {
  const existing = await secureStorage.getItem(DEVICE_ID_KEY);
  if (existing) return existing;

  const legacy = await Preferences.get({ key: DEVICE_ID_KEY });
  if (legacy.value) {
    await secureStorage.setItem(DEVICE_ID_KEY, legacy.value);
    return legacy.value;
  }

  const id = uuid();
  await secureStorage.setItem(DEVICE_ID_KEY, id);
  return id;
}
