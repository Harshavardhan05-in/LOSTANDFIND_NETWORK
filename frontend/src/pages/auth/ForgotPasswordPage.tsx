import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Logo } from '@/components/common/Logo';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { authService } from '@/services/auth.service';
import { Mail, ShieldCheck, CheckCircle2, ArrowLeft, ArrowRight } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';

export const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [sent, setSent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      await authService.forgotPassword({ email });
      setSent(true);
    } catch (err: any) {
      setError(err.response?.data?.message || err.response?.data?.detail || 'Could not send reset instructions. Please check the address.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8 bg-[#24151D] text-[#DCC5A3]">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center space-y-3">
        <Logo size="lg" className="justify-center mb-1" />
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40">
          Credential Recovery
        </Badge>
        <h2 className="text-3xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Reset your password
        </h2>
        <p className="text-xs text-[#DCC5A3]/75">
          Enter your registered email and we'll dispatch an authorization link
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-[#351C2B] py-9 px-6 shadow-2xl rounded-3xl sm:px-10 border-2 border-[#A77A67]/40 relative overflow-hidden">
          
          {sent ? (
            <div className="text-center space-y-6">
              <div className="w-16 h-16 rounded-2xl bg-[#29443B] border-2 border-[#E9C68A]/50 text-[#E9C68A] flex items-center justify-center mx-auto shadow-inner">
                <CheckCircle2 className="w-9 h-9" />
              </div>
              <div className="space-y-2">
                <Badge variant="gold">Email Dispatched</Badge>
                <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Check your inbox</h3>
                <p className="text-xs text-[#DCC5A3]/80 leading-relaxed">
                  If an account exists for <span className="text-[#E9C68A] font-semibold">{email}</span>, encrypted password reset instructions have been delivered.
                </p>
              </div>
              <Link to="/login">
                <Button variant="outline" className="w-full border-[#A77A67]/50 text-[#F4EAD8] hover:bg-[#512638] flex items-center justify-center gap-2">
                  <ArrowLeft className="w-4 h-4" />
                  <span>Return to Sign In</span>
                </Button>
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-5">
              {error && (
                <div className="p-3.5 rounded-xl bg-[#FF795E]/15 border border-[#FF795E]/30 text-xs font-semibold text-[#FF795E]">
                  {error}
                </div>
              )}

              <Input
                label="Registered Email Address"
                type="email"
                required
                placeholder="you@domain.com"
                leftIcon={<Mail className="w-4 h-4 text-[#A77A67]" />}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />

              <Button
                type="submit"
                variant="primary"
                size="lg"
                className="w-full font-bold shadow-lg flex items-center justify-center gap-2"
                isLoading={loading}
              >
                <span>Send Reset Link</span>
                <ArrowRight className="w-4 h-4" />
              </Button>

              <div className="text-center pt-3 border-t border-[#A77A67]/30">
                <Link to="/login" className="text-xs font-semibold text-[#DCC5A3]/75 hover:text-[#E9C68A] transition-colors flex items-center justify-center gap-1.5">
                  <ArrowLeft className="w-3.5 h-3.5" />
                  <span>Cancel and return to Sign In</span>
                </Link>
              </div>
            </form>
          )}

          <div className="mt-6 flex items-center justify-center gap-2 text-[11px] text-[#A77A67]">
            <ShieldCheck className="w-3.5 h-3.5 text-[#E9C68A]" />
            <span>Secure 60-Minute Expiry Token</span>
          </div>
        </div>
      </div>
    </div>
  );
};