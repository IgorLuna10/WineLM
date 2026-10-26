import { NavLink } from 'react-router-dom';

const tabs = [
  { to: '/', label: 'Scan' },
  { to: '/history', label: 'History' },
  { to: '/cellar', label: 'Cellar' },
];

export default function TabBar() {
  return (
    <nav
      aria-label="Main navigation"
      className="fixed inset-x-0 bottom-0 z-50 flex border-t border-stone-200 bg-white pb-[env(safe-area-inset-bottom)]"
    >
      {tabs.map((t) => (
        <NavLink
          key={t.to}
          to={t.to}
          end
          className={({ isActive }) =>
            `flex min-h-14 flex-1 items-center justify-center text-sm font-semibold transition-colors ${
              isActive ? 'text-wine' : 'text-stone-500'
            }`
          }
        >
          {t.label}
        </NavLink>
      ))}
    </nav>
  );
}
