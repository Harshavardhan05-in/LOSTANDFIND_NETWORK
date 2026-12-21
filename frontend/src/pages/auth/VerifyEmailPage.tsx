import React, { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { Logo } from '@/components/common/Logo';
import { Button } from '@/components/ui/Button';
import { Spinner } from '@/components/ui/Spinner';
import { authService } from '@/services/auth.service';
import { CheckCircle2, XCircle, ArrowRight, ShieldCheck } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';

export const VerifyEmailPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token');

  const [loading, setLoading] = useState(true);
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      setLoading(false);
      setError('Missing verification token in request url.');
      return;
    }

    authService
      .verifyEmail({ token })
      .then(() => {
        setSuccess(true);
      })
      .catch((err: any) => {
        setError(err.response?.data?.message || err.response?.data?.detail || 'Verification token is invalid, used, or expired.');
      })
      .finally(() => {
        setLoading(false);
      });
  }, [token]);

  return (
    <div className="min-h-screen flex flex-col justify-center py-12 px-4 sm:px-6 lg:px-8 bg-[#24151D] text-[#DCC5A3]">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center space-y-3">
        <Logo size="lg" className="justify-center mb-1" />
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40">
          Cryptographic Verification
        </Badge>
        <h2 className="text-3xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Email Verification
        </h2>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="bg-[#351C2B] py-10 px-6 shadow-2xl rounded-3xl sm:px-10 border-2 border-[#A77A67]/40 text-center relative overflow-hidden">
          
          {loading ? (
            <div className="py-8 space-y-4">
              <Spinner size="lg" className="text-[#E9C68A] mx-auto" />
              <p className="text-xs text-[#DCC5A3]/80">Validating cryptographic email signature...</p>
            </div>
          ) : success ? (
            <div className="space-y-6">
              <div className="w-16 h-16 rounded-2xl bg-[#29443B] border-2 border-[#E9C68A]/50 text-[#E9C68A] flex items-center justify-center mx-auto shadow-inner">
                <CheckCircle2 className="w-9 h-9" />
              </div>
              <div className="space-y-2">
                <Badge variant="gold">Identity Verified</Badge>
                <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Email Confirmed</h3>
                <p className="text-xs text-[#DCC5A3]/80 leading-relaxed">
                  Your identity is confirmed. You now possess full authority to register items, claim recoveries, and receive verified notifications.
                </p>
              </div>
              <Link to="/login">
                <Button variant="primary" size="lg" className="w-full font-bold shadow-lg flex items-center justify-center gap-2">
                  <span>Sign In to Recovery Desk</span>
                  <ArrowRight className="w-4 h-4" />
                </Button>
              </Link>
            </div>
          ) : (
            <div className="space-y-6">
              <div className="w-16 h-16 rounded-2xl bg-[#512638] border-2 border-[#FF795E]/40 text-[#FF795E] flex items-center justify-center mx-auto shadow-inner">
                <XCircle className="w-9 h-9" />
              </div>
              <div className="space-y-2">
                <Badge variant="danger">Invalid Signature</Badge>
                <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Verification Failed</h3>
                <p className="text-xs text-[#FF795E] leading-relaxed">{error}</p>
              </div>
              <Link to="/login">
                <Button variant="outline" className="w-full border-[#A77A67]/50 text-[#F4EAD8] hover:bg-[#512638]">
                  Return to Sign In
                </Button>
              </Link>
            </div>
          )}

          <div className="mt-8 pt-5 border-t border-[#A77A67]/30 flex items-center justify-center gap-2 text-[11px] text-[#A77A67]">
            <ShieldCheck className="w-3.5 h-3.5 text-[#E9C68A]" />
            <span>Anti-Spam & Sybil Resistance Verified</span>
          </div>
        </div>
      </div>
    </div>
  );
};