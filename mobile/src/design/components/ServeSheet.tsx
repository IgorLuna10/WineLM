import { useMemo, useState } from 'react';
import {
  computeServeTimeline,
  scheduleServeStepNotifications,
  type BottleStorage,
} from '../../lib/serveTimeline';
import { hapticSuccess, hapticTap } from '../../lib/haptics';

interface ServeSheetProps {
  isOpen: boolean;
  onClose: () => void;
  wineTitle: string;
  targetMinC: number;
  targetMaxC: number;
  decantMinutes: number;
}

function defaultServeTimeHHMM(): string {
  const d = new Date(Date.now() + 90 * 60_000);
  const roundedMin = Math.ceil(d.getMinutes() / 15) * 15;
  d.setMinutes(roundedMin, 0, 0);
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function parseTimeTodayOrTomorrow(hhmm: string): Date {
  const [hStr, mStr] = hhmm.split(':');
  const h = Number(hStr ?? 20);
  const m = Number(mStr ?? 0);
  const d = new Date();
  d.setHours(h, m, 0, 0);
  if (d.getTime() < Date.now() - 5 * 60_000) {
    d.setDate(d.getDate() + 1);
  }
  return d;
}

export default function ServeSheet({
  isOpen,
  onClose,
  wineTitle,
  targetMinC,
  targetMaxC,
  decantMinutes,
}: ServeSheetProps) {
  const [storage, setStorage] = useState<BottleStorage>('room');
  const [serveTime, setServeTime] = useState<string>(defaultServeTimeHHMM);
  const [notifMsg, setNotifMsg] = useState<string | null>(null);
  const [scheduling, setScheduling] = useState(false);

  const steps = useMemo(
    () =>
      computeServeTimeline({
        wineTitle,
        targetMinC,
        targetMaxC,
        decantMinutes,
        storage,
        serveAt: parseTimeTodayOrTomorrow(serveTime),
      }),
    [wineTitle, targetMinC, targetMaxC, decantMinutes, storage, serveTime]
  );

  if (!isOpen) return null;

  async function handleSchedule() {
    setScheduling(true);
    setNotifMsg(null);
    try {
      const res = await scheduleServeStepNotifications(wineTitle, steps);
      if (res.scheduled > 0) {
        void hapticSuccess();
        setNotifMsg(`Scheduled ${res.scheduled} serving reminder${res.scheduled === 1 ? '' : 's'}.`);
      } else if (!res.supported) {
        setNotifMsg('Reminders schedule natively on iOS. Keep this timeline handy for tonight.');
      } else {
        setNotifMsg('All steps are starting now — ready to begin!');
      }
    } catch {
      setNotifMsg('Could not schedule notifications. Check iOS Notification settings.');
    } finally {
      setScheduling(false);
    }
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="serve-sheet-title"
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/75 backdrop-blur-md p-4"
    >
      <div className="w-full max-w-md rounded-[30px] bg-surface border border-white/12 p-6 shadow-2xl space-y-5 max-h-[88dvh] overflow-y-auto">
        <div className="flex items-start justify-between gap-3">
          <div>
            <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#F2DDAA]">
              Serving Timeline
            </span>
            <h2 id="serve-sheet-title" className="mt-0.5 text-xl font-serif font-semibold text-[#F6EFEA]">
              Plan my serving
            </h2>
            <p className="text-xs text-[#B9A9AD] truncate mt-0.5">{wineTitle}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close serving planner"
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white/10 text-[#B9A9AD] hover:text-white"
          >
            ✕
          </button>
        </div>

        {/* Inputs: Where is the bottle now? + Serving time */}
        <div className="space-y-3">
          <div>
            <span className="text-xs font-semibold text-[#B9A9AD] block mb-1.5">
              Where is the bottle now?
            </span>
            <div className="grid grid-cols-3 gap-2" role="radiogroup" aria-label="Current bottle storage">
              {(
                [
                  { id: 'room', label: 'Room (~21°C)' },
                  { id: 'cellar', label: 'Cellar (~13°C)' },
                  { id: 'fridge', label: 'Fridge (~5°C)' },
                ] as const
              ).map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  role="radio"
                  aria-checked={storage === opt.id}
                  onClick={() => {
                    void hapticTap();
                    setStorage(opt.id);
                  }}
                  className={`rounded-2xl border py-2.5 px-2 text-xs font-semibold transition-all ${
                    storage === opt.id
                      ? 'bg-wine-soft border-wine text-[#F6EFEA]'
                      : 'bg-surface-2 border-white/10 text-[#B9A9AD]'
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <label className="flex items-center justify-between rounded-2xl bg-surface-2 border border-white/10 px-4 py-3">
            <span className="text-xs font-semibold text-[#B9A9AD]">Serving at</span>
            <input
              type="time"
              value={serveTime}
              onChange={(e) => setServeTime(e.target.value)}
              aria-label="Serving time"
              className="rounded-xl bg-surface border border-white/12 px-3 py-1.5 text-sm font-bold tabular-nums text-[#F6EFEA] focus:border-wine focus:outline-none"
            />
          </label>
        </div>

        {/* Timeline steps */}
        <ol className="space-y-2.5" aria-label="Serving steps">
          {steps.map((step, idx) => (
            <li
              key={step.id}
              className="flex items-start gap-3 rounded-2xl bg-surface-2 border border-white/8 p-3.5"
            >
              <span className="shrink-0 rounded-xl bg-wine-soft border border-wine/30 px-2.5 py-1 text-xs font-bold tabular-nums text-wine-light">
                {step.timeLabel}
              </span>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-[#F6EFEA]">
                  {idx + 1}. {step.title}
                </p>
                <p className="mt-0.5 text-xs text-[#B9A9AD] leading-relaxed">{step.detail}</p>
              </div>
            </li>
          ))}
        </ol>

        {notifMsg && (
          <p role="status" className="rounded-2xl bg-[#41D6A0]/15 border border-[#41D6A0]/30 p-3 text-xs text-[#41D6A0]">
            {notifMsg}
          </p>
        )}

        <button
          type="button"
          disabled={scheduling}
          onClick={handleSchedule}
          className="flex min-h-12 w-full items-center justify-center rounded-2xl bg-wine px-4 py-3 text-sm font-semibold text-white shadow-[0_8px_24px_rgba(179,37,82,0.4)] hover:bg-wine-dark active:scale-[0.98] disabled:opacity-50"
        >
          {scheduling ? 'Scheduling…' : 'Set serving reminders'}
        </button>
      </div>
    </div>
  );
}
