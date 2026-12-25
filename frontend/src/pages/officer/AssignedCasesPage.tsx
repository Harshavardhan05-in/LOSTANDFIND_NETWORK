import React, { useState, useEffect } from 'react';
import { ShieldCheck, FileText, CheckCircle2, Lock, Eye, Phone, Clock } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { officerService } from '@/services/officer.service';
import { ClaimHistoryEntry, claimService } from '@/services/claim.service';
import { useAuthStore } from '@/stores/authStore';
import { resolveImageUrl } from '@/lib/constants';
import toast from 'react-hot-toast';

export const AssignedCasesPage: React.FC = () => {
  const { user } = useAuthStore();
  const [cases, setCases] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedCase, setSelectedCase] = useState<any | null>(null);
  const [decisionMade, setDecisionMade] = useState<string | null>(null);
  const [handoverCode, setHandoverCode] = useState<string | null>(null);
  const [showHistory, setShowHistory] = useState(false);
  const [historyEntries, setHistoryEntries] = useState<ClaimHistoryEntry[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  const fetchCases = async () => {
    setLoading(true);
    try {
      const data = await officerService.getCases();
      const items = Array.isArray(data) ? data : [];
      setCases(items);
      if (items.length > 0) {
        setSelectedCase((prev: any) => {
          if (!prev) return items[0];
          return items.find((item: any) => item.id === prev.id) || items[0];
        });
      } else {
        setSelectedCase(null);
      }
    } catch (err: any) {
      toast.error('Failed to load assigned cases.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCases();
  }, []);

  const handleOpenEvidenceFile = async (fileUrl: string) => {
    try {
      const { objectUrl } = await claimService.fetchPrivateEvidenceBlobUrl(fileUrl);
      window.open(objectUrl, '_blank', 'noopener,noreferrer');
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || err?.message || 'Unable to open private proof document.');
    }
  };

  const handleToggleHistory = async () => {
    if (!selectedCase) return;
    if (showHistory) {
      setShowHistory(false);
      return;
    }
    setShowHistory(true);
    setLoadingHistory(true);
    try {
      const res = await claimService.getClaimHistory(selectedCase.id, { page: 1, page_size: 50 });
      setHistoryEntries(res.items || []);
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Unable to load verification history.');
      setHistoryEntries([]);
    } finally {
      setLoadingHistory(false);
    }
  };

  const handleAppealDecision = async (decision: 'upheld' | 'overturned') => {
    if (!selectedCase) return;
    const activeAppeal = (selectedCase.appeals || []).find(
      (ap: any) => ap.status === 'submitted' || ap.status === 'under_review'
    );
    if (!activeAppeal) return;
    const reason = window.prompt(
      decision === 'overturned'
        ? 'Reason for overturning the rejection and approving ownership:'
        : 'Reason for upholding the original rejection:',
      ''
    );
    if (reason === null) return;
    if (reason.trim().length < 5) {
      toast.error('Please enter a decision reason of at least 5 characters.');
      return;
    }
    try {
      const updated = await claimService.reviewAppeal(selectedCase.id, activeAppeal.id, {
        decision,
        decision_reason: reason.trim(),
      });
      setHandoverCode(updated.handover_code || `FN-${selectedCase.id.slice(0, 4).toUpperCase()}`);
      setDecisionMade(decision === 'overturned' ? 'approved' : 'appeal upheld');
      toast.success(`Appeal ${decision.toUpperCase()} successfully!`);
      await fetchCases();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Failed to record appeal decision.');
    }
  };

  const handleDecision = async (status: 'approved' | 'rejected' | 'more_evidence_required') => {
    if (!selectedCase) return;

    let reason: string | null = null;
    if (status === 'rejected') {
      reason = window.prompt('Specify reason for rejecting this claim:', 'Discrepancy in item description');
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
      const updated = await officerService.reviewClaim(selectedCase.id, {
        status,
        officer_notes: reason?.trim() || 'Verified by station officer',
        rejection_reason: status === 'rejected' ? reason!.trim() : undefined,
      });

      const code = updated.handover_code || `FN-${selectedCase.id.slice(0, 4).toUpperCase()}`;
      setHandoverCode(code);
      setDecisionMade(status);
      toast.success(`Claim successfully marked ${status.toUpperCase()}!`);
      await fetchCases();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to update case decision.');
    }
  };

  const activeAppealForSelected =
    selectedCase?.status === 'appealed'
      ? (selectedCase.appeals || []).find(
          (ap: any) => ap.status === 'submitted' || ap.status === 'under_review'
        ) || null
      : null;

  const isRecusedOriginalReviewer = Boolean(
    activeAppealForSelected &&
      user?.id &&
      user?.role !== 'super_admin' &&
      activeAppealForSelected.original_reviewer_id === user.id
  );

  const isAssignedToOtherReviewer = Boolean(
    activeAppealForSelected &&
      user?.id &&
      user?.role !== 'super_admin' &&
      activeAppealForSelected.assigned_reviewer_id &&
      activeAppealForSelected.assigned_reviewer_id !== user.id
  );

  const isAuthorizedAppealReviewer = Boolean(
    activeAppealForSelected &&
      (user?.role === 'super_admin' ||
        (!isRecusedOriginalReviewer && !isAssignedToOtherReviewer))
  );

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Zero-Knowledge Blind Verification
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Case Adjudication Workbench
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Compare confidential clues against claimant answers to authorize physical custody release.
          </p>
        </div>

        {selectedCase && (
          <Badge variant="forest" className="text-xs py-1.5 px-3">
            Case #{selectedCase.id.slice(0, 8)} Active
          </Badge>
        )}
      </div>

      {loading ? (
        <div className="py-12 text-center text-[#DCC5A3]/70">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
          <p className="mt-3 text-sm">Loading cases queue...</p>
        </div>
      ) : decisionMade ? (
        <div className="rounded-3xl bg-[#29443B] border-2 border-[#E9C68A]/50 p-8 text-center space-y-4 shadow-2xl">
          <div className="w-14 h-14 rounded-2xl bg-[#E9C68A]/20 border border-[#E9C68A]/40 text-[#E9C68A] flex items-center justify-center mx-auto">
            <CheckCircle2 className="w-8 h-8" />
          </div>
          <h3 className="text-2xl font-serif font-bold text-[#F4EAD8]">
            {decisionMade === 'approved' ? 'Claim Verified & Handover Pass Issued' : `Case Decision Registered: ${decisionMade.toUpperCase()}`}
          </h3>
          <p className="text-xs text-[#DCC5A3]/80 max-w-md mx-auto">
            {decisionMade === 'approved'
              ? `Both parties have received SMS & push notifications with encrypted handover pass ${handoverCode}.`
              : 'The claimant and administrator have been updated regarding this adjudication.'}
          </p>
          <Button variant="outline" size="sm" onClick={() => setDecisionMade(null)}>
            Return to Case Queue
          </Button>
        </div>
      ) : !selectedCase ? (
        <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-3 shadow-2xl">
          <ShieldCheck className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
          <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">No Active Cases in Queue</h3>
          <p className="text-xs text-[#DCC5A3]/80">
            All submitted claims have been processed. New claims routed to your post will appear here automatically.
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          
          {/* Case Selector Strip */}
          {cases.length > 1 && (
            <div className="flex items-center gap-2 overflow-x-auto pb-2">
              {cases.map((c) => (
                <button
                  key={c.id}
                  onClick={() => {
                    setSelectedCase(c);
                    setShowHistory(false);
                    setHistoryEntries([]);
                  }}
                  className={`px-3 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-all ${
                    selectedCase?.id === c.id
                      ? 'bg-[#E9C68A] text-[#24151D] shadow-md'
                      : 'bg-[#351C2B] text-[#DCC5A3]/80 hover:text-[#F4EAD8]'
                  }`}
                >
                  {c.item_title || `Claim #${c.id.slice(0, 6)}`}
                </button>
              ))}
            </div>
          )}

          {/* Item Meta Summary */}
          <div className="rounded-3xl bg-[#512638] border-2 border-[#A77A67]/40 p-6 sm:p-7 shadow-2xl flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
            <div>
              <span className="text-xs font-mono text-[#E9C68A] block">Target Item Under Review</span>
              <h3 className="text-2xl font-serif font-bold text-[#F4EAD8]">
                {selectedCase.item_title || 'Unspecified Lost & Found Item'}
              </h3>
              <p className="text-xs text-[#DCC5A3]/80 mt-0.5">
                Claimant: <strong>{selectedCase.claimant_id ? `${selectedCase.claimant_id.slice(0, 8)}...` : 'User'}</strong> • Status: <strong>{selectedCase.status}</strong>
              </p>
            </div>
            <div className="text-right">
              <span className="text-xs text-[#DCC5A3]/60 block uppercase">Claim ID</span>
              <span className="text-lg font-mono font-bold text-[#E9C68A]">#{selectedCase.id.slice(0, 8)}</span>
            </div>
          </div>

          {/* Side-by-Side Comparison Columns (Reference 2 Coloured Cards) */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            
            {/* Left Card: Section A - Original Found Item Details (Plum Surface) */}
            <div className="rounded-3xl bg-[#302333] border-2 border-[#9C5263]/60 p-6 sm:p-8 shadow-2xl space-y-5">
              <div className="flex items-center justify-between border-b border-[#9C5263]/40 pb-4">
                <div className="flex items-center gap-2">
                  <Lock className="w-4 h-4 text-[#E9C68A]" />
                  <h4 className="font-serif font-bold text-[#F4EAD8] text-lg">Section A – Original Found Item Details</h4>
                </div>
                <Badge variant="rosewood" className="text-[10px]">Finder Private Record</Badge>
              </div>

              <div className="space-y-4 text-xs text-[#DCC5A3]/90 leading-relaxed">
                <div className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#E9C68A]/30 space-y-2">
                  <span className="text-[10px] uppercase font-bold text-[#E9C68A]">Found Item Owner&apos;s Hidden Details</span>
                  {selectedCase.found_report?.private_details &&
                  (selectedCase.found_report.private_details.unique_marks ||
                    selectedCase.found_report.private_details.hidden_characteristics ||
                    selectedCase.found_report.private_details.contents_description ||
                    selectedCase.found_report.private_details.confidential_clues) ? (
                    <div className="space-y-1.5 text-[11px]">
                      {selectedCase.found_report.private_details.unique_marks && (
                        <p><strong className="text-[#F4EAD8]">Unique Marks:</strong> {selectedCase.found_report.private_details.unique_marks}</p>
                      )}
                      {selectedCase.found_report.private_details.hidden_characteristics && (
                        <p><strong className="text-[#F4EAD8]">Hidden Characteristics:</strong> {selectedCase.found_report.private_details.hidden_characteristics}</p>
                      )}
                      {selectedCase.found_report.private_details.contents_description && (
                        <p><strong className="text-[#F4EAD8]">Contents Description:</strong> {selectedCase.found_report.private_details.contents_description}</p>
                      )}
                      {selectedCase.found_report.private_details.confidential_clues && (
                        <p><strong className="text-[#F4EAD8]">Confidential Clues:</strong> {selectedCase.found_report.private_details.confidential_clues}</p>
                      )}
                    </div>
                  ) : (
                    <p className="italic text-[#DCC5A3]/70">No hidden verification details recorded on this found report.</p>
                  )}
                </div>

                <div className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#9C5263]/30 space-y-2">
                  <span className="text-[10px] uppercase font-bold text-[#E9C68A]">Finder Report & Custody Details</span>
                  <p>
                    {selectedCase.found_report?.description ||
                      selectedCase.found_report?.landmark ||
                      selectedCase.found_report?.district ||
                      'Transit Station Safe Spot'}
                  </p>
                  <p className="text-[11px] text-[#DCC5A3]/75">
                    Location: {selectedCase.found_report?.landmark || selectedCase.found_report?.area || 'Verified Post'},{' '}
                    {selectedCase.found_report?.district || 'Hyderabad'}
                  </p>
                  {selectedCase.found_report?.reporter_phone && (
                    <p className="text-[11px] text-[#E9C68A] font-mono flex items-center gap-1.5">
                      <Phone className="w-3 h-3" />
                      <span>Finder Private Mobile: {selectedCase.found_report.reporter_phone}</span>
                    </p>
                  )}
                  {Array.isArray(selectedCase.found_report?.photographs) && selectedCase.found_report.photographs.length > 0 && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      {selectedCase.found_report.photographs.map((photo: any) => {
                        const src = resolveImageUrl(photo.thumbnail_url || photo.file_url);
                        if (!src) return null;
                        return (
                          <img
                            key={photo.id}
                            src={src}
                            alt="Found custody item"
                            className="w-12 h-12 rounded-lg object-cover border border-[#E9C68A]/30"
                          />
                        );
                      })}
                    </div>
                  )}
                </div>

                <div className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#9C5263]/30 space-y-1">
                  <span className="text-[10px] uppercase font-bold text-[#E9C68A]">Claimant&apos;s Lost Report Private Details</span>
                  <p>
                    {[
                      selectedCase.lost_report?.private_details?.unique_marks,
                      selectedCase.lost_report?.private_details?.hidden_characteristics,
                      selectedCase.lost_report?.private_details?.contents_description,
                      selectedCase.lost_report?.private_details?.confidential_clues,
                    ]
                      .filter(Boolean)
                      .join(' • ') ||
                      selectedCase.lost_report?.description ||
                      'Registered with verified confidential identification parameters.'}
                  </p>
                  {Array.isArray(selectedCase.lost_report?.photographs) && selectedCase.lost_report.photographs.length > 0 && (
                    <div className="flex flex-wrap gap-2 pt-2">
                      {selectedCase.lost_report.photographs.map((photo: any) => {
                        const src = resolveImageUrl(photo.thumbnail_url || photo.file_url);
                        if (!src) return null;
                        return (
                          <img
                            key={photo.id}
                            src={src}
                            alt="Lost reference"
                            className="w-12 h-12 rounded-lg object-cover border border-[#E9C68A]/30"
                          />
                        );
                      })}
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Right Card: Section B - Claimant's Ownership Answers (Deep Wine Surface) */}
            <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/50 p-6 sm:p-8 shadow-2xl space-y-5">
              <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-4">
                <div className="flex items-center gap-2">
                  <FileText className="w-4 h-4 text-[#E9C68A]" />
                  <h4 className="font-serif font-bold text-[#F4EAD8] text-lg">Section B – Claimant&apos;s Ownership Answers</h4>
                </div>
                <Badge variant="gold" className="text-[10px]">Proof Challenge</Badge>
              </div>

              <div className="space-y-3 text-xs text-[#DCC5A3]/90 leading-relaxed">
                {selectedCase.answers && selectedCase.answers.length > 0 ? (
                  selectedCase.answers.map((a: any, i: number) => (
                    <div key={a.id || i} className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 space-y-1">
                      <span className="text-[10px] uppercase font-bold text-[#E9C68A]">
                        {a.question_text || `Answer #${i + 1}`}
                      </span>
                      <p className="font-mono text-[#F4EAD8]">{a.answer_text}</p>
                    </div>
                  ))
                ) : (
                  <div className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30">
                    <p className="italic text-[#DCC5A3]/70">No direct question answers recorded.</p>
                  </div>
                )}

                {selectedCase.evidence && selectedCase.evidence.length > 0 && (
                  selectedCase.evidence.map((ev: any, i: number) => (
                    <div key={ev.id || i} className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 flex items-start justify-between gap-3">
                      <div className="space-y-1">
                        <span className="text-[10px] uppercase font-bold text-[#E9C68A]">
                          {ev.evidence_type} Proof
                          {ev.submitted_at ? ` • ${new Date(ev.submitted_at).toLocaleString()}` : ''}
                        </span>
                        <p>{ev.description || 'Document provided'}</p>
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
                  ))
                )}
              </div>
            </div>

          </div>

          {/* Appeal Context Banner (when under second-level review) */}
          {selectedCase.status === 'appealed' && Array.isArray(selectedCase.appeals) && selectedCase.appeals.length > 0 && (
            <div className="rounded-3xl bg-[#302333] border-2 border-[#E9C68A]/50 p-6 shadow-2xl space-y-2 text-xs">
              <p className="text-[10px] uppercase font-bold text-[#E9C68A] tracking-wider">
                Second-Level Appeal Under Review
              </p>
              <p className="text-[#DCC5A3]/90">
                <strong className="text-[#F4EAD8]">Original Rejection Reason:</strong>{' '}
                {selectedCase.appeals[0].original_rejection_reason || selectedCase.rejection_reason || 'Not recorded'}
              </p>
              <p className="text-[#DCC5A3]/90">
                <strong className="text-[#F4EAD8]">Claimant Appeal Explanation:</strong>{' '}
                {selectedCase.appeals[0].appeal_reason}
              </p>
            </div>
          )}

          {/* Adjudication Action Panel */}
          <div className="rounded-3xl bg-[#24151D] border-2 border-[#E9C68A]/40 p-6 sm:p-7 shadow-2xl space-y-4">
            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6">
              <div>
                <h4 className="font-serif font-bold text-[#F4EAD8] text-lg">
                  {selectedCase.status === 'appealed' ? 'Second-Level Appeal Decision' : 'Officer Adjudication Decision'}
                </h4>
                <p className="text-xs text-[#DCC5A3]/75">
                  {selectedCase.status === 'appealed'
                    ? 'Independently uphold the rejection or overturn it to unlock handover.'
                    : 'Authorize physical release at station desk or request secondary documentation.'}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3 w-full sm:w-auto">
                {selectedCase.status === 'appealed' ? (
                  isAuthorizedAppealReviewer ? (
                    <>
                      <Button
                        variant="primary"
                        size="md"
                        className="font-bold flex items-center gap-2 shadow-lg"
                        onClick={() => handleAppealDecision('overturned')}
                      >
                        <CheckCircle2 className="w-4 h-4" />
                        <span>Overturn &amp; Approve</span>
                      </Button>
                      <Button
                        variant="danger"
                        size="md"
                        className="font-bold text-xs"
                        onClick={() => handleAppealDecision('upheld')}
                      >
                        Uphold Rejection
                      </Button>
                    </>
                  ) : (
                    <span className="text-xs text-[#E9C68A] border border-[#E9C68A]/40 bg-[#302333] px-3 py-2 rounded-xl">
                      {isRecusedOriginalReviewer
                        ? 'Recused: you issued the original rejection and cannot adjudicate this appeal.'
                        : 'Assigned to another independent reviewer for second-level adjudication.'}
                    </span>
                  )
                ) : (
                  <>
                    <Button
                      variant="primary"
                      size="md"
                      className="font-bold flex items-center gap-2 shadow-lg"
                      onClick={() => handleDecision('approved')}
                    >
                      <CheckCircle2 className="w-4 h-4" />
                      <span>Approve Claim & Issue Handover Pass</span>
                    </Button>
                    <Button
                      variant="outline"
                      size="md"
                      className="border-white/30 text-[#F4EAD8] hover:bg-white/10 text-xs"
                      onClick={() => handleDecision('more_evidence_required')}
                    >
                      Request More Evidence
                    </Button>
                    <Button
                      variant="danger"
                      size="md"
                      className="font-bold text-xs"
                      onClick={() => handleDecision('rejected')}
                    >
                      Reject Claim
                    </Button>
                  </>
                )}
                <Button
                  variant="outline"
                  size="md"
                  onClick={handleToggleHistory}
                  className="border-[#E9C68A]/40 text-[#E9C68A] hover:bg-white/10 text-xs"
                >
                  <Clock className="w-3.5 h-3.5 mr-1" />
                  <span>{showHistory ? 'Hide History' : 'Verification History'}</span>
                </Button>
              </div>
            </div>

            {showHistory && (
              <div className="pt-4 border-t border-white/10 space-y-2 text-xs">
                {loadingHistory ? (
                  <p className="italic text-[#DCC5A3]/70">Loading verification history...</p>
                ) : historyEntries.length === 0 ? (
                  <p className="italic text-[#DCC5A3]/70">No verification events recorded.</p>
                ) : (
                  historyEntries.map((entry) => (
                    <div key={entry.id} className="p-2.5 rounded-xl bg-[#351C2B]/60 border border-white/10 flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                      <div>
                        <span className="font-semibold text-[#F4EAD8]">{entry.label}</span>
                        <span className="text-[#DCC5A3]/70"> • {entry.actor_label}</span>
                        {entry.new_status && (
                          <span className="text-[#E9C68A] font-mono text-[10px]">
                            {' '}({entry.old_status ? `${entry.old_status} → ` : ''}{entry.new_status})
                          </span>
                        )}
                        {entry.reason && <p className="text-[#DCC5A3]/80 text-[11px] mt-0.5">{entry.reason}</p>}
                      </div>
                      <span className="text-[10px] text-[#DCC5A3]/60 shrink-0">
                        {new Date(entry.created_at).toLocaleString()}
                      </span>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>

        </div>
      )}

    </div>
  );
};
