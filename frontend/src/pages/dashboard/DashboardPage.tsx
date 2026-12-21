import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Clock,
  Compass,
  FileQuestion,
  MapPin,
  PackageCheck,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Award,
  AlertCircle,
  ExternalLink,
  ChevronRight
} from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { api } from '@/services/api';
import { walletService } from '@/services/wallet.service';

export const DashboardPage: React.FC = () => {
  const { user } = useAuthStore();
  const [stats, setStats] = useState({
    activeReports: 0,
    aiMatches: 0,
    pendingClaims: 0,
    recoveredCount: 0,
    reputationScore: 100,
    walletBalance: 0,
  });
  const [topMatch, setTopMatch] = useState<any | null>(null);
  const [recentReports, setRecentReports] = useState<any[]>([]);
  const [, setLoading] = useState(false);

  useEffect(() => {
    // Fetch user dashboard telemetry
    const fetchDashboardData = async () => {
      setLoading(true);
      try {
        const [reportsRes, matchesRes, claimsRes, walletRes] = await Promise.allSettled([
          api.get('/reports/my?page_size=20'),
          api.get('/matches/my?page_size=5'),
          api.get('/claims/my?page_size=20'),
          walletService.getSummary(),
        ]);

        let actReports = 0;
        let recCount = 0;
        let recReports: any[] = [];
        if (reportsRes.status === 'fulfilled' && reportsRes.value.data) {
          const items = reportsRes.value.data.items || reportsRes.value.data;
          if (Array.isArray(items)) {
            actReports = items.filter((r: any) => r.status === 'active' || r.status === 'submitted').length;
            recCount = items.filter((r: any) => r.status === 'recovered' || r.status === 'returned').length;
            recReports = items.slice(0, 3);
          }
        }

        let matchCount = 0;
        let firstMatch: any | null = null;
        if (matchesRes.status === 'fulfilled' && matchesRes.value.data) {
          const mItems = matchesRes.value.data.items || matchesRes.value.data;
          if (Array.isArray(mItems)) {
            matchCount = typeof matchesRes.value.data.total === 'number' ? matchesRes.value.data.total : mItems.length;
            firstMatch = mItems[0] || null;
          }
        }

        let claimCount = 0;
        if (claimsRes.status === 'fulfilled' && claimsRes.value.data) {
          const cItems = claimsRes.value.data.items || claimsRes.value.data;
          if (Array.isArray(cItems)) {
            claimCount = cItems.filter(
              (c: any) => c.status === 'pending' || c.status === 'under_review' || c.status === 'more_evidence_required'
            ).length;
          }
        }

        const liveWalletBalance =
          walletRes.status === 'fulfilled' && walletRes.value
            ? Number(walletRes.value.account?.balance ?? walletRes.value.balance ?? 0)
            : 0;
        const liveTrustScore =
          walletRes.status === 'fulfilled' && walletRes.value?.trust_score !== undefined
            ? Number(walletRes.value.trust_score)
            : Number(user?.profile?.trust_score ?? 100);

        setStats({
          activeReports: actReports,
          aiMatches: matchCount,
          pendingClaims: claimCount,
          recoveredCount: recCount,
          reputationScore: liveTrustScore,
          walletBalance: liveWalletBalance,
        });
        setTopMatch(firstMatch);
        setRecentReports(recReports);
      } catch (err) {
        // Fallback gracefully
      } finally {
        setLoading(false);
      }
    };

    fetchDashboardData();
  }, [user]);

  return (
    <div className="space-y-8 text-left">
      
      {/* ── WELCOME BANNER ─────────────────────────────────────────── */}
      <div className="relative rounded-3xl bg-gradient-to-r from-[#24151D] via-[#512638] to-[#351C2B] p-6 sm:p-9 text-[#DCC5A3] border-2 border-[#A77A67]/40 shadow-2xl overflow-hidden">
        <div className="absolute top-0 right-0 w-64 h-64 bg-[#E9C68A]/5 rounded-full blur-3xl pointer-events-none" />

        <div className="relative z-10 flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 rounded-full bg-[#24151D]/70 border border-[#E9C68A]/40 px-3 py-1 text-xs font-semibold text-[#E9C68A]">
              <span className="h-2 w-2 rounded-full bg-[#E9C68A] animate-pulse" />
              Regional Recovery Grid — Telangana & Andhra Pradesh
            </div>
            <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
              Welcome back, {user?.first_name || 'Member'}
            </h1>
            <p className="text-xs sm:text-sm text-[#DCC5A3]/80 max-w-xl font-sans">
              Your confidential recovery dashboard. Monitor real-time computer vision matches, verify pending claims, and coordinate protected handovers.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 w-full sm:w-auto">
            <Link to="/dashboard/report-lost" className="flex-1 sm:flex-none">
              <Button variant="primary" size="md" className="w-full font-bold shadow-lg flex items-center justify-center gap-2">
                <span>Report Lost Item</span>
                <ArrowRight className="w-4 h-4" />
              </Button>
            </Link>
            <Link to="/dashboard/report-found" className="flex-1 sm:flex-none">
              <Button variant="outline" size="md" className="w-full border-[#E9C68A]/50 text-[#F4EAD8] hover:bg-[#512638]">
                Report Found Item
              </Button>
            </Link>
          </div>
        </div>
      </div>

      {/* ── 4 COLOURED STATS CARDS (Reference 2 Aesthetic) ──────────── */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6">
        
        {/* Card 1: Burgundy Surface */}
        <div className="rounded-2xl bg-[#512638] border-2 border-[#A77A67]/50 p-5 sm:p-6 shadow-xl transition-all hover:-translate-y-0.5">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Active Reports</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A]">
              <FileQuestion className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#F4EAD8]">{stats.activeReports}</h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">Under neural surveillance</p>
        </div>

        {/* Card 2: Plum Surface */}
        <div className="rounded-2xl bg-[#302333] border-2 border-[#9C5263]/60 p-5 sm:p-6 shadow-xl transition-all hover:-translate-y-0.5">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">AI Matches</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#9C5263]/50 flex items-center justify-center text-[#E9C68A]">
              <Sparkles className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#E9C68A]">{stats.aiMatches}</h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">&gt; 70% confidence matches</p>
        </div>

        {/* Card 3: Deep Wine Surface */}
        <div className="rounded-2xl bg-[#351C2B] border-2 border-[#A77A67]/50 p-5 sm:p-6 shadow-xl transition-all hover:-translate-y-0.5">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Pending Claims</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A]">
              <ShieldCheck className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#F4EAD8]">{stats.pendingClaims}</h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">Awaiting officer review</p>
        </div>

        {/* Card 4: Deep Forest Surface */}
        <div className="rounded-2xl bg-[#29443B] border-2 border-[#E9C68A]/40 p-5 sm:p-6 shadow-xl transition-all hover:-translate-y-0.5">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#DCC5A3]/80">Recovered</span>
            <div className="w-10 h-10 rounded-xl bg-[#24151D]/60 border border-[#E9C68A]/40 flex items-center justify-center text-[#E9C68A]">
              <TrendingUp className="w-5 h-5" />
            </div>
          </div>
          <h3 className="text-3xl font-serif font-black text-[#E9C68A]">{stats.recoveredCount}</h3>
          <p className="text-[11px] text-[#DCC5A3]/60 mt-1">Safely handed back</p>
        </div>

      </div>

      {/* ── MAIN WORKSPACE CONTENT ─────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
        
        {/* Left Column (8 cols): Top Matches & Active Listings */}
        <div className="lg:col-span-8 space-y-8">
          
          {/* AI Matches Highlights */}
          <div className="rounded-3xl bg-[#512638] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl">
            <div className="flex items-center justify-between pb-5 border-b border-[#A77A67]/30 mb-6">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#E9C68A]/40 flex items-center justify-center text-[#E9C68A]">
                  <Sparkles className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Top AI Match Candidates</h3>
                  <p className="text-xs text-[#DCC5A3]/75">CLIP high-dimensional similarity cross-matches</p>
                </div>
              </div>
              <Link to="/dashboard/matches">
                <Button variant="outline" size="sm" className="border-[#E9C68A]/50 text-[#F4EAD8] hover:bg-[#351C2B] text-xs">
                  <span>View All</span>
                  <ChevronRight className="w-3.5 h-3.5 ml-1" />
                </Button>
              </Link>
            </div>

            {topMatch ? (
              <div className="space-y-4">
                <div className="p-4 rounded-2xl bg-[#351C2B] border border-[#A77A67]/40 flex items-center justify-between">
                  <div className="flex items-center gap-4">
                    <div className="w-12 h-12 rounded-xl bg-[#24151D] flex items-center justify-center text-[#E9C68A] font-bold">
                      {Math.round(Number(topMatch.overall_confidence || 0) * 100)}%
                    </div>
                    <div>
                      <h4 className="font-semibold text-[#F4EAD8] text-sm">
                        {topMatch.found_report?.item_name || topMatch.lost_report?.item_name || 'Potential Match Candidate'}
                      </h4>
                      <p className="text-xs text-[#DCC5A3]/60 flex items-center gap-2 mt-0.5">
                        <MapPin className="w-3.5 h-3.5 text-[#E9C68A]" />
                        <span>
                          {topMatch.found_report?.landmark || topMatch.found_report?.district || topMatch.lost_report?.district || 'Regional Recovery Grid'}
                        </span>
                      </p>
                    </div>
                  </div>
                  <Link to="/dashboard/matches">
                    <Button variant="primary" size="sm">Inspect Match</Button>
                  </Link>
                </div>
              </div>
            ) : (
              <div className="rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 py-10 px-6 text-center space-y-3">
                <div className="w-12 h-12 rounded-2xl bg-[#351C2B] border border-[#E9C68A]/40 text-[#E9C68A] flex items-center justify-center mx-auto">
                  <Sparkles className="w-6 h-6" />
                </div>
                <h4 className="font-serif font-bold text-[#F4EAD8] text-base">No High-Confidence Matches Right Now</h4>
                <p className="text-xs text-[#DCC5A3]/75 max-w-md mx-auto leading-relaxed">
                  Our background vector engine continually indexes all new reports across Telangana and Andhra Pradesh. When an item matches your criteria, an instant notification is dispatched.
                </p>
                <div className="pt-2">
                  <Link to="/dashboard/report-lost">
                    <Button variant="primary" size="sm" className="font-bold">
                      Submit a Lost Report
                    </Button>
                  </Link>
                </div>
              </div>
            )}
          </div>

          {/* Recent Reports / Feed */}
          <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl">
            <div className="flex items-center justify-between pb-5 border-b border-[#A77A67]/30 mb-6">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A]">
                  <Compass className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">My Active Recovery Items</h3>
                  <p className="text-xs text-[#DCC5A3]/75">Track the live recovery status of your reports</p>
                </div>
              </div>
              <Link to="/dashboard/my-reports">
                <Button variant="outline" size="sm" className="border-[#A77A67]/50 text-[#F4EAD8] hover:bg-[#512638] text-xs">
                  <span>Manage Reports</span>
                  <ChevronRight className="w-3.5 h-3.5 ml-1" />
                </Button>
              </Link>
            </div>

            {recentReports.length > 0 ? (
              <div className="space-y-3">
                {recentReports.map((report, idx) => (
                  <div key={idx} className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 flex items-center justify-between">
                    <div>
                      <Badge variant={report.type === 'lost' ? 'danger' : 'forest'} className="mb-1 text-[10px]">
                        {report.type?.toUpperCase()}
                      </Badge>
                      <h4 className="font-semibold text-[#F4EAD8] text-sm">{report.item_name || report.title}</h4>
                      <p className="text-xs text-[#DCC5A3]/60 flex items-center gap-2 mt-0.5">
                        <MapPin className="w-3 h-3 text-[#E9C68A]" />
                        <span>{report.district || report.location_district || 'Telangana'}</span>
                      </p>
                    </div>
                    <Link to={`/dashboard/my-reports`}>
                      <Button variant="outline" size="sm" className="text-xs border-[#A77A67]/40 text-[#F4EAD8]">
                        Details
                      </Button>
                    </Link>
                  </div>
                ))}
              </div>
            ) : (
              <div className="rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 py-8 px-6 text-center space-y-2">
                <p className="text-xs text-[#DCC5A3]/75">You have not submitted any active lost or found reports yet.</p>
                <div className="flex justify-center gap-3 pt-2">
                  <Link to="/dashboard/report-lost">
                    <Button variant="primary" size="sm">Report Lost Item</Button>
                  </Link>
                  <Link to="/dashboard/report-found">
                    <Button variant="outline" size="sm" className="border-[#A77A67]/40 text-[#F4EAD8]">Report Found Item</Button>
                  </Link>
                </div>
              </div>
            )}
          </div>

        </div>

        {/* Right Column (4 cols): Trust Score, Security & Fast Actions */}
        <div className="lg:col-span-4 space-y-6">
          
          {/* Trust & Reputation Card */}
          <div className="rounded-3xl bg-[#302333] border-2 border-[#9C5263]/50 p-6 sm:p-7 shadow-2xl space-y-5">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-serif font-bold text-[#F4EAD8]">Platform Trust Level</h3>
              <Badge variant="gold" className="text-[10px]">Verified</Badge>
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="text-[#DCC5A3]/80">Reputation Index</span>
                <span className="font-bold text-[#E9C68A] text-sm">{stats.reputationScore} / 100</span>
              </div>
              <div className="w-full bg-[#24151D] h-2.5 rounded-full overflow-hidden border border-[#A77A67]/30">
                <div 
                  className="bg-gradient-to-r from-[#9C5263] to-[#E9C68A] h-full rounded-full transition-all duration-500" 
                  style={{ width: `${Math.min(stats.reputationScore, 100)}%` }}
                />
              </div>
            </div>

            <div className="p-3.5 rounded-xl bg-[#24151D]/60 border border-[#A77A67]/30 flex items-center justify-between text-xs">
              <span className="text-[#DCC5A3]/80">Platform Wallet</span>
              <span className="font-mono font-bold text-[#F4EAD8]">₹{stats.walletBalance.toFixed(2)}</span>
            </div>

            <Link to="/dashboard/wallet">
              <Button variant="outline" size="sm" className="w-full border-[#9C5263] text-[#F4EAD8] hover:bg-[#512638] text-xs">
                Inspect Escrow & Rewards
              </Button>
            </Link>
          </div>

          {/* Safe Handover Protocols Card */}
          <div className="rounded-3xl bg-[#29443B] border-2 border-[#E9C68A]/40 p-6 sm:p-7 shadow-2xl space-y-4">
            <div className="flex items-center gap-2 text-[#E9C68A]">
              <ShieldCheck className="w-5 h-5" />
              <h3 className="text-base font-serif font-bold text-[#F4EAD8]">Handover Protocols</h3>
            </div>
            
            <div className="space-y-3 text-xs text-[#DCC5A3]/90 leading-relaxed">
              <div className="flex items-start gap-2.5">
                <span className="text-[#E9C68A] font-bold">1.</span>
                <span>Select an official CCTV-monitored Safe Spot desk.</span>
              </div>
              <div className="flex items-start gap-2.5">
                <span className="text-[#E9C68A] font-bold">2.</span>
                <span>Never transfer advance courier fees or reveal private OTPs.</span>
              </div>
              <div className="flex items-start gap-2.5">
                <span className="text-[#E9C68A] font-bold">3.</span>
                <span>Dual QR validation releases escrow credits automatically.</span>
              </div>
            </div>

            <Link to="/how-it-works">
              <Button variant="outline" size="sm" className="w-full border-[#E9C68A]/40 text-[#F4EAD8] hover:bg-[#24151D] text-xs">
                Read Safe Exchange Guide
              </Button>
            </Link>
          </div>

          {/* Emergency Support Desk */}
          <div className="rounded-2xl bg-[#24151D] border border-[#A77A67]/40 p-5 shadow-xl space-y-2">
            <p className="text-xs font-semibold text-[#E9C68A] uppercase tracking-wider">Priority Helpline</p>
            <p className="text-xs text-[#DCC5A3]/80">
              Need assistance with an active disputed recovery?
            </p>
            <Link to="/contact" className="inline-flex items-center gap-1.5 text-xs font-bold text-[#E9C68A] hover:underline pt-1">
              <span>Open Concierge Ticket</span>
              <ExternalLink className="w-3 h-3" />
            </Link>
          </div>

        </div>

      </div>

    </div>
  );
};