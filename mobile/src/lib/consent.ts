import { Preferences } from '@capacitor/preferences';

export const hasConsent = async (): Promise<boolean> => {
  const res = await Preferences.get({ key: 'consent_v1' });
  return res.value === 'yes';
};

export const giveConsent = async (): Promise<void> => {
  await Preferences.set({ key: 'consent_v1', value: 'yes' });
};
