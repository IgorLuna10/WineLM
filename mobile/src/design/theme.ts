/**
 * Wine-type adaptive color theme (§8.2).
 * Used on Result hero, bottle cards, and share cards so every bottle feels alive
 * with its real color identity while maintaining dark-mode contrast.
 */

export interface WineTypeTheme {
  key: string;
  label: string;
  from: string;
  to: string;
  accent: string;
  dot: string;
  badgeBg: string;
  badgeBorder: string;
}

export const WINE_TYPE_THEMES: Record<string, WineTypeTheme> = {
  red: {
    key: 'red',
    label: 'Red',
    from: '#5B0F26',
    to: '#2A0813',
    accent: '#E8557B',
    dot: '#E8557B',
    badgeBg: 'rgba(232, 85, 123, 0.16)',
    badgeBorder: 'rgba(232, 85, 123, 0.34)',
  },
  white: {
    key: 'white',
    label: 'White',
    from: '#4A4220',
    to: '#221F10',
    accent: '#EBD36E',
    dot: '#EBD36E',
    badgeBg: 'rgba(235, 211, 110, 0.15)',
    badgeBorder: 'rgba(235, 211, 110, 0.32)',
  },
  rose: {
    key: 'rose',
    label: 'Rosé',
    from: '#6B2C3E',
    to: '#2E1520',
    accent: '#FF9BAE',
    dot: '#FF9BAE',
    badgeBg: 'rgba(255, 155, 174, 0.16)',
    badgeBorder: 'rgba(255, 155, 174, 0.34)',
  },
  sparkling: {
    key: 'sparkling',
    label: 'Sparkling',
    from: '#4B4630',
    to: '#1E1C14',
    accent: '#F3E3A0',
    dot: '#F3E3A0',
    badgeBg: 'rgba(243, 227, 160, 0.16)',
    badgeBorder: 'rgba(243, 227, 160, 0.35)',
  },
  sweet: {
    key: 'sweet',
    label: 'Sweet',
    from: '#5A3A12',
    to: '#25170A',
    accent: '#F2A63B',
    dot: '#F2A63B',
    badgeBg: 'rgba(242, 166, 59, 0.16)',
    badgeBorder: 'rgba(242, 166, 59, 0.34)',
  },
  dessert: {
    key: 'sweet',
    label: 'Dessert',
    from: '#5A3A12',
    to: '#25170A',
    accent: '#F2A63B',
    dot: '#F2A63B',
    badgeBg: 'rgba(242, 166, 59, 0.16)',
    badgeBorder: 'rgba(242, 166, 59, 0.34)',
  },
  fortified: {
    key: 'fortified',
    label: 'Fortified',
    from: '#4A2515',
    to: '#1F0F09',
    accent: '#D98A5B',
    dot: '#D98A5B',
    badgeBg: 'rgba(217, 138, 91, 0.16)',
    badgeBorder: 'rgba(217, 138, 91, 0.34)',
  },
  unknown: {
    key: 'unknown',
    label: 'Wine',
    from: '#2A2226',
    to: '#161115',
    accent: '#B9A9AD',
    dot: '#B9A9AD',
    badgeBg: 'rgba(185, 169, 173, 0.14)',
    badgeBorder: 'rgba(185, 169, 173, 0.28)',
  },
};

export function getWineTheme(wineType?: string | null): WineTypeTheme {
  const key = (wineType || 'unknown').toLowerCase().trim();
  return WINE_TYPE_THEMES[key] ?? WINE_TYPE_THEMES.unknown;
}
