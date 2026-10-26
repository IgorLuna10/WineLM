import { Preferences } from '@capacitor/preferences';
import { v4 as uuid } from 'uuid';

export async function getDeviceId(): Promise<string> {
  const { value } = await Preferences.get({ key: 'device_id' });
  if (value) return value;
  const id = uuid();
  await Preferences.set({ key: 'device_id', value: id });
  return id;
}
