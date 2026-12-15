import { NavLink } from 'react-router-dom';
import { ScanIcon, HistoryIcon, CellarIcon } from './Icons';

const tabs = [
  { to: '/', label: 'Scan', icon: ScanIcon, tourId: 'scanTab' },
  { to: '/history', label: 'History', icon: HistoryIcon, tourId: 'historyTab' },
  { to: '/cellar', label: 'Cellar', icon: CellarIcon, tourId: 'cellarTab' },
];

export default function TabBar() {
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-0 z-50 flex justify-center px-4 pb-[max(env(safe-area-inset-bottom),0.85rem)]">
      <nav
        aria-label="Main navigation"
        className="pointer-events-auto flex w-full max-w-sm items-center gap-1 rounded-full border border-white/10 bg-[#151520]/90 p-1.5 backdrop-blur-xl shadow-[0_14px_40px_rgba(0,0,0,0.75)]"
      >
        {tabs.map((t) => {
          const Icon = t.icon;
          return (
            <NavLink
              key={t.to}
              to={t.to}
              end
              data-tour={t.tourId}
              className={({ isActive }) =>
                `relative flex min-h-13 flex-1 items-center justify-center gap-2 rounded-full px-3 py-2 text-xs font-semibold transition-all active:scale-95 focus-visible:ring-2 focus-visible:ring-wine ${
                  isActive
                    ? 'bg-wine text-white shadow-[0_4px_18px_rgba(225,29,72,0.45)]'
                    : 'text-zinc-400 hover:text-zinc-100'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{t.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
