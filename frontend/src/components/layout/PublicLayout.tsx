import React, { useState } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { Menu, X, Compass, HelpCircle, Sparkles } from 'lucide-react';
import { Logo } from '@/components/common/Logo';
import { Button } from '@/components/ui/Button';
import { Footer } from './Footer';
import { useAuthStore } from '@/stores/authStore';
import { UserRole } from '@/types';

export const PublicLayout: React.FC = () => {
  const { isAuthenticated, user } = useAuthStore();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const location = useLocation();

  const getDashboardPath = () => {
    if (user?.role === UserRole.SUPER_ADMIN) return '/admin';
    if (user?.role === UserRole.SECURITY_OFFICER) return '/officer';
    return '/dashboard';
  };

  const dashboardPath = getDashboardPath();

  const navLinks = [
    { label: 'Home', to: '/' },
    { label: 'How It Works', to: '/how-it-works' },
    { label: 'Discover', to: '/dashboard/discover' },
    { label: 'About Us', to: '/about' },
    { label: 'Help Center', to: '/contact' },
    ...(isAuthenticated ? [{ label: 'Dashboard', to: dashboardPath }] : []),
  ];

  return (
    <div className="flex min-h-screen flex-col bg-[#24151D] text-[#DCC5A3]">
      {/* ── LUXURY DARK NAVIGATION BAR ────────────────────────────── */}
      <header className="sticky top-0 z-40 flex h-20 w-full items-center justify-between border-b border-[#A77A67]/25 bg-[#24151D]/90 px-4 sm:px-8 backdrop-blur-md">
        <Logo size="md" />

        {/* Desktop Navigation */}
        <nav className="hidden lg:flex items-center gap-8 text-xs font-medium tracking-wide">
          {navLinks.map((link) => {
            const isActive = location.pathname === link.to;
            return (
              <Link
                key={link.to}
                to={link.to}
                className={`transition-colors duration-200 relative py-1 ${
                  isActive
                    ? 'text-[#E9C68A] font-semibold'
                    : 'text-[#DCC5A3] hover:text-[#E9C68A]'
                }`}
              >
                {link.label}
                {isActive && (
                  <span className="absolute bottom-0 left-0 w-full h-0.5 bg-[#E9C68A] rounded-full shadow-[0_0_8px_#E9C68A]" />
                )}
              </Link>
            );
          })}
        </nav>

        {/* Right CTA Actions */}
        <div className="hidden sm:flex items-center gap-3">
          {isAuthenticated ? (
            <div className="flex items-center gap-3">
              <div className="hidden md:flex flex-col text-right">
                <span className="text-xs font-semibold text-[#F4EAD8]">
                  {user ? `${user.first_name} ${user.last_name}` : 'Logged In'}
                </span>
                <span className="text-[10px] text-[#E9C68A] uppercase tracking-wider font-bold">
                  {user?.role?.replace('_', ' ') || 'User'}
                </span>
              </div>
              <Link to={dashboardPath}>
                <Button variant="primary" size="sm" rightIcon={<Sparkles className="w-3.5 h-3.5" />}>
                  {user?.role === UserRole.SUPER_ADMIN
                    ? 'Admin Dashboard'
                    : user?.role === UserRole.SECURITY_OFFICER
                    ? 'Officer Dashboard'
                    : 'Go to Dashboard'}
                </Button>
              </Link>
            </div>
          ) : (
            <>
              <Link to="/login">
                <Button variant="ghost" size="sm">
                  Sign In
                </Button>
              </Link>
              <Link to="/register">
                <Button variant="primary" size="sm">
                  Get Started
                </Button>
              </Link>
            </>
          )}
        </div>

        {/* Mobile menu button */}
        <button
          onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
          className="lg:hidden p-2 text-[#DCC5A3] hover:text-[#E9C68A] rounded-xl hover:bg-[#351C2B] transition-colors"
          aria-label="Toggle navigation menu"
        >
          {mobileMenuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
        </button>
      </header>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 top-20 z-40 bg-[#1A0E15]/95 backdrop-blur-xl lg:hidden flex flex-col p-6 space-y-4 border-b border-[#A77A67]/30">
          <nav className="flex flex-col space-y-3">
            {navLinks.map((link) => (
              <Link
                key={link.to}
                to={link.to}
                onClick={() => setMobileMenuOpen(false)}
                className="text-base font-serif font-medium text-[#F4EAD8] hover:text-[#E9C68A] py-2 border-b border-[#A77A67]/15"
              >
                {link.label}
              </Link>
            ))}
          </nav>
          <div className="pt-4 flex flex-col gap-3">
            {isAuthenticated ? (
              <div className="flex flex-col gap-3">
                <div className="flex items-center justify-between p-3 rounded-xl bg-[#351C2B] border border-[#A77A67]/25">
                  <div className="flex flex-col text-left">
                    <span className="text-xs font-semibold text-[#F4EAD8]">
                      {user ? `${user.first_name} ${user.last_name}` : 'Logged In'}
                    </span>
                    <span className="text-[10px] text-[#A77A67] truncate max-w-[180px]">
                      {user?.email}
                    </span>
                  </div>
                  <span className="text-[9px] bg-[#E9C68A]/20 text-[#E9C68A] border border-[#E9C68A]/40 px-2 py-0.5 rounded-full font-bold uppercase">
                    {user?.role?.replace('_', ' ')}
                  </span>
                </div>
                <Link to={dashboardPath} onClick={() => setMobileMenuOpen(false)}>
                  <Button variant="primary" className="w-full">
                    {user?.role === UserRole.SUPER_ADMIN
                      ? 'Admin Dashboard'
                      : user?.role === UserRole.SECURITY_OFFICER
                      ? 'Officer Dashboard'
                      : 'Go to Dashboard'}
                  </Button>
                </Link>
              </div>
            ) : (
              <>
                <Link to="/login" onClick={() => setMobileMenuOpen(false)}>
                  <Button variant="copper" className="w-full">
                    Sign In
                  </Button>
                </Link>
                <Link to="/register" onClick={() => setMobileMenuOpen(false)}>
                  <Button variant="primary" className="w-full">
                    Get Started
                  </Button>
                </Link>
              </>
            )}
          </div>
        </div>
      )}

      {/* Page Content */}
      <main className="flex-1">
        <Outlet />
      </main>

      <Footer />
    </div>
  );
};
