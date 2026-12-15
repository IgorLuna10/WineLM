import { Capacitor } from '@capacitor/core';
import type { CellarBottleResponse } from '../api/client';

export interface ScheduledReminder {
  id: number;
  bottleId: string;
  fireAt: Date;
  kind: 'ready' | 'peak' | 'final';
  title: string;
  body: string;
}

function stableHashId(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return Math.abs(h % 2_000_000_000) + 1;
}

/**
 * Computes deterministic drink-window local notifications (F06, §7 & §B):
 * Fires at 18:00 local time on Jan 5 of drink_from_year (ready), peak_year (peak),
 * and drink_to_year (final year). Capped at 3 active bottles on Free, 50 total notifications.
 */
export function computeDrinkReminders(
  bottles: CellarBottleResponse[],
  options: { maxBottles: number; now?: Date } = { maxBottles: 3 }
): ScheduledReminder[] {
  const now = options.now ?? new Date();
  const eligible = bottles
    .filter((b) => (b.status ?? 'in_cellar') === 'in_cellar' && (b as CellarBottleResponse & { remind?: boolean }).remind)
    .slice(0, options.maxBottles);

  const out: ScheduledReminder[] = [];
  for (const b of eligible) {
    const label = [b.vintage, b.canonical_producer, b.canonical_wine_name]
      .filter(Boolean)
      .join(' ');

    const milestones: Array<{ year?: number | null; kind: 'ready' | 'peak' | 'final'; title: string; body: string }> = [
      {
        year: b.drink_from_year,
        kind: 'ready',
        title: 'Ready to drink',
        body: `Your ${label} is ready to drink.`,
      },
      {
        year: b.peak_year,
        kind: 'peak',
        title: 'Entering peak window',
        body: `Your ${label} is approaching its peak window.`,
      },
      {
        year: b.drink_to_year,
        kind: 'final',
        title: 'Final year of drink window',
        body: `Last year of its window: ${label}. Time to open it?`,
      },
    ];

    for (const m of milestones) {
      if (!m.year) continue;
      const fireAt = new Date(m.year, 0, 5, 18, 0, 0, 0); // Jan 5, 18:00 local
      if (fireAt.getTime() <= now.getTime()) continue;
      out.push({
        id: stableHashId(`${b.id}:${m.kind}:${m.year}`),
        bottleId: b.id,
        fireAt,
        kind: m.kind,
        title: m.title,
        body: m.body,
      });
    }
  }

  return out
    .sort((a, b) => a.fireAt.getTime() - b.fireAt.getTime())
    .slice(0, 50);
}

/** Syncs computed drink-window reminders with Capacitor LocalNotifications on iOS. */
export async function syncCellarReminders(
  bottles: CellarBottleResponse[],
  maxBottles: number
): Promise<number> {
  const reminders = computeDrinkReminders(bottles, { maxBottles });
  if (!Capacitor.isNativePlatform()) return reminders.length;

  const plugins = (Capacitor as unknown as { Plugins?: Record<string, unknown> }).Plugins;
  const ln = plugins?.LocalNotifications as
    | {
        requestPermissions(): Promise<{ display?: string }>;
        schedule(opts: { notifications: unknown[] }): Promise<void>;
      }
    | undefined;
  if (!ln || typeof ln.schedule !== 'function' || reminders.length === 0) return 0;

  const perm = await ln.requestPermissions();
  if (perm?.display !== 'granted') return 0;

  await ln.schedule({
    notifications: reminders.map((r) => ({
      id: r.id,
      title: r.title,
      body: r.body,
      schedule: { at: r.fireAt },
      extra: { bottleId: r.bottleId },
    })),
  });
  return reminders.length;
}
