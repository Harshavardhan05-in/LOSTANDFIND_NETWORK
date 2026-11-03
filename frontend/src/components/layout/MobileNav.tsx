import React from 'react';
import { NavLink } from 'react-router-dom';
import { Compass, FileQuestion, LayoutDashboard, MessageSquare, Sparkles } from 'lucide-react';
import { cn } from '@/lib/utils';

export const MobileNav: React.FC = () => {
  const items = [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { to: '/dashboard/discover', label: 'Discover', icon: Compass },
    { to: '/dashboard/matches', label: 'Matches', icon: Sparkles },
    { to: '/dashboard/report-lost', label: 'Report', icon: FileQuestion },
    { to: '/dashboard/messages', label: 'Chat', icon: MessageSquare },
  ];

  return (
    <nav className="fixed bottom-0 left-0 right-0 z-30 flex h-16 items-center justify-around border-t border-[#A77A67]/25 bg-[#201019]/95 px-2 backdrop-blur-md md:hidden text-[#DCC5A3]">
      {items.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/dashboard'}
            className={({ isActive }) =>
              cn(
                'flex flex-col items-center gap-1 p-1 text-[10px] font-medium transition-colors',
                isActive ? 'text-[#E9C68A] font-bold' : 'text-[#A77A67] hover:text-[#DCC5A3]'
              )
            }
          >
            {({ isActive }) => (
              <>
                <div
                  className={cn(
                    'rounded-xl p-1 transition-all',
                    isActive ? 'bg-[#512638] text-[#E9C68A] shadow-[0_0_10px_rgba(233,198,138,0.2)]' : ''
                  )}
                >
                  <Icon className="w-5 h-5" />
                </div>
                <span>{item.label}</span>
              </>
            )}
          </NavLink>
        );
      })}
    </nav>
  );
};
