import React, { useState, useEffect } from 'react';
import { Sparkles, SlidersHorizontal, ArrowRight, ShieldCheck, MapPin, Eye, CheckCircle2, XCircle, Cpu, Calendar, FileQuestion } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Link } from 'react-router-dom';
import { api } from '@/services/api';
import { canClaimReport } from '@/lib/claimEligibility';
import { useAuthStore } from '@/stores/authStore';
import toast from 'react-hot-toast';

export const MatchesPage: React.FC = () => {
  const { user } = useAuthStore();
  const [threshold, setThreshold] = useState(50);
  const [matches, setMatches] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchMatches = async () => {
    setLoading(true);
    try {
      const res = await api.get('/matches/my', {
        params: { min_confidence: threshold / 100, page_size: 50 },
      });
      const items = res.data.items || (Array.isArray(res.data) ? res.data : []);
      setMatches(items);
    } catch (err: any) {
      setMatches([]);
      toast.error(err.response?.data?.message || err.response?.data?.detail || 'Failed to load matches.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMatches();
  }, [threshold]);

  const handleDismiss = async (matchId: string) => {
    try {
      await api.post(`/matches/${matchId}/dismiss`);
      toast.success('Match dismissed.');
      await fetchMatches();
    } catch (err: any) {
      toast.error('Failed to dismiss match.');
    }
  };

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Multimodal Vector Engine
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Potential Item Matches
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Real-time neural comparisons combining CLIP visual embeddings (40%), semantics (30%), geospatial proximity (15%), and temporal decay (15%).
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Badge variant="rosewood" className="text-xs py-1.5 px-3">
            Active Filter: &ge; {threshold}%
          </Badge>
          <Button 
            variant="outline" 
            size="sm" 
            className="border-[#E9C68A]/50 text-[#F4EAD8] hover:bg-[#512638] text-xs"
            onClick={() => setThreshold(threshold === 50 ? 75 : 50)}
          >
            <SlidersHorizontal className="w-3.5 h-3.5 mr-1.5 text-[#E9C68A]" />
            <span>{threshold === 50 ? 'High-Confidence Only (&ge; 75%)' : 'Show All Candidates (&ge; 50%)'}</span>
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="py-16 text-center text-[#DCC5A3]/70">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
          <p className="mt-3 text-sm">Evaluating cross-modal vector distances...</p>
        </div>
      ) : matches.length === 0 ? (
        <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-4 shadow-2xl">
          <Sparkles className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
          <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">No Potential Matches Found</h3>
          <p className="text-xs text-[#DCC5A3]/80 max-w-md mx-auto">
            The multimodal AI engine scans opposite reports continuously across Telangana & AP corridors. When a candidate reaches &ge; {threshold}% confidence, it will appear here immediately.
          </p>
          <div className="flex justify-center gap-3 pt-2">
            <Link to="/dashboard/report-lost">
              <Button variant="danger" size="sm" className="font-bold text-xs">
                Report a Lost Item
              </Button>
            </Link>
            <Link to="/dashboard/report-found">
              <Button variant="primary" size="sm" className="font-bold text-xs">
                Report a Found Item
              </Button>
            </Link>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          {matches.map((match, idx) => {
            const confidencePercent = Math.round(Number(match.overall_confidence || 0) * 100);
            const surfaceClass = idx % 3 === 0
              ? 'bg-[#512638] border-[#A77A67]/50'
              : idx % 3 === 1
              ? 'bg-[#302333] border-[#9C5263]/60'
              : 'bg-[#351C2B] border-[#A77A67]/50';

            const lostTitle = match.lost_report?.item_name || 'Lost Belonging';
            const foundTitle = match.found_report?.item_name || 'Found Belonging';
            const foundStation = match.found_report?.landmark || match.found_report?.district || 'Transit Post';

            return (
              <div
                key={match.id}
                className={`rounded-3xl border-2 p-6 sm:p-8 shadow-2xl space-y-6 ${surfaceClass}`}
              >
                {/* Match Score Strip */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-white/10">
                  <div className="flex items-center gap-3">
                    <div className="w-12 h-12 rounded-2xl bg-[#E9C68A]/20 border border-[#E9C68A]/40 flex items-center justify-center font-mono font-black text-xl text-[#E9C68A]">
                      {confidencePercent}%
                    </div>
                    <div>
                      <span className="text-xs font-semibold uppercase tracking-wider text-[#E9C68A] block">
                        Multimodal Confidence Index
                      </span>
                      <p className="text-xs text-[#DCC5A3]/80">
                        Evaluated across visual embedding, semantics, and proximity.
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <Button 
                      variant="outline" 
                      size="sm" 
                      className="border-white/20 text-[#DCC5A3] hover:bg-white/10 text-xs"
                      onClick={() => handleDismiss(match.id)}
                    >
                      <XCircle className="w-3.5 h-3.5 mr-1" />
                      <span>Dismiss</span>
                    </Button>
                    {canClaimReport(
                      match.found_report || { type: 'found', user_id: undefined },
                      user?.id
                    ) &&
                      (!match.lost_report?.user_id || !user?.id || match.lost_report.user_id === user.id) && (
                        <Link
                          to={`/dashboard/claims?lost_report_id=${encodeURIComponent(match.lost_report_id)}&found_report_id=${encodeURIComponent(match.found_report_id)}&match_id=${encodeURIComponent(match.id)}`}
                        >
                          <Button variant="primary" size="sm" className="font-bold flex items-center gap-1.5 text-xs">
                            <span>Submit Ownership Claim</span>
                            <ArrowRight className="w-3.5 h-3.5" />
                          </Button>
                        </Link>
                      )}
                  </div>
                </div>

                {/* Items Comparison Columns */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  {/* Lost item */}
                  <div className="p-4 rounded-2xl bg-[#24151D]/60 border border-white/10 space-y-2">
                    <Badge variant="danger" className="text-[10px]">YOUR LOST REPORT</Badge>
                    <h4 className="font-serif font-bold text-lg text-[#F4EAD8]">{lostTitle}</h4>
                    <p className="text-xs text-[#DCC5A3]/80">
                      {match.lost_report?.description || 'Registered lost report.'}
                    </p>
                  </div>

                  {/* Found item */}
                  <div className="p-4 rounded-2xl bg-[#24151D]/60 border border-white/10 space-y-2">
                    <Badge variant="forest" className="text-[10px]">CORRIDOR FOUND REPORT</Badge>
                    <h4 className="font-serif font-bold text-lg text-[#F4EAD8]">{foundTitle}</h4>
                    <p className="text-xs text-[#DCC5A3]/80">
                      Location: <strong>{foundStation}</strong>
                    </p>
                  </div>
                </div>

                {/* Breakdown Sub-Scores */}
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2 text-xs">
                  <div className="p-3 rounded-xl bg-[#24151D]/40 border border-white/5">
                    <span className="text-[#DCC5A3]/60 block text-[10px] uppercase">CLIP Vision</span>
                    <span className="font-mono font-bold text-[#E9C68A]">
                      {match.image_similarity !== null && match.image_similarity !== undefined
                        ? `${Math.round(Number(match.image_similarity) * 100)}%`
                        : 'N/A'}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl bg-[#24151D]/40 border border-white/5">
                    <span className="text-[#DCC5A3]/60 block text-[10px] uppercase">NLP Semantics</span>
                    <span className="font-mono font-bold text-[#E9C68A]">
                      {match.text_similarity !== null && match.text_similarity !== undefined
                        ? `${Math.round(Number(match.text_similarity) * 100)}%`
                        : 'N/A'}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl bg-[#24151D]/40 border border-white/5">
                    <span className="text-[#DCC5A3]/60 block text-[10px] uppercase">Geo Corridor</span>
                    <span className="font-mono font-bold text-[#E9C68A]">
                      {match.location_similarity !== null && match.location_similarity !== undefined
                        ? `${Math.round(Number(match.location_similarity) * 100)}%`
                        : 'N/A'}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl bg-[#24151D]/40 border border-white/5">
                    <span className="text-[#DCC5A3]/60 block text-[10px] uppercase">Temporal Window</span>
                    <span className="font-mono font-bold text-[#E9C68A]">
                      {match.time_similarity !== null && match.time_similarity !== undefined
                        ? `${Math.round(Number(match.time_similarity) * 100)}%`
                        : 'N/A'}
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

    </div>
  );
};
