import React from 'react';
import { Bell, Home, Menu, Search, Sparkles } from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';
import { useUIStore } from '@/stores/uiStore';
import { Avatar } from '@/components/ui/Avatar';
import { Link } from 'react-router-dom';

export const Header: React.FC = () => {
  const { user } = useAuthStore();
  const { toggleSidebar } = useUIStore();

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-[#A77A67]/25 bg-[#24151D]/90 px-4 md:px-8 backdrop-blur-md">
      <div className="flex items-center gap-3">
        <button
          onClick={toggleSidebar}
          className="rounded-xl p-2 text-[#DCC5A3] hover:bg-[#351C2B] hover:text-[#E9C68A] md:hidden transition-colors"
          aria-label="Open sidebar"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="relative hidden sm:block w-72">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#A77A67]" />
          <input
            type="text"
            placeholder="Search items, keywords, districts..."
            className="w-full rounded-full border border-[#A77A67]/35 bg-[#351C2B] py-1.5 pl-10 pr-4 text-xs text-[#F4EAD8] placeholder:text-[#765565] focus:border-[#E9C68A] focus:outline-none focus:ring-1 focus:ring-[#E9C68A] transition-colors"
          />
        </div>
      </div>

      <div className="flex items-center gap-4">
        {/* AI Quick Indicator */}
        <div className="hidden lg:flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#512638] border border-[#A77A67]/35 text-[11px] text-[#E9C68A]">
          <Sparkles className="w-3.5 h-3.5 text-[#E9C68A]" />
          <span>AI Matching Active</span>
        </div>

        {/* Public Homepage Shortcut */}
        <Link
          to="/"
          className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#351C2B] border border-[#A77A67]/35 text-xs text-[#DCC5A3] hover:text-[#E9C68A] hover:border-[#E9C68A]/50 transition-colors shadow-xs"
          title="Visit Public Website"
        >
          <Home className="w-3.5 h-3.5 text-[#E9C68A]" />
          <span>Home</span>
        </Link>

        {/* Notifications */}
        <Link
          to="/dashboard/notifications"
          className="relative rounded-full p-2 text-[#DCC5A3] hover:bg-[#351C2B] hover:text-[#E9C68A] transition-colors"
        >
          <Bell className="w-5 h-5" />
          <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-[#E9C68A] shadow-[0_0_8px_#E9C68A]" />
        </Link>

        {/* User Profile */}
        <Link
          to="/dashboard/profile"
          className="flex items-center gap-2.5 p-1 rounded-xl hover:bg-[#351C2B] transition-colors"
        >
          <Avatar
            name={user ? `${user.first_name} ${user.last_name}` : 'User'}
            src={user?.avatar_url}
            size="sm"
          />
          <div className="hidden text-left md:block">
            <p className="text-xs font-semibold text-[#F4EAD8] leading-tight">
              {user ? `${user.first_name} ${user.last_name}` : 'My Account'}
            </p>
            <p className="text-[10px] text-[#E9C68A] capitalize tracking-wide font-medium">
              {user?.role?.replace('_', ' ') || 'Individual'}
            </p>
          </div>
        </Link>
      </div>
    </header>
  );
};
