import React, { useState, useEffect } from 'react';
import { ShieldCheck, Clock, MapPin, CheckCircle2, AlertCircle, ArrowRight, QrCode, FileText, UserCheck, ShieldAlert } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Link } from 'react-router-dom';
import { api } from '@/services/api';
import toast from 'react-hot-toast';

export const ClaimsPage: React.FC = () => {
  const [activeFilter, setActiveFilter] = useState<'all' | 'pending' | 'approved'>('all');
  const [claims, setClaims] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchClaims = async () => {
    setLoading(true);
    try {
      const res = await api.get('/claims/my?page_size=50');
      const items = res.data.items || (Array.isArray(res.data) ? res.data : []);
      setClaims(items);
    } catch (err: any) {
      setClaims([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchClaims();
  }, []);

  const filteredClaims = claims.filter((c) => {
    if (activeFilter === 'pending') return c.status !== 'approved';
    if (activeFilter === 'approved') return c.status === 'approved';
    return true;
  });

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Verification & Custody Pipeline
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Ownership Claims & Custody Handover
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Track ownership proof assessments, security officer evaluations, and cryptographic handover tokens.
          </p>
        </div>

        <Link to="/how-it-works">
          <Button variant="outline" size="sm" className="border-[#E9C68A]/50 text-[#F4EAD8] hover:bg-[#512638] text-xs">
            Review Safe Spot Protocol
          </Button>
        </Link>
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center gap-2 border-b border-[#A77A67]/30 pb-3">
        {(['all', 'pending', 'approved'] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveFilter(tab)}
            className={`px-4 py-2 rounded-xl text-xs font-semibold uppercase tracking-wider transition-all ${
              activeFilter === tab
                ? 'bg-[#E9C68A] text-[#24151D] shadow-md font-bold'
                : 'bg-[#351C2B] text-[#DCC5A3]/80 hover:text-[#F4EAD8]'
            }`}
          >
            {tab === 'all' ? 'All Claims' : tab === 'approved' ? 'Verified Handovers' : 'In Adjudication'}
          </button>
        ))}
      </div>

      {/* Claims Grid */}
      <div className="space-y-6">
        {loading ? (
          <div className="py-16 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading ownership verification claims...</p>
          </div>
        ) : filteredClaims.length === 0 ? (
          <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-4 shadow-2xl">
            <ShieldCheck className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
            <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">No Active Claims Found</h3>
            <p className="text-xs text-[#DCC5A3]/80 max-w-md mx-auto">
              When an item matches your lost report or you submit an ownership challenge on a found belonging, the review workflow and QR handover token will appear here.
            </p>
            <div className="flex justify-center gap-3 pt-2">
              <Link to="/dashboard/matches">
                <Button variant="primary" size="sm" className="text-xs">
                  Discover AI Matches
                </Button>
              </Link>
            </div>
          </div>
        ) : (
          filteredClaims.map((claim, idx) => {
            const surfaceClass = claim.status === 'approved'
              ? 'bg-[#29443B] border-[#E9C68A]/40'
              : idx % 2 === 0
              ? 'bg-[#512638] border-[#A77A67]/50'
              : 'bg-[#302333] border-[#9C5263]/60';

            const isApproved = claim.status === 'approved';
            const code = claim.handover_code || `FN-${claim.id.slice(0, 4).toUpperCase()}`;

            return (
              <div
                key={claim.id}
                className={`rounded-3xl border-2 p-6 sm:p-8 shadow-2xl transition-all ${surfaceClass}`}
              >
                <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6 pb-6 border-b border-white/10">
                  <div className="space-y-2">
                    <div className="flex items-center gap-3">
                      <Badge variant={isApproved ? 'forest' : 'gold'} className="text-xs font-mono font-bold">
                        {isApproved ? 'OFFICER APPROVED' : (claim.status || 'UNDER REVIEW').toUpperCase()}
                      </Badge>
                      <span className="text-xs text-[#DCC5A3]/70 font-mono">Claim ID: {claim.id.slice(0, 8)}...</span>
                    </div>
                    <h3 className="text-2xl font-serif font-bold text-[#F4EAD8]">
                      {claim.item_title || 'Item Ownership Claim'}
                    </h3>
                    <p className="text-xs text-[#DCC5A3]/80 flex items-center gap-2">
                      <UserCheck className="w-3.5 h-3.5 text-[#E9C68A]" />
                      <span>
                        Assigned Authority: <strong>{claim.assigned_officer_id ? `Station Officer (#${claim.assigned_officer_id.slice(0, 6)})` : 'Corridor Desk Officer'}</strong>
                      </span>
                    </p>
                  </div>

                  {isApproved ? (
                    <div className="p-4 rounded-2xl bg-[#24151D]/80 border-2 border-[#E9C68A]/50 text-center shrink-0">
                      <p className="text-[10px] text-[#E9C68A] uppercase tracking-wider font-bold">Handover QR Token</p>
                      <p className="text-2xl font-mono font-black text-[#F4EAD8] tracking-widest my-1">{code}</p>
                      <p className="text-[10px] text-[#DCC5A3]/60">Present to station officer</p>
                    </div>
                  ) : (
                    <Badge variant="rosewood" className="text-xs py-2 px-3">
                      Evaluation In Progress
                    </Badge>
                  )}
                </div>

                <div className="pt-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-xs">
                  <div className="text-[#DCC5A3]/80 space-y-1">
                    <p>Submitted: <strong>{claim.submitted_at ? new Date(claim.submitted_at).toLocaleDateString() : 'Recent'}</strong></p>
                    {claim.officer_notes && <p>Officer Notes: <em>{claim.officer_notes}</em></p>}
                  </div>

                  <Link to="/dashboard/messages">
                    <Button variant="outline" size="sm" className="border-white/30 text-[#F4EAD8] hover:bg-white/10 text-xs">
                      Supervised Handover Chat
                    </Button>
                  </Link>
                </div>
              </div>
            );
          })
        )}
      </div>

    </div>
  );
};
