import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  ArchiveRestore,
  Compass,
  Database,
  FileQuestion,
  FileSearch,
  Home,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  PackageCheck,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  User,
  Users,
  Wallet,
} from 'lucide-react';
import { Logo } from '@/components/common/Logo';
import { useAuthStore } from '@/stores/authStore';
import { useUIStore } from '@/stores/uiStore';
import { cn } from '@/lib/utils';
import { UserRole } from '@/types';

interface NavItem {
  name: string;
  to: string;
  icon: any;
  badge?: string;
}

export const Sidebar: React.FC = () => {
  const { user, logout } = useAuthStore();
  const { sidebarOpen, closeSidebar } = useUIStore();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const userNav: NavItem[] = [
    { name: 'Overview', to: '/dashboard', icon: LayoutDashboard },
    { name: 'Report Lost', to: '/dashboard/report-lost', icon: FileQuestion },
    { name: 'Report Found', to: '/dashboard/report-found', icon: PackageCheck },
    { name: 'Discover', to: '/dashboard/discover', icon: Compass },
    { name: 'AI Matches', to: '/dashboard/matches', icon: Sparkles, badge: 'AI' },
    { name: 'My Reports', to: '/dashboard/my-reports', icon: FileSearch },
    { name: 'Claims & Recovery', to: '/dashboard/claims', icon: ShieldCheck },
    { name: 'Messages', to: '/dashboard/messages', icon: MessageSquare },
    { name: 'Rewards & Wallet', to: '/dashboard/wallet', icon: Wallet },
    { name: 'Profile', to: '/dashboard/profile', icon: User },
    { name: 'Settings', to: '/dashboard/settings', icon: Settings },
  ];

  const officerNav: NavItem[] = [
    { name: 'Overview', to: '/officer', icon: LayoutDashboard },
    { name: 'Assigned Cases', to: '/officer/cases', icon: ShieldCheck },
    { name: 'Settings', to: '/officer/settings', icon: Settings },
  ];

  const adminNav: NavItem[] = [
    { name: 'Dashboard', to: '/admin', icon: LayoutDashboard },
    { name: 'Users', to: '/admin/users', icon: Users },
    { name: 'Reports', to: '/admin/reports', icon: FileSearch },
    { name: 'Claims', to: '/admin/claims', icon: ShieldCheck },
    { name: 'Verification', to: '/admin/verification', icon: ShieldCheck },
    { name: 'Records', to: '/admin/records', icon: Database },
    { name: 'Deleted & Recovery', to: '/admin/deleted', icon: ArchiveRestore },
    { name: 'Officers', to: '/admin/officers', icon: ShieldCheck },
    { name: 'AI Monitoring', to: '/admin/ai-monitoring', icon: Sparkles },
    { name: 'Finance', to: '/admin/finance', icon: Wallet },
    { name: 'Analytics', to: '/admin/analytics', icon: Compass },
    { name: 'Activity History', to: '/admin/audit-logs', icon: FileQuestion },
    { name: 'Platform Settings', to: '/admin/settings', icon: Settings },
  ];

  const navItems =
    user?.role === UserRole.SUPER_ADMIN
      ? adminNav
      : user?.role === UserRole.SECURITY_OFFICER
      ? officerNav
      : userNav;

  return (
    <>
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          onClick={closeSidebar}
          className="fixed inset-0 z-40 bg-[#12080D]/75 backdrop-blur-xs md:hidden"
        />
      )}

      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-[#A77A67]/25 bg-[#26131E] transition-transform duration-200 ease-in-out md:static md:translate-x-0 text-[#DCC5A3]',
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div className="flex h-16 items-center px-6 border-b border-[#A77A67]/20">
          <Logo size="sm" to="/" />
        </div>

        {/* Public Homepage Link - Directly below FindNest Logo */}
        <div className="px-3.5 pt-3 pb-2 border-b border-[#A77A67]/15">
          <NavLink
            to="/"
            end
            onClick={closeSidebar}
            className={({ isActive }) =>
              cn(
                'group flex items-center justify-between rounded-xl px-3.5 py-2.5 text-xs font-semibold transition-all duration-200',
                isActive
                  ? 'bg-[#512638] text-[#F4EAD8] border border-[#A77A67]/40 shadow-sm'
                  : 'text-[#DCC5A3] hover:bg-[#351C2B] hover:text-[#F4EAD8] border border-transparent'
              )
            }
          >
            {({ isActive }) => (
              <>
                <div className="flex items-center gap-3">
                  <Home
                    className={cn(
                      'w-4 h-4 transition-colors',
                      isActive ? 'text-[#E9C68A]' : 'text-[#A77A67] group-hover:text-[#E9C68A]'
                    )}
                  />
                  <span>Home</span>
                </div>
                <span className="rounded-full bg-[#E9C68A]/15 px-2 py-0.5 text-[9px] font-bold text-[#E9C68A] border border-[#E9C68A]/30 uppercase tracking-wider">
                  Public
                </span>
              </>
            )}
          </NavLink>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3.5 py-4">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/dashboard' || item.to === '/officer' || item.to === '/admin'}
                onClick={closeSidebar}
                className={({ isActive }) =>
                  cn(
                    'group flex items-center justify-between rounded-xl px-3.5 py-2.5 text-xs font-medium transition-all duration-200',
                    isActive
                      ? 'bg-[#512638] text-[#F4EAD8] border border-[#A77A67]/40 shadow-sm'
                      : 'text-[#DCC5A3] hover:bg-[#351C2B] hover:text-[#F4EAD8]'
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <div className="flex items-center gap-3">
                      <Icon
                        className={cn(
                          'w-4 h-4 transition-colors',
                          isActive ? 'text-[#E9C68A]' : 'text-[#A77A67] group-hover:text-[#E9C68A]'
                        )}
                      />
                      <span>{item.name}</span>
                    </div>
                    {item.badge && (
                      <span className="rounded-full bg-[#E9C68A]/20 px-2 py-0.5 text-[9px] font-bold text-[#E9C68A] border border-[#E9C68A]/40 uppercase tracking-wider">
                        {item.badge}
                      </span>
                    )}
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* User Card & Logout */}
        <div className="border-t border-[#A77A67]/20 p-4 bg-[#201019]">
          <div className="flex items-center justify-between">
            <div className="flex flex-col text-left">
              <span className="text-xs font-semibold text-[#F4EAD8] truncate max-w-[140px]">
                {user ? `${user.first_name} ${user.last_name}` : 'Logged In'}
              </span>
              <span className="text-[10px] text-[#A77A67] truncate max-w-[140px]">
                {user?.email}
              </span>
            </div>
            <button
              onClick={handleLogout}
              className="rounded-xl p-2 text-[#A77A67] hover:bg-[#512638] hover:text-[#E9C68A] transition-colors"
              title="Sign Out"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
};
