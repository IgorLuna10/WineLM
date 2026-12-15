import { Capacitor } from '@capacitor/core';

export type BottleStorage = 'room' | 'cellar' | 'fridge';

export interface ServeStep {
  id: string;
  at: Date;
  timeLabel: string;
  title: string;
  detail: string;
}

export interface ServePlanInput {
  wineTitle: string;
  targetMinC: number;
  targetMaxC: number;
  decantMinutes: number;
  storage: BottleStorage;
  serveAt: Date;
}

const STORAGE_TEMP_C: Record<BottleStorage, number> = {
  room: 21,
  cellar: 13,
  fridge: 5,
};

function formatHHMM(d: Date): string {
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', hour12: false });
}

/**
 * Computes a deterministic serving timeline with honest time ranges (F07, §7).
 * Never pretends false precision — gives realistic fridge/temper/decant windows.
 */
export function computeServeTimeline(input: ServePlanInput): ServeStep[] {
  const { targetMinC, targetMaxC, decantMinutes, storage, serveAt } = input;
  const targetMid = (targetMinC + targetMaxC) / 2;
  const startTemp = STORAGE_TEMP_C[storage];
  const deltaC = startTemp - targetMid; // > 0 means chill needed, < 0 means warm up needed

  const steps: ServeStep[] = [];
  const decantOffsetMin = decantMinutes > 0 ? decantMinutes : 0;

  if (deltaC >= 2.5) {
    // Needs chilling in standard fridge (~4-5°C cooling per 30-40 min initially, slower near target)
    const approxMin = Math.round(Math.max(20, Math.min(180, deltaC * 12)));
    const lowMin = Math.max(15, Math.round(approxMin * 0.85));
    const highMin = Math.round(approxMin * 1.15);
    const rangeText =
      highMin >= 90
        ? `about ${(lowMin / 60).toFixed(1)}–${(highMin / 60).toFixed(1)} h`
        : `about ${lowMin}–${highMin} min`;
    const chillAt = new Date(serveAt.getTime() - (approxMin + Math.min(decantOffsetMin, 30)) * 60_000);
    steps.push({
      id: 'chill',
      at: chillAt,
      timeLabel: formatHHMM(chillAt),
      title: 'Put bottle in the fridge',
      detail: `Chill for ${rangeText} (or 20–30 min in an ice & water bucket) to reach ${targetMinC}–${targetMaxC}°C.`,
    });
  } else if (deltaC <= -2.5) {
    // Coming from fridge/cellar and needs gentle warming
    const approxMin = Math.round(Math.max(15, Math.min(90, Math.abs(deltaC) * 5)));
    const warmAt = new Date(serveAt.getTime() - Math.max(approxMin, decantOffsetMin) * 60_000);
    steps.push({
      id: 'temper',
      at: warmAt,
      timeLabel: formatHHMM(warmAt),
      title: 'Take bottle out to temper',
      detail: `Let warm gently at room temperature (~${approxMin} min) toward ${targetMinC}–${targetMaxC}°C.`,
    });
  }

  if (decantOffsetMin > 0) {
    const decantAt = new Date(serveAt.getTime() - decantOffsetMin * 60_000);
    steps.push({
      id: 'decant',
      at: decantAt,
      timeLabel: formatHHMM(decantAt),
      title: 'Open & decant',
      detail: `Give the wine ~${decantOffsetMin} min of air to open aromatics and soften structure.`,
    });
  }

  steps.push({
    id: 'pour',
    at: serveAt,
    timeLabel: formatHHMM(serveAt),
    title: 'Pour & enjoy',
    detail: `Ideal serving window: ${targetMinC}–${targetMaxC}°C.`,
  });

  return steps.sort((a, b) => a.at.getTime() - b.at.getTime());
}

/** Schedules native local notifications for upcoming serve steps when running on iOS. */
export async function scheduleServeStepNotifications(
  wineTitle: string,
  steps: ServeStep[]
): Promise<{ scheduled: number; supported: boolean }> {
  if (!Capacitor.isNativePlatform()) {
    return { scheduled: 0, supported: false };
  }
  const plugins = (Capacitor as unknown as { Plugins?: Record<string, unknown> }).Plugins;
  const ln = plugins?.LocalNotifications as
    | {
        requestPermissions(): Promise<{ display?: string }>;
        schedule(opts: { notifications: unknown[] }): Promise<void>;
      }
    | undefined;
  if (!ln || typeof ln.schedule !== 'function') {
    return { scheduled: 0, supported: false };
  }

  const perm = await ln.requestPermissions();
  if (perm?.display !== 'granted') {
    return { scheduled: 0, supported: true };
  }

  const now = Date.now();
  const futureSteps = steps.filter((s) => s.at.getTime() > now + 15_000);
  if (futureSteps.length === 0) {
    return { scheduled: 0, supported: true };
  }

  const baseId = Math.floor(now % 1_000_000);
  await ln.schedule({
    notifications: futureSteps.map((s, idx) => ({
      id: baseId + idx,
      title: `${s.title} — ${wineTitle}`,
      body: s.detail,
      schedule: { at: s.at },
    })),
  });
  return { scheduled: futureSteps.length, supported: true };
}
