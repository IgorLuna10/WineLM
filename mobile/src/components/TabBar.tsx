import { NavLink } from 'react-router-dom';
import { CellarIcon, HistoryIcon, HomeIcon, ScanIcon, UserIcon } from './Icons';
import { hapticPrimary, hapticTap } from '../lib/haptics';

/**
 * 5-slot "Cellar Night" Glass Tab Bar with elevated center Scan FAB (§8.4).
 * Preserves data-tour anchors (scanTab, historyTab, cellarTab) for guided tips.
 */
export default function TabBar() {
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-0 z-50 flex justify-center px-3 pb-[max(env(safe-area-inset-bottom),0.75rem)]">
      <nav
        aria-label="Main navigation"
        className="pointer-events-auto cellar-glass flex w-full max-w-md items-center justify-between rounded-full border border-white/10 bg-[#150E12]/88 px-2 py-1.5 shadow-[0_18px_45px_rgba(0,0,0,0.8)]"
      >
        <NavLink
          to="/home"
          onClick={() => void hapticTap()}
          className={({ isActive }) =>
            `flex min-h-12 flex-1 flex-col items-center justify-center gap-0.5 rounded-full px-1 py-1 text-[10px] font-semibold transition-colors ${
              isActive ? 'text-[#F6EFEA]' : 'text-[#7C6B71] hover:text-[#B9A9AD]'
            }`
          }
        >
          <HomeIcon className="h-4.5 w-4.5" aria-hidden="true" />
          <span>Today</span>
        </NavLink>

        <NavLink
          to="/history"
          data-tour="historyTab"
          onClick={() => void hapticTap()}
          className={({ isActive }) =>
            `flex min-h-12 flex-1 flex-col items-center justify-center gap-0.5 rounded-full px-1 py-1 text-[10px] font-semibold transition-colors ${
              isActive ? 'text-[#F6EFEA]' : 'text-[#7C6B71] hover:text-[#B9A9AD]'
            }`
          }
        >
          <HistoryIcon className="h-4.5 w-4.5" aria-hidden="true" />
          <span>History</span>
        </NavLink>

        {/* Elevated Center Scan FAB */}
        <NavLink
          to="/"
          end
          data-tour="scanTab"
          aria-label="Scan"
          onClick={() => void hapticPrimary()}
          className={({ isActive }) =>
            `relative -mt-5 flex h-14 w-14 shrink-0 items-center justify-center rounded-full border-2 border-[#0D090C] text-white transition-transform active:scale-95 ${
              isActive
                ? 'bg-gradient-to-br from-[#D14673] to-[#7B1631] shadow-[0_0_28px_rgba(232,85,123,0.55)]'
                : 'bg-gradient-to-br from-[#B32552] to-[#7B1631] shadow-[0_8px_24px_rgba(179,37,82,0.45)]'
            }`
          }
        >
          <ScanIcon className="h-6 w-6" aria-hidden="true" />
        </NavLink>

        <NavLink
          to="/cellar"
          data-tour="cellarTab"
          onClick={() => void hapticTap()}
          className={({ isActive }) =>
            `flex min-h-12 flex-1 flex-col items-center justify-center gap-0.5 rounded-full px-1 py-1 text-[10px] font-semibold transition-colors ${
              isActive ? 'text-[#F6EFEA]' : 'text-[#7C6B71] hover:text-[#B9A9AD]'
            }`
          }
        >
          <CellarIcon className="h-4.5 w-4.5" aria-hidden="true" />
          <span>Cellar</span>
        </NavLink>

        <NavLink
          to="/me"
          onClick={() => void hapticTap()}
          className={({ isActive }) =>
            `flex min-h-12 flex-1 flex-col items-center justify-center gap-0.5 rounded-full px-1 py-1 text-[10px] font-semibold transition-colors ${
              isActive ? 'text-[#F6EFEA]' : 'text-[#7C6B71] hover:text-[#B9A9AD]'
            }`
          }
        >
          <UserIcon className="h-4.5 w-4.5" aria-hidden="true" />
          <span>Me</span>
        </NavLink>
      </nav>
    </div>
  );
}
