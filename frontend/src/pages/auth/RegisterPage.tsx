import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Logo } from '@/components/common/Logo';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { useAuthStore } from '@/stores/authStore';
import { Mail, Lock, User as UserIcon, Phone, ShieldCheck, ArrowRight } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';

export const RegisterPage: React.FC = () => {
  const [formData, setFormData] = useState({
    first_name: '',
    last_name: '',
    email: '',
    phone: '',
    password: '',
    confirm_password: '',
  });
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const { register } = useAuthStore();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (formData.password !== formData.confirm_password) {
      setError('Passwords do not match.');
      return;
    }

    if (formData.password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }

    setLoading(true);
    try {
      await register({
        first_name: formData.first_name,
        last_name: formData.last_name,
        email: formData.email,
        phone: formData.phone || '',
        password: formData.password,
      });
      navigate('/dashboard');
    } catch (err: any) {
      setError(err.response?.data?.message || err.response?.data?.detail || 'Failed to create account.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8 bg-[#24151D] text-[#DCC5A3]">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center space-y-3">
        <Logo size="lg" className="justify-center mb-1" />
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40">
          Regional Network Onboarding
        </Badge>
        <h2 className="text-3xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Create your FindNest Account
        </h2>
        <p className="text-xs text-[#DCC5A3]/75">
          Join the trusted recovery grid across Telangana & Andhra Pradesh
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-lg">
        <div className="bg-[#351C2B] py-9 px-6 shadow-2xl rounded-3xl sm:px-10 border-2 border-[#A77A67]/40 relative overflow-hidden">
          
          {/* Subtle Ambient Glow */}
          <div className="absolute top-0 right-0 w-32 h-32 bg-[#E9C68A]/5 rounded-full blur-2xl pointer-events-none" />

          {error && (
            <div className="mb-5 p-3.5 rounded-xl bg-[#FF795E]/15 border border-[#FF795E]/30 text-xs font-semibold text-[#FF795E]">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="First Name"
                required
                placeholder="Kamal"
                leftIcon={<UserIcon className="w-4 h-4 text-[#A77A67]" />}
                value={formData.first_name}
                onChange={(e) => setFormData({ ...formData, first_name: e.target.value })}
              />
              <Input
                label="Last Name"
                required
                placeholder="Rao"
                value={formData.last_name}
                onChange={(e) => setFormData({ ...formData, last_name: e.target.value })}
              />
            </div>

            <Input
              label="Email Address"
              type="email"
              required
              placeholder="you@domain.com"
              leftIcon={<Mail className="w-4 h-4 text-[#A77A67]" />}
              value={formData.email}
              onChange={(e) => setFormData({ ...formData, email: e.target.value })}
            />

            <Input
              label="Phone Number (Optional)"
              type="tel"
              placeholder="+91 98765 43210"
              leftIcon={<Phone className="w-4 h-4 text-[#A77A67]" />}
              value={formData.phone}
              onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
            />

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Password (min 8 chars)"
                type="password"
                required
                placeholder="••••••••"
                leftIcon={<Lock className="w-4 h-4 text-[#A77A67]" />}
                value={formData.password}
                onChange={(e) => setFormData({ ...formData, password: e.target.value })}
              />
              <Input
                label="Confirm Password"
                type="password"
                required
                placeholder="••••••••"
                leftIcon={<Lock className="w-4 h-4 text-[#A77A67]" />}
                value={formData.confirm_password}
                onChange={(e) => setFormData({ ...formData, confirm_password: e.target.value })}
              />
            </div>

            <div className="pt-2">
              <Button
                type="submit"
                variant="primary"
                size="lg"
                className="w-full font-bold shadow-lg flex items-center justify-center gap-2"
                isLoading={loading}
              >
                <span>Register & Open Safe Vault</span>
                <ArrowRight className="w-4 h-4" />
              </Button>
            </div>
          </form>

          <div className="mt-8 pt-5 border-t border-[#A77A67]/30 text-center space-y-3">
            <p className="text-xs text-[#DCC5A3]/75">
              Already have a FindNest profile?{' '}
              <Link to="/login" className="font-bold text-[#E9C68A] hover:underline">
                Sign In Instead
              </Link>
            </p>

            <div className="flex items-center justify-center gap-2 text-[11px] text-[#A77A67]">
              <ShieldCheck className="w-3.5 h-3.5 text-[#E9C68A]" />
              <span>Personal data protected by India DPDP Compliant Architecture</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};