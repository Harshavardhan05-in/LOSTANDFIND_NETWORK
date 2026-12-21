import React, { useState, useEffect } from 'react';
import { ShieldCheck, Clock, CheckCircle2, AlertTriangle, UserCheck, ArrowRight, Eye, Check, X, QrCode } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Link } from 'react-router-dom';
import { officerService } from '@/services/officer.service';
import toast from 'react-hot-toast';

export const OfficerDashboardPage: React.FC = () => {
  const [onDuty, setOnDuty] = useState(true);
  const [stats, setStats] = useState<any>({
    officer_name: 'Security Officer',
    badge_number: 'TS-SEC-412',
    is_available: true,
    active_assigned_claims: 0,
    pending_unassigned_claims: 0,
    overseeing_handovers: 0,
  });
  const [cases, setCases] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [dash, caseList] = await Promise.allSettled([
        officerService.getDashboard(),
        officerService.getCases(),
      ]);
      if (dash.status === 'fulfilled') {
        setStats(dash.value);
        setOnDuty(Boolean(dash.value.is_available));
      }
      if (caseList.status === 'fulfilled') {
        setCases(Array.isArray(caseList.value) ? caseList.value : []);
      }
    } catch (err) {
      // defaults preserved
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleToggleDuty = async () => {
    const nextState = !onDuty;
    try {
      await officerService.updateDuty({ is_available: nextState });
      setOnDuty(nextState);
      toast.success(`Duty status updated: ${nextState ? 'On Active Duty' : 'Off Duty'}`);
    } catch (err: any) {
      toast.error('Failed to update duty status.');
    }
  };

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Station Custody & Adjudication Console
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Security Officer Workspace
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Officer {stats.officer_name} ({stats.badge_number}) • Evaluate proof challenges, authorize physical item returns, and record verified handovers.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Badge variant={onDuty ? 'forest' : 'danger'} className="text-xs py-1.5 px-3">
            {onDuty ? 'ON ACTIVE DUTY' : 'OFF DUTY'}
          </Badge>
          <Button 
            variant="outline" 
            size="sm" 
            className="border-[#E9C68A]/50 text-[#F4EAD8] hover:bg-[#512638] text-xs"
            onClick={handleToggleDuty}
          >
            {onDuty ? 'Switch to Off Duty' : 'Go On Active Duty'}
          </Button>
        </div>
      </div>

      {/* 4 Coloured Stats Cards (Reference 2 Aesthetic) */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6">
        
        {/* Card 1: Burgundy Surface */}
        <div className="rounded-2xl bg-[#512638] border-2 border-[#A77A67]/50 p-5 sm:p-6 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Active Cases</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A]">
              <Clock className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#F4EAD8]">
            {stats.active_assigned_claims ?? cases.length}
          </h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">Assigned to your queue</p>
        </div>

        {/* Card 2: Plum Surface */}
        <div className="rounded-2xl bg-[#302333] border-2 border-[#9C5263]/60 p-5 sm:p-6 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Pending Reviews</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#9C5263]/50 flex items-center justify-center text-[#E9C68A]">
              <AlertTriangle className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#E9C68A]">
            {stats.pending_unassigned_claims || 0}
          </h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">Awaiting proof evaluation</p>
        </div>

        {/* Card 3: Deep Forest Surface */}
        <div className="rounded-2xl bg-[#29443B] border-2 border-[#E9C68A]/40 p-5 sm:p-6 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Scheduled Handovers</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#E9C68A]/40 flex items-center justify-center text-[#E9C68A]">
              <CheckCircle2 className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#E9C68A]">
            {stats.overseeing_handovers || 0}
          </h3>
          <p className="text-[11px] text-[#DCC5A3]/70 mt-1">At your station desk</p>
        </div>

        {/* Card 4: Deep Wine Surface */}
        <div className="rounded-2xl bg-[#351C2B] border-2 border-[#A77A67]/50 p-5 sm:p-6 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Clearance Authority</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A]">
              <ShieldCheck className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#F4EAD8]">Level 2</h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">Zero-Knowledge Authorized</p>
        </div>

      </div>

      {/* Case Adjudication Queue */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-serif font-bold text-[#F4EAD8]">Active Case Queue</h2>
          <Link to="/officer/cases" className="text-xs text-[#E9C68A] hover:underline flex items-center gap-1 font-semibold">
            <span>Open Adjudication Workbench</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading assigned cases...</p>
          </div>
        ) : cases.length === 0 ? (
          <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-8 text-center space-y-3">
            <ShieldCheck className="w-10 h-10 text-[#E9C68A] mx-auto opacity-70" />
            <p className="text-sm font-semibold text-[#F4EAD8]">No active cases assigned to your queue.</p>
            <p className="text-xs text-[#DCC5A3]/70">New claims matched in your corridor will automatically appear here.</p>
          </div>
        ) : (
          cases.map((c, idx) => {
            const surfaceClass = idx % 2 === 0
              ? 'bg-[#512638] border-[#A77A67]/50'
              : 'bg-[#302333] border-[#9C5263]/60';

            return (
              <div
                key={c.id}
                className={`rounded-3xl border-2 p-6 shadow-2xl flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6 ${surfaceClass}`}
              >
                <div className="space-y-2">
                  <div className="flex items-center gap-3">
                    <Badge variant={c.status === 'approved' ? 'forest' : 'gold'} className="text-[10px] font-mono font-bold">
                      {c.status ? c.status.replace('_', ' ').toUpperCase() : 'UNDER REVIEW'}
                    </Badge>
                    <span className="text-xs text-[#E9C68A] font-mono">ID: {c.id.slice(0, 8)}...</span>
                  </div>

                  <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">
                    {c.item_title || 'Claim Under Custody Triage'}
                  </h3>

                  <div className="flex flex-wrap items-center gap-3 text-xs text-[#DCC5A3]/75">
                    <span>Claimant ID: <strong>{c.claimant_id ? `${c.claimant_id.slice(0, 8)}...` : 'User'}</strong></span>
                    <span>•</span>
                    <span>Date: <strong>{c.submitted_at ? new Date(c.submitted_at).toLocaleDateString() : 'Recent'}</strong></span>
                  </div>
                </div>

                <Link to="/officer/cases">
                  <Button variant="primary" size="sm" className="font-bold flex items-center gap-1.5 text-xs">
                    <Eye className="w-3.5 h-3.5" />
                    <span>Review Proofs</span>
                  </Button>
                </Link>
              </div>
            );
          })
        )}
      </div>

    </div>
  );
};
