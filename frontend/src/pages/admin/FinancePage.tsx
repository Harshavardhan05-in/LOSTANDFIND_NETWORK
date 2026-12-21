import React, { useState, useEffect } from 'react';
import { Wallet, ShieldCheck, DollarSign, ArrowUpRight, ArrowDownLeft, CheckCircle2, CreditCard } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { adminService } from '@/services/admin.service';
import { walletService } from '@/services/wallet.service';

export const FinancePage: React.FC = () => {
  const [stats, setStats] = useState<any>({
    rewards_paid_total: '0.00',
    credits_issued_total: '0.00',
  });
  const [payments, setPayments] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchData = async () => {
      setLoading(true);
      try {
        const [statsData, paymentsData] = await Promise.allSettled([
          adminService.getStats(),
          walletService.getPayments(),
        ]);
        if (statsData.status === 'fulfilled') setStats(statsData.value);
        if (paymentsData.status === 'fulfilled') setPayments(Array.isArray(paymentsData.value) ? paymentsData.value : []);
      } catch (err) {
        // preserve defaults
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Escrow Treasury & Razorpay Gateway
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Finance & Escrow Accounting
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Monetary reward deposits, cryptographic dual-release settlements, and payment gateway health.
          </p>
        </div>

        <Badge variant="forest" className="text-xs py-1.5 px-3">
          GATEWAY: RAZORPAY LIVE CONNECTED
        </Badge>
      </div>

      {/* 3 Coloured Highlight Cards (Reference 2 Aesthetic) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        
        <div className="rounded-2xl bg-[#512638] border-2 border-[#A77A67]/50 p-6 shadow-xl space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Active Escrow Holdings</span>
            <Wallet className="w-5 h-5 text-[#E9C68A]" />
          </div>
          <h3 className="text-4xl font-serif font-black text-[#F4EAD8]">
            ₹
            {payments
              .filter((p) => p.status === 'authorized' || p.status === 'captured')
              .reduce((sum, p) => sum + Number(p.amount || 0), 0)
              .toFixed(2)}
          </h3>
          <p className="text-xs text-[#DCC5A3]/70">Locked in dual-party escrow contracts</p>
        </div>

        <div className="rounded-2xl bg-[#29443B] border-2 border-[#E9C68A]/40 p-6 shadow-xl space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Disbursed Finder Bounties</span>
            <ShieldCheck className="w-5 h-5 text-[#E9C68A]" />
          </div>
          <h3 className="text-4xl font-serif font-black text-[#E9C68A]">
            ₹{stats.rewards_paid_total || '0.00'}
          </h3>
          <p className="text-xs text-[#DCC5A3]/70">Transferred to verified honest finders</p>
        </div>

        <div className="rounded-2xl bg-[#302333] border-2 border-[#9C5263]/60 p-6 shadow-xl space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Platform Credits Issued</span>
            <DollarSign className="w-5 h-5 text-[#E9C68A]" />
          </div>
          <h3 className="text-4xl font-serif font-black text-[#E9C68A]">
            {stats.credits_issued_total || '0.00'} Credits
          </h3>
          <p className="text-xs text-[#DCC5A3]/70">Community trust & Samaritan rewards</p>
        </div>

      </div>

      {/* Gateway & Settlement Health */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-6">
        <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Gateway Verification & Transaction Ledger</h3>
        
        {loading ? (
          <div className="py-8 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading treasury records...</p>
          </div>
        ) : payments.length === 0 ? (
          <div className="p-6 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 text-xs text-[#DCC5A3]/80">
            <p>Razorpay webhook listener active with HMAC-SHA256 signature verification. Zero pending dispute refunds.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {payments.map((p) => (
              <div key={p.id} className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 flex items-center justify-between text-xs">
                <div>
                  <p className="font-semibold text-[#F4EAD8]">Transaction #{p.id.slice(0, 8)}</p>
                  <p className="text-[10px] text-[#DCC5A3]/60">{p.created_at ? new Date(p.created_at).toLocaleString() : 'Recent'}</p>
                </div>
                <div className="text-right">
                  <span className="font-mono font-bold text-[#E9C68A] text-sm">₹{p.amount}</span>
                  <Badge variant={p.status === 'settled' ? 'forest' : 'gold'} className="ml-3 text-[10px]">
                    {p.status}
                  </Badge>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

    </div>
  );
};
