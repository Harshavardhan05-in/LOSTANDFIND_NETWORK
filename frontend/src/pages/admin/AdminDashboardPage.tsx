import React, { useState, useEffect } from 'react';
import {
  Users,
  FileSearch,
  ShieldAlert,
  Sparkles,
  Wallet,
  ArrowRight,
  ShieldCheck,
  ArchiveRestore,
  Database,
  FileText,
  AlertTriangle,
} from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Link } from 'react-router-dom';
import { adminService, AuditSummary } from '@/services/admin.service';

export const AdminDashboardPage: React.FC = () => {
  const [stats, setStats] = useState<any>({
    total_users: 0,
    active_users: 0,
    suspended_users: 0,
    total_lost_reports: 0,
    total_found_reports: 0,
    active_reports: 0,
    ai_matches_generated: 0,
    successful_recoveries: 0,
    pending_claims: 0,
    disputed_cases: 0,
    active_security_officers: 0,
    credits_issued_total: '0.00',
    rewards_paid_total: '0.00',
  });
  const [auditSummary, setAuditSummary] = useState<AuditSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const [data, summary] = await Promise.all([
          adminService.getStats(),
          adminService.getAuditSummary().catch(() => null),
        ]);
        setStats(data);
        setAuditSummary(summary);
      } catch (err) {
        // preserve defaults
      } finally {
        setLoading(false);
      }
    };
    fetchStats();
  }, []);

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Super Administrator Control Root
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            System Administration Overview
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Regional infrastructure health, security officer roster, multi-state report moderation, and escrow flows.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Badge variant="forest" className="text-xs py-1.5 px-3">
            ALL SYSTEMS NOMINAL
          </Badge>
          <Link to="/admin/settings">
            <Button variant="outline" size="sm" className="border-[#E9C68A]/50 text-[#F4EAD8] hover:bg-[#512638] text-xs">
              Platform Controls
            </Button>
          </Link>
        </div>
      </div>

      {/* 4 Coloured Stats Cards (Reference 2 Aesthetic) */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6">
        
        {/* Card 1: Burgundy Surface */}
        <div className="rounded-2xl bg-[#512638] border-2 border-[#A77A67]/50 p-5 sm:p-6 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Registered Users</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A]">
              <Users className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#F4EAD8]">
            {loading ? '...' : stats.total_users}
          </h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">
            {stats.active_users} active • {stats.suspended_users} suspended
          </p>
        </div>

        {/* Card 2: Plum Surface */}
        <div className="rounded-2xl bg-[#302333] border-2 border-[#9C5263]/60 p-5 sm:p-6 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Active Reports</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#9C5263]/50 flex items-center justify-center text-[#E9C68A]">
              <FileSearch className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#E9C68A]">
            {loading ? '...' : stats.active_reports}
          </h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">
            {stats.total_lost_reports} lost • {stats.total_found_reports} found
          </p>
        </div>

        {/* Card 3: Deep Forest Surface */}
        <div className="rounded-2xl bg-[#29443B] border-2 border-[#E9C68A]/40 p-5 sm:p-6 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">AI Vector Inferences</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#E9C68A]/40 flex items-center justify-center text-[#E9C68A]">
              <Sparkles className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#E9C68A]">
            {loading ? '...' : stats.ai_matches_generated}
          </h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">Cross-modal matches generated</p>
        </div>

        {/* Card 4: Deep Wine Surface */}
        <div className="rounded-2xl bg-[#351C2B] border-2 border-[#A77A67]/50 p-5 sm:p-6 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Rewards & Credits</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A]">
              <Wallet className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#F4EAD8]">
            ₹{loading ? '0.00' : stats.rewards_paid_total}
          </h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">
            {stats.credits_issued_total} Credits in Circulation
          </p>
        </div>

      </div>

      {/* Quick Action Corridors */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Link to="/admin/officers" className="rounded-3xl bg-[#512638] border-2 border-[#A77A67]/40 p-6 shadow-2xl hover:border-[#E9C68A]/60 transition-all block">
          <div className="flex items-center justify-between mb-3">
            <ShieldCheck className="w-6 h-6 text-[#E9C68A]" />
            <ArrowRight className="w-4 h-4 text-[#E9C68A]" />
          </div>
          <h3 className="text-lg font-serif font-bold text-[#F4EAD8]">Security Officer Roster</h3>
          <p className="text-xs text-[#DCC5A3]/75 mt-1">
            {stats.active_security_officers} accredited officers ready across TS & AP. Accredit or adjust jurisdictional posts.
          </p>
        </Link>

        <Link to="/admin/reports" className="rounded-3xl bg-[#302333] border-2 border-[#9C5263]/60 p-6 shadow-2xl hover:border-[#E9C68A]/60 transition-all block">
          <div className="flex items-center justify-between mb-3">
            <FileSearch className="w-6 h-6 text-[#E9C68A]" />
            <ArrowRight className="w-4 h-4 text-[#E9C68A]" />
          </div>
          <h3 className="text-lg font-serif font-bold text-[#F4EAD8]">Report Moderation</h3>
          <p className="text-xs text-[#DCC5A3]/75 mt-1">
            Inspect public item listings, verify private challenge parameters, and close recovered records.
          </p>
        </Link>

        <Link to="/admin/claims" className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 shadow-2xl hover:border-[#E9C68A]/60 transition-all block">
          <div className="flex items-center justify-between mb-3">
            <ShieldAlert className="w-6 h-6 text-[#E9C68A]" />
            <ArrowRight className="w-4 h-4 text-[#E9C68A]" />
          </div>
          <h3 className="text-lg font-serif font-bold text-[#F4EAD8]">Claim Mediation & Disputes</h3>
          <p className="text-xs text-[#DCC5A3]/75 mt-1">
            {stats.pending_claims} claims pending review. Resolve contested ownership challenges.
          </p>
        </Link>
      </div>

      {/* Super Admin Governance & Audit Control Summary */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <Link
          to="/admin/verification"
          className="rounded-2xl bg-[#351C2B] border border-[#A77A67]/40 p-5 hover:border-[#E9C68A]/60 transition-all block"
        >
          <div className="flex items-center justify-between mb-2">
            <ShieldCheck className="w-5 h-5 text-[#E9C68A]" />
            <ArrowRight className="w-4 h-4 text-[#DCC5A3]/60" />
          </div>
          <h4 className="font-serif font-bold text-[#F4EAD8]">Verification Control</h4>
          <p className="text-[11px] text-[#DCC5A3]/70 mt-1">
            Manage questions, answers, appeals, and uploaded evidence.
          </p>
        </Link>

        <Link
          to="/admin/records"
          className="rounded-2xl bg-[#302333] border border-[#9C5263]/50 p-5 hover:border-[#E9C68A]/60 transition-all block"
        >
          <div className="flex items-center justify-between mb-2">
            <Database className="w-5 h-5 text-[#E9C68A]" />
            <ArrowRight className="w-4 h-4 text-[#DCC5A3]/60" />
          </div>
          <h4 className="font-serif font-bold text-[#F4EAD8]">Record Explorer</h4>
          <p className="text-[11px] text-[#DCC5A3]/70 mt-1">
            Search, inspect, and bulk-manage all 12 platform record types.
          </p>
        </Link>

        <Link
          to="/admin/deleted"
          className="rounded-2xl bg-[#29443B] border border-[#E9C68A]/40 p-5 hover:border-[#E9C68A]/70 transition-all block"
        >
          <div className="flex items-center justify-between mb-2">
            <ArchiveRestore className="w-5 h-5 text-[#E9C68A]" />
            <Badge variant="gold" className="text-[10px]">
              {auditSummary?.recoverable_deleted_records ?? 0}
            </Badge>
          </div>
          <h4 className="font-serif font-bold text-[#F4EAD8]">Deleted & Recovery</h4>
          <p className="text-[11px] text-[#DCC5A3]/70 mt-1">
            Restore archived records or permanently purge with confirmation.
          </p>
        </Link>

        <Link
          to="/admin/audit-logs"
          className="rounded-2xl bg-[#512638] border border-[#A77A67]/50 p-5 hover:border-[#E9C68A]/60 transition-all block"
        >
          <div className="flex items-center justify-between mb-2">
            <FileText className="w-5 h-5 text-[#E9C68A]" />
            <span className="text-[11px] font-mono text-[#E9C68A]">
              {auditSummary?.total_actions ?? 0} logs
            </span>
          </div>
          <h4 className="font-serif font-bold text-[#F4EAD8]">Activity History</h4>
          <p className="text-[11px] text-[#DCC5A3]/70 mt-1 flex items-center gap-1.5">
            {auditSummary && auditSummary.total_failed_actions > 0 && (
              <AlertTriangle className="w-3.5 h-3.5 text-amber-300 shrink-0" />
            )}
            <span>
              {auditSummary
                ? `${auditSummary.total_deleted_users} user del • ${auditSummary.total_deleted_records} rec del • ${auditSummary.total_failed_actions} failed`
                : 'Tamper-evident hash-chained audit history.'}
            </span>
          </p>
        </Link>
      </div>

    </div>
  );
};
