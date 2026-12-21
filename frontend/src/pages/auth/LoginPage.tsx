import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Logo } from '@/components/common/Logo';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { useAuthStore } from '@/stores/authStore';
import { Mail, Lock, ShieldCheck, Sparkles, ArrowRight } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';

export const LoginPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const { login } = useAuthStore();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      await login(email, password);
      const role = useAuthStore.getState().user?.role;
      if (role === 'super_admin') {
        navigate('/admin');
      } else if (role === 'security_officer') {
        navigate('/officer');
      } else {
        navigate('/dashboard');
      }
    } catch (err: any) {
      setError(err.response?.data?.message || err.response?.data?.detail || 'Invalid email or password.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8 bg-[#24151D] text-[#DCC5A3]">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center space-y-3">
        <Logo size="lg" className="justify-center mb-1" />
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40">
          Encrypted Access Portal
        </Badge>
        <h2 className="text-3xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Welcome back to FindNest
        </h2>
        <p className="text-xs text-[#DCC5A3]/75">
          Sign in to access your reports, AI neural matches, and recovery claims
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-[#351C2B] py-9 px-6 shadow-2xl rounded-3xl sm:px-10 border-2 border-[#A77A67]/40 relative overflow-hidden">
          
          {/* Subtle Ambient Glow */}
          <div className="absolute top-0 right-0 w-32 h-32 bg-[#E9C68A]/5 rounded-full blur-2xl pointer-events-none" />

          {error && (
            <div className="mb-5 p-3.5 rounded-xl bg-[#FF795E]/15 border border-[#FF795E]/30 text-xs font-semibold text-[#FF795E] flex items-center gap-2">
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <Input
              label="Email Address"
              type="email"
              required
              autoComplete="email"
              placeholder="you@domain.com"
              leftIcon={<Mail className="w-4 h-4 text-[#A77A67]" />}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />

            <div>
              <Input
                label="Password"
                type="password"
                required
                autoComplete="current-password"
                placeholder="••••••••"
                leftIcon={<Lock className="w-4 h-4 text-[#A77A67]" />}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <div className="text-right mt-1.5">
                <Link
                  to="/forgot-password"
                  className="text-xs font-medium text-[#E9C68A] hover:text-[#F4EAD8] transition-colors"
                >
                  Forgot your password?
                </Link>
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="lg"
              className="w-full font-bold shadow-lg mt-3 flex items-center justify-center gap-2"
              isLoading={loading}
            >
              <span>Sign In to Recovery Desk</span>
              <ArrowRight className="w-4 h-4" />
            </Button>
          </form>

          <div className="mt-8 pt-5 border-t border-[#A77A67]/30 text-center space-y-3">
            <p className="text-xs text-[#DCC5A3]/75">
              Don't have an account yet?{' '}
              <Link to="/register" className="font-bold text-[#E9C68A] hover:underline">
                Create Account
              </Link>
            </p>

            <div className="flex items-center justify-center gap-2 text-[11px] text-[#A77A67]">
              <ShieldCheck className="w-3.5 h-3.5 text-[#E9C68A]" />
              <span>TLS 1.3 & AES-256 Verified Session</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};