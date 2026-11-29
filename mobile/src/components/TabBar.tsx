import { NavLink } from 'react-router-dom';
import { ScanIcon, HistoryIcon, CellarIcon } from './Icons';

const tabs = [
  { to: '/', label: 'Scan', icon: ScanIcon, tourId: 'scanTab' },
  { to: '/history', label: 'History', icon: HistoryIcon, tourId: 'historyTab' },
  { to: '/cellar', label: 'Cellar', icon: CellarIcon, tourId: 'cellarTab' },
];

export default function TabBar() {
  return (
    <nav
      aria-label="Main navigation"
      className="fixed inset-x-0 bottom-0 z-50 flex border-t border-stone-200/80 bg-white/95 backdrop-blur-md pb-[max(env(safe-area-inset-bottom),0.5rem)] shadow-[0_-2px_10px_rgba(0,0,0,0.03)]"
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
              `relative flex min-h-16 flex-1 flex-col items-center justify-center gap-1 py-1 text-xs font-semibold transition-all active:scale-95 focus-visible:ring-2 focus-visible:ring-wine focus-visible:ring-inset ${
                isActive ? 'text-wine' : 'text-stone-600 hover:text-stone-900'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <div
                  className={`flex h-8 w-12 items-center justify-center rounded-full transition-colors ${
                    isActive ? 'bg-rose-50 text-wine' : 'text-stone-500'
                  }`}
                  aria-hidden="true"
                >
                  <Icon className="h-5 w-5" />
                </div>
                <span className={isActive ? 'font-bold' : 'font-medium'}>{t.label}</span>
              </>
            )}
          </NavLink>
        );
      })}
    </nav>
  );
}
