import { Preferences } from '@capacitor/preferences';

const CONSENT_V2_KEY = 'consent_v2';
const AI_CONSENT_KEY = 'ai_processing_consent';

/**
 * Returns true if the user has completed v2 onboarding consent (18+ drinking age + AI disclosure).
 * Per Apple Guideline 5.1.2(i) (§11.3), existing consent_v1 users are re-prompted for consent_v2.
 */
export const hasConsent = async (): Promise<boolean> => {
  const res = await Preferences.get({ key: CONSENT_V2_KEY });
  return res.value === 'yes';
};

export const giveConsent = async (aiEnabled = true): Promise<void> => {
  await Preferences.set({ key: CONSENT_V2_KEY, value: 'yes' });
  await Preferences.set({ key: AI_CONSENT_KEY, value: aiEnabled ? 'yes' : 'no' });
};

export const hasAiConsent = async (): Promise<boolean> => {
  const res = await Preferences.get({ key: AI_CONSENT_KEY });
  // Default true once consent_v2 is granted unless explicitly revoked by the user
  if (res.value === null || res.value === undefined) {
    return true;
  }
  return res.value === 'yes';
};

export const setAiConsent = async (enabled: boolean): Promise<void> => {
  await Preferences.set({ key: AI_CONSENT_KEY, value: enabled ? 'yes' : 'no' });
};
