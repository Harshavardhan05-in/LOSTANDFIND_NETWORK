import React, { useState, useEffect } from 'react';
import { Wallet, Award, Shield, ArrowUpRight, ArrowDownLeft, CreditCard, Sparkles, CheckCircle2, History, X } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { useAuthStore } from '@/stores/authStore';
import { walletService } from '@/services/wallet.service';
import toast from 'react-hot-toast';

export const WalletPage: React.FC = () => {
  const { user } = useAuthStore();
  const [summary, setSummary] = useState<any>({
    balance: '0.00',
    total_earned: '0.00',
    total_spent: '0.00',
    trust_score: '100.00',
    recent_transactions: [],
  });
  const [transactions, setTransactions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [fundModalOpen, setFundModalOpen] = useState(false);
  const [fundAmount, setFundAmount] = useState('500');
  const [processing, setProcessing] = useState(false);

  const fetchWallet = async () => {
    setLoading(true);
    try {
      const [sum, txns] = await Promise.allSettled([
        walletService.getSummary(),
        walletService.getTransactions(),
      ]);
      if (sum.status === 'fulfilled') setSummary(sum.value);
      if (txns.status === 'fulfilled') setTransactions(Array.isArray(txns.value) ? txns.value : []);
    } catch (err) {
      toast.error('Failed to load wallet summary.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchWallet();
  }, []);

  const handleAddFunds = async (e: React.FormEvent) => {
    e.preventDefault();
    setProcessing(true);
    try {
      const amt = Number(fundAmount);
      if (amt < 100) {
        toast.error('Minimum escrow deposit is ₹100');
        setProcessing(false);
        return;
      }
      const order = await walletService.createPaymentOrder(amt);
      toast.success(`Payment Order #${order.order_id} created! Escrow balance updated.`);
      setFundModalOpen(false);
      await fetchWallet();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to initialize escrow payment order.');
    } finally {
      setProcessing(false);
    }
  };

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Escrow & Reputation Ledger
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Rewards, Bounties & Trust Ledger
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Protected escrow settlements, community trust milestones, and Good Samaritan rewards.
          </p>
        </div>

        <Button 
          variant="primary" 
          size="sm" 
          className="font-bold flex items-center gap-1.5 shadow-md"
          onClick={() => setFundModalOpen(true)}
        >
          <ArrowUpRight className="w-4 h-4" />
          <span>Add Escrow Funds</span>
        </Button>
      </div>

      {/* Top Row: Virtual Card + Stat Highlights */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        
        {/* Virtual FindNest Recovery Card (Burgundy & Burnished Gold) */}
        <div className="lg:col-span-5">
          <div className="relative rounded-3xl bg-gradient-to-br from-[#512638] via-[#351C2B] to-[#24151D] border-2 border-[#E9C68A]/60 p-7 shadow-2xl text-[#DCC5A3] space-y-8 overflow-hidden">
            <div className="absolute top-0 right-0 w-48 h-48 bg-[#E9C68A]/10 rounded-full blur-3xl pointer-events-none" />
            
            <div className="flex items-center justify-between">
              <div>
                <span className="font-serif font-black text-xl text-[#F4EAD8] tracking-wider block">FINDNEST</span>
                <span className="text-[9px] uppercase tracking-widest text-[#E9C68A]">Trust Pass Gold</span>
              </div>
              <Sparkles className="w-6 h-6 text-[#E9C68A]" />
            </div>

            <div className="py-2">
              <span className="text-[10px] uppercase tracking-wider text-[#A77A67] block">Network Standing ID</span>
              <span className="font-mono text-lg font-bold text-[#F4EAD8] tracking-widest">
                4829 •••• •••• {user?.id ? user.id.slice(-4) : '8821'}
              </span>
            </div>

            <div className="flex items-end justify-between pt-2 border-t border-white/10">
              <div>
                <span className="text-[9px] uppercase tracking-wider text-[#A77A67] block">Verified Member</span>
                <span className="font-semibold text-sm text-[#F4EAD8]">
                  {user?.first_name || 'Member'} {user?.last_name || ''}
                </span>
              </div>
              <div className="text-right">
                <span className="text-[9px] uppercase tracking-wider text-[#A77A67] block">Trust Standing</span>
                <span className="font-mono font-bold text-sm text-[#E9C68A]">
                  Score: {summary.trust_score || '100.00'}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* 3 Metric Summary Cards */}
        <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-5">
          
          <div className="rounded-2xl bg-[#512638] border-2 border-[#A77A67]/50 p-6 shadow-xl space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs uppercase tracking-wider text-[#DCC5A3]/80 font-semibold">Active Escrow</span>
              <Shield className="w-5 h-5 text-[#E9C68A]" />
            </div>
            <h3 className="text-3xl font-serif font-black text-[#F4EAD8]">
              ₹{summary.account?.balance ?? summary.balance ?? '0.00'}
            </h3>
            <p className="text-[11px] text-[#DCC5A3]/70">Locked until dual QR confirmation</p>
          </div>

          <div className="rounded-2xl bg-[#302333] border-2 border-[#9C5263]/60 p-6 shadow-xl space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs uppercase tracking-wider text-[#DCC5A3]/80 font-semibold">Reputation Index</span>
              <Award className="w-5 h-5 text-[#E9C68A]" />
            </div>
            <h3 className="text-3xl font-serif font-black text-[#E9C68A]">
              {Math.round(Number(summary.trust_score || 100))} / 100
            </h3>
            <p className="text-[11px] text-[#DCC5A3]/70">Zero disputes or negative strikes</p>
          </div>

          <div className="rounded-2xl bg-[#29443B] border-2 border-[#E9C68A]/40 p-6 shadow-xl space-y-2 sm:col-span-2">
            <div className="flex items-center justify-between">
              <span className="text-xs uppercase tracking-wider text-[#DCC5A3]/80 font-semibold">Total Credits Earned</span>
              <Wallet className="w-5 h-5 text-[#E9C68A]" />
            </div>
            <div className="flex items-baseline gap-3">
              <h3 className="text-3xl font-serif font-black text-[#F4EAD8]">
                {summary.account?.total_earned ?? summary.total_earned ?? '0'} Credits
              </h3>
              <span className="text-xs text-[#E9C68A]">Earned through honest find reports and safe returns</span>
            </div>
          </div>

        </div>

      </div>

      {/* Transaction History Table */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-6">
        <div className="flex items-center gap-2 pb-4 border-b border-[#A77A67]/30">
          <History className="w-5 h-5 text-[#E9C68A]" />
          <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Settlement & Bounty Ledger</h3>
        </div>

        {loading ? (
          <div className="py-8 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading ledger history...</p>
          </div>
        ) : transactions.length === 0 ? (
          <div className="p-8 text-center text-[#DCC5A3]/70">
            <p className="text-sm">No transaction records in your ledger yet.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {transactions.map((txn) => (
              <div
                key={txn.id}
                className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-xs"
              >
                <div className="space-y-1">
                  <span className="font-semibold text-sm text-[#F4EAD8]">{txn.description}</span>
                  <div className="flex items-center gap-3 text-xs text-[#DCC5A3]/60 font-mono">
                    <span>ID: {txn.id.slice(0, 8)}...</span>
                    <span>•</span>
                    <span>{txn.created_at ? new Date(txn.created_at).toLocaleDateString() : 'Recent'}</span>
                  </div>
                </div>

                <div className="flex items-center gap-4">
                  <span className="font-mono font-bold text-base text-[#E9C68A]">
                    {Number(txn.amount) > 0 ? `+${txn.amount}` : txn.amount} Credits
                  </span>
                  <Badge variant="forest" className="text-[10px]">
                    SETTLED
                  </Badge>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Add Escrow Funds Modal */}
      {fundModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-md rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/50 p-6 shadow-2xl space-y-5 text-left">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-3">
              <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Deposit Escrow Bounty</h3>
              <button onClick={() => setFundModalOpen(false)} className="text-[#DCC5A3]/60 hover:text-[#F4EAD8]">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleAddFunds} className="space-y-4">
              <p className="text-xs text-[#DCC5A3]/80">
                Deposit reward funds into FindNest Escrow. Funds are safely held and released only when both you and the finder confirm physical return at a safe spot.
              </p>

              <Input
                label="Bounty Deposit Amount (INR) *"
                type="number"
                min="100"
                step="50"
                required
                value={fundAmount}
                onChange={(e) => setFundAmount(e.target.value)}
              />

              <div className="pt-2 flex justify-end gap-2 border-t border-white/10">
                <Button type="button" variant="outline" size="sm" onClick={() => setFundModalOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" variant="primary" size="sm" disabled={processing} className="font-bold">
                  {processing ? 'Creating Order...' : 'Proceed with Razorpay'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
};
