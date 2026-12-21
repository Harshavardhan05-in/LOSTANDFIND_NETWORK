import React, { useState, useEffect } from 'react';
import { ShieldCheck, AlertTriangle, CheckCircle2, User, Clock, FileText, X, Lock, Eye } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { adminService } from '@/services/admin.service';
import { officerService } from '@/services/officer.service';
import { claimService } from '@/services/claim.service';
import { resolveImageUrl } from '@/lib/constants';
import toast from 'react-hot-toast';

export const ClaimManagementPage: React.FC = () => {
  const [claims, setClaims] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedClaim, setSelectedClaim] = useState<any | null>(null);

  const fetchClaims = async () => {
    setLoading(true);
    try {
      const data = await adminService.getClaims();
      setClaims(data.items || (Array.isArray(data) ? data : []));
    } catch (err: any) {
      toast.error('Failed to load claims.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchClaims();
  }, []);

  const handleOpenEvidenceFile = async (fileUrl: string) => {
    try {
      const { objectUrl } = await claimService.fetchPrivateEvidenceBlobUrl(fileUrl);
      window.open(objectUrl, '_blank', 'noopener,noreferrer');
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || err?.message || 'Unable to open private proof document.');
    }
  };

  const handleDecision = async (claimId: string, status: 'approved' | 'rejected' | 'more_evidence_required') => {
    let reason: string | null = 'Super Admin verified';
    if (status === 'rejected') {
      reason = window.prompt('Reason for rejection:', 'Insufficient proof of ownership');
      if (reason === null) return;
      if (!reason.trim()) {
        toast.error('Please provide a reason when rejecting a claim.');
        return;
      }
    } else if (status === 'more_evidence_required') {
      reason = window.prompt('Specify what additional proof is required from claimant:', 'Please upload purchase invoice or serial number photo');
      if (reason === null) return;
    }

    try {
      await officerService.reviewClaim(claimId, {
        status,
        admin_notes: reason?.trim() || 'Super Admin decision',
        officer_notes: reason?.trim() || 'Super Admin decision',
        rejection_reason: status === 'rejected' ? reason!.trim() : undefined,
      });
      toast.success(`Claim ${status.toUpperCase()} successfully!`);
      setSelectedClaim(null);
      await fetchClaims();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to update claim.');
    }
  };

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Custody Mediation & Disputes
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Claim Oversight & Disputes
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Audit officer decisions, oversee contested claims, and release held bounties.
          </p>
        </div>

        <Badge variant="forest" className="text-xs py-1.5 px-3">
          {claims.filter((c) => c.status === 'appealed' || c.status === 'more_evidence_required').length} Contested Disputes Active
        </Badge>
      </div>

      <div className="space-y-4">
        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading claims...</p>
          </div>
        ) : claims.length === 0 ? (
          <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-3">
            <ShieldCheck className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
            <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">No Active Claims</h3>
            <p className="text-xs text-[#DCC5A3]/80">
              There are currently no ownership claims pending administrative mediation.
            </p>
          </div>
        ) : (
          claims.map((c, idx) => {
            const surfaceClass = idx % 2 === 0
              ? 'bg-[#512638] border-[#A77A67]/50'
              : 'bg-[#302333] border-[#9C5263]/60';

            return (
              <div
                key={c.id}
                className={`rounded-3xl border-2 p-6 sm:p-7 shadow-2xl flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6 ${surfaceClass}`}
              >
                <div className="space-y-2">
                  <div className="flex items-center gap-3">
                    <Badge variant={c.status === 'approved' ? 'forest' : c.status === 'rejected' || c.status === 'appealed' ? 'danger' : 'gold'} className="text-[10px] font-mono font-bold">
                      {c.status ? c.status.toUpperCase() : 'PENDING'}
                    </Badge>
                    <span className="text-xs text-[#E9C68A] font-mono">Claim ID: {c.id.slice(0, 8)}...</span>
                  </div>

                  <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">
                    {c.item_title || 'Item Ownership Verification Claim'}
                  </h3>

                  <div className="flex flex-wrap items-center gap-4 text-xs text-[#DCC5A3]/80">
                    <span>Claimant: <strong className="text-[#F4EAD8]">{c.claimant_id ? `${c.claimant_id.slice(0, 8)}...` : 'User'}</strong></span>
                    <span>•</span>
                    <span>Date: <strong>{c.submitted_at ? new Date(c.submitted_at).toLocaleDateString() : 'Recent'}</strong></span>
                  </div>
                </div>

                <div className="flex items-center gap-3 shrink-0">
                  <Button 
                    variant="outline" 
                    size="sm" 
                    className="border-white/30 text-[#F4EAD8] hover:bg-white/10 text-xs"
                    onClick={() => setSelectedClaim(c)}
                  >
                    <FileText className="w-3.5 h-3.5 mr-1" />
                    <span>Inspect Evidence</span>
                  </Button>
                  {c.status !== 'approved' && (
                    <Button 
                      variant="primary" 
                      size="sm" 
                      className="font-bold text-xs"
                      onClick={() => handleDecision(c.id, 'approved')}
                    >
                      <span>Approve</span>
                    </Button>
                  )}
                  {c.status !== 'rejected' && (
                    <Button 
                      variant="danger" 
                      size="sm" 
                      className="font-bold text-xs"
                      onClick={() => handleDecision(c.id, 'rejected')}
                    >
                      <span>Reject</span>
                    </Button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Evidence Inspection Modal */}
      {selectedClaim && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-4xl rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/50 p-6 sm:p-8 shadow-2xl space-y-6 text-left max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-3">
              <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">
                Two-Sided Verification for Claim #{selectedClaim.id.slice(0, 8)}
              </h3>
              <button 
                onClick={() => setSelectedClaim(null)} 
                className="text-[#DCC5A3]/60 hover:text-[#F4EAD8]"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-4 text-xs text-[#DCC5A3]/90">
              <div>
                <span className="font-semibold text-[#E9C68A] uppercase tracking-wider block mb-1">Status & Notes</span>
                <p>Status: <strong>{selectedClaim.status}</strong></p>
                {selectedClaim.officer_notes && <p className="mt-1">Officer Notes: {selectedClaim.officer_notes}</p>}
                {selectedClaim.admin_notes && <p className="mt-1">Admin Notes: {selectedClaim.admin_notes}</p>}
                {selectedClaim.rejection_reason && <p className="mt-1 text-[#FFA095]">Rejection Reason: {selectedClaim.rejection_reason}</p>}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Section A – Original Found Item Details */}
                <div className="p-4 rounded-2xl bg-[#302333] border border-[#9C5263]/60 space-y-3">
                  <div className="flex items-center gap-2 border-b border-[#9C5263]/40 pb-2">
                    <Lock className="w-3.5 h-3.5 text-[#E9C68A]" />
                    <span className="font-semibold text-[#E9C68A] uppercase tracking-wider">
                      Section A – Original Found Item Details
                    </span>
                  </div>
                  {selectedClaim.found_report?.private_details &&
                  (selectedClaim.found_report.private_details.unique_marks ||
                    selectedClaim.found_report.private_details.hidden_characteristics ||
                    selectedClaim.found_report.private_details.contents_description ||
                    selectedClaim.found_report.private_details.confidential_clues) ? (
                    <div className="space-y-1.5 text-[11px]">
                      {selectedClaim.found_report.private_details.unique_marks && (
                        <p><strong className="text-[#F4EAD8]">Unique Marks:</strong> {selectedClaim.found_report.private_details.unique_marks}</p>
                      )}
                      {selectedClaim.found_report.private_details.hidden_characteristics && (
                        <p><strong className="text-[#F4EAD8]">Hidden Characteristics:</strong> {selectedClaim.found_report.private_details.hidden_characteristics}</p>
                      )}
                      {selectedClaim.found_report.private_details.contents_description && (
                        <p><strong className="text-[#F4EAD8]">Contents Description:</strong> {selectedClaim.found_report.private_details.contents_description}</p>
                      )}
                      {selectedClaim.found_report.private_details.confidential_clues && (
                        <p><strong className="text-[#F4EAD8]">Confidential Clues:</strong> {selectedClaim.found_report.private_details.confidential_clues}</p>
                      )}
                    </div>
                  ) : (
                    <p className="text-[#DCC5A3]/60 italic">No hidden verification details recorded on this found report.</p>
                  )}

                  {selectedClaim.found_report?.description && (
                    <div className="p-3 rounded-xl bg-[#24151D]/60 border border-white/10 space-y-1">
                      <span className="text-[10px] uppercase text-[#E9C68A] font-semibold block">Finder Report Summary</span>
                      <p>{selectedClaim.found_report.description}</p>
                      {Array.isArray(selectedClaim.found_report?.photographs) && selectedClaim.found_report.photographs.length > 0 && (
                        <div className="flex flex-wrap gap-2 pt-1">
                          {selectedClaim.found_report.photographs.map((photo: any) => {
                            const src = resolveImageUrl(photo.thumbnail_url || photo.file_url);
                            if (!src) return null;
                            return (
                              <img
                                key={photo.id}
                                src={src}
                                alt="Found item"
                                className="w-12 h-12 rounded-lg object-cover border border-[#E9C68A]/30"
                              />
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}

                  {selectedClaim.lost_report?.private_details && (
                    <div className="p-3 rounded-xl bg-[#24151D]/60 border border-white/10 space-y-1">
                      <span className="text-[10px] uppercase text-[#E9C68A] font-semibold block">Claimant Lost Report Private Details</span>
                      <p>
                        {[
                          selectedClaim.lost_report.private_details.unique_marks,
                          selectedClaim.lost_report.private_details.hidden_characteristics,
                          selectedClaim.lost_report.private_details.contents_description,
                          selectedClaim.lost_report.private_details.confidential_clues,
                        ]
                          .filter(Boolean)
                          .join(' • ') || 'None recorded.'}
                      </p>
                    </div>
                  )}
                </div>

                {/* Section B – Claimant's Ownership Answers */}
                <div className="p-4 rounded-2xl bg-[#24151D]/40 border border-[#A77A67]/40 space-y-3">
                  <div className="flex items-center gap-2 border-b border-[#A77A67]/30 pb-2">
                    <FileText className="w-3.5 h-3.5 text-[#E9C68A]" />
                    <span className="font-semibold text-[#E9C68A] uppercase tracking-wider">
                      Section B – Claimant&apos;s Ownership Answers
                    </span>
                  </div>

                  <div>
                    <span className="font-semibold text-[#E9C68A] uppercase tracking-wider block mb-2 text-[10px]">Verification Answers</span>
                    {selectedClaim.answers && selectedClaim.answers.length > 0 ? (
                      <div className="space-y-2">
                        {selectedClaim.answers.map((a: any, i: number) => (
                          <div key={i} className="p-3 rounded-xl bg-[#24151D]/60 border border-white/10">
                            <p className="font-mono text-[#F4EAD8]">{a.answer_text}</p>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-[#DCC5A3]/60 italic">No direct Q&amp;A challenge submitted.</p>
                    )}
                  </div>

                  <div>
                    <span className="font-semibold text-[#E9C68A] uppercase tracking-wider block mb-2 text-[10px]">Attached Proof &amp; Documentation</span>
                    {selectedClaim.evidence && selectedClaim.evidence.length > 0 ? (
                      <div className="space-y-2">
                        {selectedClaim.evidence.map((ev: any, i: number) => (
                          <div key={ev.id || i} className="p-3 rounded-xl bg-[#24151D]/60 border border-white/10 flex items-start justify-between gap-2">
                            <div>
                              <Badge variant="gold" className="text-[9px] mb-1">{ev.evidence_type}</Badge>
                              <p>{ev.description || 'Verification document uploaded'}</p>
                            </div>
                            {ev.file_url && (
                              <Button
                                variant="outline"
                                size="sm"
                                onClick={() => handleOpenEvidenceFile(ev.file_url)}
                                className="border-[#E9C68A]/40 text-[#E9C68A] hover:bg-white/10 text-[11px] shrink-0"
                              >
                                <Eye className="w-3.5 h-3.5 mr-1" />
                                <span>View Proof</span>
                              </Button>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-[#DCC5A3]/60 italic">No documentary attachments provided.</p>
                    )}
                  </div>
                </div>
              </div>
            </div>

            <div className="pt-3 flex flex-wrap justify-end gap-2 border-t border-white/10">
              <Button variant="outline" size="sm" onClick={() => setSelectedClaim(null)}>
                Close
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => handleDecision(selectedClaim.id, 'more_evidence_required')}
              >
                Request More Evidence
              </Button>
              <Button
                variant="danger"
                size="sm"
                onClick={() => handleDecision(selectedClaim.id, 'rejected')}
              >
                Reject Claim
              </Button>
              <Button 
                variant="primary" 
                size="sm" 
                onClick={() => handleDecision(selectedClaim.id, 'approved')}
              >
                Approve Claim
              </Button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
};
