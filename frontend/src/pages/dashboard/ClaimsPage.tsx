import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Eye,
  FileText,
  Phone,
  Plus,
  ShieldCheck,
  Upload,
  UserCheck,
  X,
} from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import toast from 'react-hot-toast';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { Textarea } from '@/components/ui/Textarea';
import { Input } from '@/components/ui/Input';
import {
  ClaimHistoryEntry,
  ClaimRecord,
  claimService,
  HandoverRecordItem,
  validateEvidenceFiles,
} from '@/services/claim.service';
import { reportService, VerificationQuestionItem } from '@/services/report.service';
import { canClaimReport, getIneligibleClaimReason } from '@/lib/claimEligibility';
import { useAuthStore } from '@/stores/authStore';

const EVIDENCE_TYPE_OPTIONS = [
  { value: 'ownership_proof', label: 'Ownership Proof & Serial Details' },
  { value: 'purchase_receipt', label: 'Purchase Invoice / Receipt' },
  { value: 'id_verification', label: 'Identity / Ownership Document' },
  { value: 'item_photo', label: 'Original Owner Photo' },
  { value: 'supporting_document', label: 'Additional Supporting Document' },
];

export const ClaimsPage: React.FC = () => {
  const { user } = useAuthStore();
  const [searchParams] = useSearchParams();
  const initialFoundId = searchParams.get('found_report_id') || '';
  const initialLostId = searchParams.get('lost_report_id') || '';
  const initialMatchId = searchParams.get('match_id') || '';

  const [activeFilter, setActiveFilter] = useState<'all' | 'pending' | 'approved'>('all');
  const [claims, setClaims] = useState<ClaimRecord[]>([]);
  const [handovers, setHandovers] = useState<HandoverRecordItem[]>([]);
  const [loading, setLoading] = useState(true);

  // New Claim submission form state (auto-opened when navigated from Discover/Matches)
  const [showClaimForm, setShowClaimForm] = useState(Boolean(initialFoundId || initialLostId));
  const [lostReports, setLostReports] = useState<any[]>([]);
  const [foundReports, setFoundReports] = useState<any[]>([]);
  const [selectedLostId, setSelectedLostId] = useState(initialLostId);
  const [selectedFoundId, setSelectedFoundId] = useState(initialFoundId);
  const [ineligibleWarning, setIneligibleWarning] = useState<string | null>(null);
  const [ownershipClues, setOwnershipClues] = useState('');
  const [evidenceType, setEvidenceType] = useState('ownership_proof');
  const [claimFiles, setClaimFiles] = useState<File[]>([]);
  const [submittingClaim, setSubmittingClaim] = useState(false);
  const [verificationQuestions, setVerificationQuestions] = useState<VerificationQuestionItem[]>([]);
  const [questionAnswers, setQuestionAnswers] = useState<Record<string, string>>({});

  // Additional evidence submission per claim
  const [activeEvidenceClaimId, setActiveEvidenceClaimId] = useState<string | null>(null);
  const [extraDescription, setExtraDescription] = useState('');
  const [extraType, setExtraType] = useState('supporting_document');
  const [extraFiles, setExtraFiles] = useState<File[]>([]);
  const [submittingExtra, setSubmittingExtra] = useState(false);

  // Appeal submission per rejected claim
  const [activeAppealClaimId, setActiveAppealClaimId] = useState<string | null>(null);
  const [appealReason, setAppealReason] = useState('');
  const [appealFiles, setAppealFiles] = useState<File[]>([]);
  const [submittingAppeal, setSubmittingAppeal] = useState(false);

  // Verification history timeline per claim
  const [openHistoryClaimId, setOpenHistoryClaimId] = useState<string | null>(null);
  const [historyEntries, setHistoryEntries] = useState<ClaimHistoryEntry[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  // Handover schedule draft per approved claim
  const [schedulingClaimId, setSchedulingClaimId] = useState<string | null>(null);
  const [handoverLocation, setHandoverLocation] = useState('Central Station Safe Handover Desk');
  const [busyHandoverId, setBusyHandoverId] = useState<string | null>(null);

  const objectUrlsRef = useRef<string[]>([]);

  useEffect(() => {
    return () => {
      objectUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
      objectUrlsRef.current = [];
    };
  }, []);

  const loadClaimsAndHandovers = async () => {
    setLoading(true);
    try {
      const [claimRows, handoverRows] = await Promise.all([
        claimService.getMyClaims({ page_size: 50 }),
        claimService.getHandovers().catch(() => []),
      ]);
      setClaims(claimRows);
      setHandovers(handoverRows);
    } catch {
      setClaims([]);
    } finally {
      setLoading(false);
    }
  };

  const loadReportOptions = async () => {
    try {
      const [myRes, foundRes] = await Promise.all([
        reportService.getMyReports({ page_size: 50 }),
        reportService.getReports({ type: 'found', status: 'active', page_size: 50 }),
      ]);
      const myLost = (myRes.items || []).filter(
        (r: any) => r.type === 'lost' && (r.status === 'active' || r.status === 'submitted')
      );
      const activeFound = (foundRes.items || []).filter((r: any) => canClaimReport(r, user?.id));
      let nextWarning: string | null = null;
      let validInitialFoundId = '';

      if (initialFoundId) {
        const existingEligible = activeFound.find((r: any) => r.id === initialFoundId);
        if (existingEligible) {
          validInitialFoundId = existingEligible.id;
        } else {
          try {
            const target = await reportService.getReportById(initialFoundId);
            const reason = getIneligibleClaimReason(target, user?.id);
            if (reason) {
              nextWarning = reason;
            } else if (target?.id) {
              activeFound.unshift(target);
              validInitialFoundId = target.id;
            }
          } catch {
            nextWarning = 'Selected report is unavailable or cannot be claimed.';
          }
        }
      }

      setIneligibleWarning(nextWarning);
      setLostReports(myLost);
      setFoundReports(activeFound);
      if (!selectedLostId && myLost.length > 0) {
        setSelectedLostId(myLost[0].id);
      }
      if (initialFoundId && !validInitialFoundId) {
        setSelectedFoundId(activeFound.length > 0 ? activeFound[0].id : '');
      } else if (!selectedFoundId && activeFound.length > 0) {
        setSelectedFoundId(activeFound[0].id);
      } else if (selectedFoundId && !activeFound.some((r: any) => r.id === selectedFoundId)) {
        setSelectedFoundId(activeFound.length > 0 ? activeFound[0].id : '');
      }
    } catch {
      // Leave options empty cleanly
    }
  };

  useEffect(() => {
    loadClaimsAndHandovers();
  }, []);

  useEffect(() => {
    if (showClaimForm) {
      loadReportOptions();
    }
  }, [showClaimForm]);

  useEffect(() => {
    if (!showClaimForm || !selectedFoundId) {
      setVerificationQuestions([]);
      setQuestionAnswers({});
      return;
    }
    reportService
      .getReportQuestions(selectedFoundId)
      .then((qs) => {
        setVerificationQuestions(qs);
        setQuestionAnswers({});
      })
      .catch(() => {
        setVerificationQuestions([]);
      });
  }, [showClaimForm, selectedFoundId]);

  const handleOpenPrivateFile = async (fileUrl: string) => {
    try {
      const { objectUrl } = await claimService.fetchPrivateEvidenceBlobUrl(fileUrl);
      objectUrlsRef.current.push(objectUrl);
      window.open(objectUrl, '_blank', 'noopener,noreferrer');
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || err?.message || 'Unable to load private proof file.');
    }
  };

  const handleClaimFileSelection = (files: FileList | null, target: 'initial' | 'extra' | 'appeal') => {
    if (!files) return;
    const selected = Array.from(files);
    const err = validateEvidenceFiles(selected);
    if (err) {
      toast.error(err);
      return;
    }
    if (target === 'initial') {
      setClaimFiles(selected);
    } else if (target === 'extra') {
      setExtraFiles(selected);
    } else {
      setAppealFiles(selected);
    }
  };

  const handleCreateClaim = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedLostId || !selectedFoundId) {
      toast.error('Please select both your Lost Report and the matching Found Report.');
      return;
    }
    const selectedFoundReport = foundReports.find((r) => r.id === selectedFoundId);
    const eligibilityError = getIneligibleClaimReason(selectedFoundReport, user?.id);
    if (eligibilityError) {
      toast.error(eligibilityError);
      return;
    }
    if (ownershipClues.trim().length < 5) {
      toast.error('Please provide meaningful confidential ownership clues or serial details.');
      return;
    }
    const preparedAnswers = verificationQuestions
      .map((q) => ({ question_id: q.id, answer_text: (questionAnswers[q.id] || '').trim() }))
      .filter((a) => a.answer_text.length > 0);
    setSubmittingClaim(true);
    try {
      await claimService.submitClaimWithEvidence({
        lost_report_id: selectedLostId,
        found_report_id: selectedFoundId,
        match_id: initialMatchId || undefined,
        ownership_clues: ownershipClues.trim(),
        evidence_type: evidenceType,
        answers: preparedAnswers,
        files: claimFiles,
      });
      toast.success('Ownership claim and private evidence submitted for Security Officer review.');
      setOwnershipClues('');
      setClaimFiles([]);
      setQuestionAnswers({});
      setShowClaimForm(false);
      await loadClaimsAndHandovers();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || err?.message || 'Failed to submit ownership claim.');
    } finally {
      setSubmittingClaim(false);
    }
  };

  const handleSubmitAppeal = async (claimId: string) => {
    if (appealReason.trim().length < 10) {
      toast.error('Please provide an appeal explanation of at least 10 characters.');
      return;
    }
    setSubmittingAppeal(true);
    try {
      await claimService.submitAppeal(claimId, {
        appeal_reason: appealReason.trim(),
        files: appealFiles,
      });
      toast.success('Appeal submitted for independent second-level review.');
      setActiveAppealClaimId(null);
      setAppealReason('');
      setAppealFiles([]);
      await loadClaimsAndHandovers();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || err?.message || 'Failed to submit appeal.');
    } finally {
      setSubmittingAppeal(false);
    }
  };

  const handleToggleHistory = async (claimId: string) => {
    if (openHistoryClaimId === claimId) {
      setOpenHistoryClaimId(null);
      setHistoryEntries([]);
      return;
    }
    setOpenHistoryClaimId(claimId);
    setLoadingHistory(true);
    try {
      const page = await claimService.getClaimHistory(claimId, { page: 1, page_size: 50 });
      setHistoryEntries(page.items || []);
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Unable to load verification history.');
      setHistoryEntries([]);
    } finally {
      setLoadingHistory(false);
    }
  };

  const handleSubmitExtraEvidence = async (claimId: string) => {
    if (extraDescription.trim().length < 3 && extraFiles.length === 0) {
      toast.error('Provide an updated explanation or attach supporting proof documents.');
      return;
    }
    setSubmittingExtra(true);
    try {
      await claimService.submitAdditionalEvidence(claimId, {
        evidence_type: extraType,
        description: extraDescription.trim(),
        files: extraFiles,
      });
      toast.success('Additional evidence submitted. Your claim is back under officer review.');
      setActiveEvidenceClaimId(null);
      setExtraDescription('');
      setExtraFiles([]);
      await loadClaimsAndHandovers();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || err?.message || 'Failed to submit additional evidence.');
    } finally {
      setSubmittingExtra(false);
    }
  };

  const handleScheduleHandover = async (claimId: string) => {
    setBusyHandoverId(claimId);
    try {
      await claimService.scheduleHandover({
        claim_id: claimId,
        location_description: handoverLocation.trim() || 'Station Safe Handover Desk',
      });
      toast.success('Safe handover scheduled. Both parties can now confirm physical recovery.');
      setSchedulingClaimId(null);
      await loadClaimsAndHandovers();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || err?.message || 'Failed to schedule handover.');
    } finally {
      setBusyHandoverId(null);
    }
  };

  const handleConfirmHandover = async (handoverId: string) => {
    setBusyHandoverId(handoverId);
    try {
      const res = await claimService.confirmHandover(handoverId);
      toast.success(res?.message || 'Handover confirmation recorded.');
      await loadClaimsAndHandovers();
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || err?.message || 'Failed to confirm handover.');
    } finally {
      setBusyHandoverId(null);
    }
  };

  const filteredClaims = claims.filter((c) => {
    if (activeFilter === 'pending') return c.status !== 'approved' && c.status !== 'resolved';
    if (activeFilter === 'approved') return c.status === 'approved' || c.status === 'resolved';
    return true;
  });

  const getStatusBadge = (status: ClaimRecord['status']) => {
    switch (status) {
      case 'approved':
        return { variant: 'forest' as const, label: 'OFFICER APPROVED' };
      case 'resolved':
        return { variant: 'forest' as const, label: 'HANDOVER COMPLETED' };
      case 'more_evidence_required':
        return { variant: 'warning' as const, label: 'MORE EVIDENCE REQUIRED' };
      case 'rejected':
        return { variant: 'danger' as const, label: 'REJECTED' };
      case 'appealed':
        return { variant: 'warning' as const, label: 'APPEALED — SECOND REVIEW' };
      case 'disputed':
        return { variant: 'danger' as const, label: 'DISPUTED' };
      default:
        return { variant: 'gold' as const, label: status.replace(/_/g, ' ').toUpperCase() };
    }
  };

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

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="primary"
            size="sm"
            className="text-xs font-bold flex items-center gap-1.5"
            onClick={() => setShowClaimForm((prev) => !prev)}
          >
            <Plus className="w-3.5 h-3.5" />
            <span>{showClaimForm ? 'Hide Claim Form' : 'Submit Ownership Claim'}</span>
          </Button>
          <Link to="/how-it-works">
            <Button variant="outline" size="sm" className="border-[#E9C68A]/50 text-[#F4EAD8] hover:bg-[#512638] text-xs">
              Review Safe Spot Protocol
            </Button>
          </Link>
        </div>
      </div>

      {/* Claim Submission Panel */}
      {showClaimForm && (
        <form
          onSubmit={handleCreateClaim}
          className="rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/40 p-6 sm:p-8 shadow-2xl space-y-5"
        >
          <div className="flex items-start justify-between gap-4 border-b border-[#A77A67]/30 pb-4">
            <div>
              <h2 className="text-xl font-serif font-bold text-[#F4EAD8]">Submit Private Ownership Claim</h2>
              <p className="text-xs text-[#DCC5A3]/75 mt-0.5">
                Your confidential clues and proof files are visible only to assigned Security Officers — never to the finder.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowClaimForm(false)}
              className="text-[#DCC5A3]/70 hover:text-[#F4EAD8]"
              aria-label="Close claim submission form"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {ineligibleWarning && (
            <div className="rounded-2xl border border-amber-400/50 bg-amber-950/40 px-4 py-3 text-xs text-amber-200 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-amber-300" />
              <span>{ineligibleWarning}</span>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Select
              label="Your Active Lost Report *"
              value={selectedLostId}
              onChange={(e) => setSelectedLostId(e.target.value)}
              options={
                lostReports.length > 0
                  ? lostReports.map((r) => ({
                      value: r.id,
                      label: `${r.item_name} (${r.district})`,
                    }))
                  : [{ value: '', label: 'No active lost reports — create a Lost report first' }]
              }
            />
            <Select
              label="Matching Found Report *"
              value={selectedFoundId}
              onChange={(e) => setSelectedFoundId(e.target.value)}
              options={
                foundReports.length > 0
                  ? foundReports.map((r) => ({
                      value: r.id,
                      label: `${r.item_name} (${r.district})`,
                    }))
                  : [{ value: '', label: 'No active found reports available' }]
              }
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="md:col-span-2">
              <Textarea
                label="Private Ownership Clues & Identifiers *"
                required
                rows={3}
                placeholder="Describe hidden marks, lockscreen photo, serial/IMEI, engravings, or exact internal bag contents..."
                value={ownershipClues}
                onChange={(e) => setOwnershipClues(e.target.value)}
              />
            </div>
            <div className="space-y-4">
              <Select
                label="Primary Proof Category"
                value={evidenceType}
                onChange={(e) => setEvidenceType(e.target.value)}
                options={EVIDENCE_TYPE_OPTIONS}
              />
              <div className="space-y-1.5">
                <label className="block text-xs font-medium tracking-wide text-[#DCC5A3]">
                  Supporting Proof Files (JPG, PNG, WEBP, PDF — max 5 MB)
                </label>
                <input
                  type="file"
                  multiple
                  accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf"
                  onChange={(e) => handleClaimFileSelection(e.target.files, 'initial')}
                  className="block w-full text-xs text-[#DCC5A3] file:mr-3 file:py-2 file:px-3 file:rounded-xl file:border file:border-[#E9C68A]/40 file:bg-[#24151D] file:text-[#E9C68A] file:font-semibold hover:file:bg-[#512638]"
                />
                {claimFiles.length > 0 && (
                  <p className="text-[11px] text-[#E9C68A]">
                    {claimFiles.length} private file(s) attached: {claimFiles.map((f) => f.name).join(', ')}
                  </p>
                )}
              </div>
            </div>
          </div>

          {verificationQuestions.length > 0 && (
            <div className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#E9C68A]/30 space-y-3">
              <div>
                <p className="text-xs font-bold text-[#E9C68A] uppercase tracking-wider">
                  Category Verification Questions
                </p>
                <p className="text-[11px] text-[#DCC5A3]/75">
                  Answer these questions independently based on your knowledge of the item.
                </p>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {verificationQuestions.map((q) => (
                  <Input
                    key={q.id}
                    label={q.question_text}
                    placeholder="Enter your answer..."
                    value={questionAnswers[q.id] || ''}
                    onChange={(e) =>
                      setQuestionAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                    }
                  />
                ))}
              </div>
            </div>
          )}

          <div className="flex items-center justify-end gap-3 pt-2">
            <Button
              type="submit"
              variant="primary"
              size="md"
              isLoading={submittingClaim}
              disabled={!selectedLostId || !selectedFoundId}
              className="font-bold text-xs px-6"
            >
              Submit Private Claim
            </Button>
          </div>
        </form>
      )}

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
            const isApproved = claim.status === 'approved' || claim.status === 'resolved';
            const surfaceClass = isApproved
              ? 'bg-[#29443B] border-[#E9C68A]/40'
              : idx % 2 === 0
              ? 'bg-[#512638] border-[#A77A67]/50'
              : 'bg-[#302333] border-[#9C5263]/60';

            const badgeMeta = getStatusBadge(claim.status);
            const code = claim.handover_code || `FN-${claim.id.slice(0, 4).toUpperCase()}`;
            const linkedHandover = handovers.find((h) => h.claim_id === claim.id);

            return (
              <div
                key={claim.id}
                className={`rounded-3xl border-2 p-6 sm:p-8 shadow-2xl transition-all space-y-5 ${surfaceClass}`}
              >
                <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6 pb-5 border-b border-white/10">
                  <div className="space-y-2">
                    <div className="flex items-center gap-3">
                      <Badge variant={badgeMeta.variant} className="text-xs font-mono font-bold">
                        {badgeMeta.label}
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
                      {claim.status === 'more_evidence_required'
                        ? 'Action Required'
                        : claim.status === 'rejected'
                        ? 'Adjudication Closed'
                        : 'Evaluation In Progress'}
                    </Badge>
                  )}
                </div>

                {/* Officer Decision Notes / Rejection Notice */}
                {(claim.officer_notes || claim.rejection_reason) && (
                  <div className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#E9C68A]/30 text-xs text-[#DCC5A3]/90 space-y-1">
                    <span className="text-[10px] uppercase font-bold text-[#E9C68A] flex items-center gap-1.5">
                      <AlertCircle className="w-3.5 h-3.5" />
                      <span>Security Officer Remarks</span>
                    </span>
                    {claim.officer_notes && <p>{claim.officer_notes}</p>}
                    {claim.rejection_reason && (
                      <p className="text-[#FFA095]">Rejection Reason: {claim.rejection_reason}</p>
                    )}
                  </div>
                )}

                {/* Approved-Only Found Reporter Contact */}
                {isApproved && claim.reporter_contact && (
                  <div className="p-4 rounded-2xl bg-[#24151D]/80 border border-[#E9C68A]/40 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div className="space-y-1">
                      <span className="text-[10px] uppercase font-bold text-[#E9C68A] tracking-wider flex items-center gap-1.5">
                        <Phone className="w-3.5 h-3.5" />
                        <span>Verified Finder Contact (Unlocked After Officer Approval)</span>
                      </span>
                      <p className="text-sm font-semibold text-[#F4EAD8]">
                        {claim.reporter_contact.reporter_name}
                        {' — '}
                        <span className="font-mono text-[#E9C68A]">
                          {claim.reporter_contact.reporter_phone || 'Not provided by finder'}
                        </span>
                      </p>
                    </div>
                    {claim.reporter_contact.reporter_phone && (
                      <a href={`tel:${claim.reporter_contact.reporter_phone}`}>
                        <Button variant="primary" size="sm" className="text-xs font-bold flex items-center gap-1.5">
                          <Phone className="w-3.5 h-3.5" />
                          <span>Call Finder</span>
                        </Button>
                      </a>
                    )}
                  </div>
                )}

                {/* Additional Evidence Upload Panel when requested by Officer */}
                {claim.status === 'more_evidence_required' && (
                  <div className="p-5 rounded-2xl bg-[#24151D]/75 border border-[#E9C68A]/40 space-y-4">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div>
                        <p className="text-xs font-bold text-[#E9C68A] uppercase tracking-wider">
                          Officer Requested Secondary Proof
                        </p>
                        <p className="text-xs text-[#DCC5A3]/80 mt-0.5">
                          Submit clarifying details or supporting documents below to resume verification.
                        </p>
                      </div>
                      <Button
                        variant="primary"
                        size="sm"
                        className="text-xs font-bold shrink-0"
                        onClick={() =>
                          setActiveEvidenceClaimId((prev) => (prev === claim.id ? null : claim.id))
                        }
                      >
                        <Upload className="w-3.5 h-3.5 mr-1.5" />
                        <span>
                          {activeEvidenceClaimId === claim.id ? 'Close Upload' : 'Submit Additional Evidence'}
                        </span>
                      </Button>
                    </div>

                    {activeEvidenceClaimId === claim.id && (
                      <div className="space-y-3 pt-2 border-t border-white/10">
                        <Select
                          label="Evidence Type"
                          value={extraType}
                          onChange={(e) => setExtraType(e.target.value)}
                          options={EVIDENCE_TYPE_OPTIONS}
                        />
                        <Textarea
                          label="Additional Proof Explanation *"
                          rows={2}
                          placeholder="Provide invoice reference, serial number, or context requested by the officer..."
                          value={extraDescription}
                          onChange={(e) => setExtraDescription(e.target.value)}
                        />
                        <div className="space-y-1">
                          <input
                            type="file"
                            multiple
                            accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf"
                            onChange={(e) => handleClaimFileSelection(e.target.files, 'extra')}
                            className="block w-full text-xs text-[#DCC5A3] file:mr-3 file:py-1.5 file:px-3 file:rounded-xl file:border file:border-[#E9C68A]/40 file:bg-[#351C2B] file:text-[#E9C68A] file:font-semibold"
                          />
                          {extraFiles.length > 0 && (
                            <p className="text-[11px] text-[#E9C68A]">
                              Selected: {extraFiles.map((f) => f.name).join(', ')}
                            </p>
                          )}
                        </div>
                        <div className="flex justify-end">
                          <Button
                            variant="primary"
                            size="sm"
                            isLoading={submittingExtra}
                            onClick={() => handleSubmitExtraEvidence(claim.id)}
                            className="text-xs font-bold"
                          >
                            Send Additional Proof
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* Appeal Controls for Rejected Claims */}
                {claim.can_appeal && (
                  <div className="p-5 rounded-2xl bg-[#24151D]/75 border border-[#E9C68A]/40 space-y-4">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div>
                        <p className="text-xs font-bold text-[#E9C68A] uppercase tracking-wider">
                          Disagree With This Rejection?
                        </p>
                        <p className="text-xs text-[#DCC5A3]/80 mt-0.5">
                          Submit an appeal with your explanation and any extra proof for independent second-level review.
                        </p>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        className="border-[#E9C68A]/40 text-[#E9C68A] text-xs font-bold shrink-0"
                        onClick={() => {
                          setAppealReason('');
                          setAppealFiles([]);
                          setActiveAppealClaimId((prev) => (prev === claim.id ? null : claim.id));
                        }}
                      >
                        {activeAppealClaimId === claim.id ? 'Close Appeal Form' : 'Appeal Decision'}
                      </Button>
                    </div>

                    {activeAppealClaimId === claim.id && (
                      <div className="space-y-3 pt-2 border-t border-white/10">
                        <Textarea
                          label="Appeal Explanation *"
                          rows={3}
                          placeholder="Explain why the original rejection should be reconsidered by a second-level reviewer..."
                          value={appealReason}
                          onChange={(e) => setAppealReason(e.target.value)}
                        />
                        <input
                          type="file"
                          multiple
                          accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf"
                          onChange={(e) => handleClaimFileSelection(e.target.files, 'appeal')}
                          className="block w-full text-xs text-[#DCC5A3] file:mr-3 file:py-1.5 file:px-3 file:rounded-xl file:border file:border-[#E9C68A]/40 file:bg-[#351C2B] file:text-[#E9C68A] file:font-semibold"
                        />
                        {appealFiles.length > 0 && (
                          <p className="text-[11px] text-[#E9C68A]">
                            Selected: {appealFiles.map((f) => f.name).join(', ')}
                          </p>
                        )}
                        <div className="flex justify-end">
                          <Button
                            variant="primary"
                            size="sm"
                            isLoading={submittingAppeal}
                            onClick={() => handleSubmitAppeal(claim.id)}
                            className="text-xs font-bold"
                          >
                            Submit Appeal
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {/* Appeal Status Summary */}
                {claim.appeals && claim.appeals.length > 0 && (
                  <div className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#E9C68A]/30 text-xs space-y-1.5">
                    <span className="text-[10px] uppercase font-bold text-[#E9C68A] block">
                      Appeal Status: {claim.appeals[0].status.replace(/_/g, ' ').toUpperCase()}
                    </span>
                    {claim.appeals[0].original_rejection_reason && (
                      <p className="text-[#DCC5A3]/80">
                        Original Rejection: {claim.appeals[0].original_rejection_reason}
                      </p>
                    )}
                    {claim.appeals[0].appeal_reason && (
                      <p className="text-[#F4EAD8]">Your Appeal: {claim.appeals[0].appeal_reason}</p>
                    )}
                    {claim.appeals[0].decision_reason && (
                      <p className="text-[#E9C68A]">
                        Second-Level Decision: {claim.appeals[0].decision_reason}
                      </p>
                    )}
                  </div>
                )}

                {/* Submitted Evidence History */}
                {(claim.evidence.length > 0 || claim.answers.length > 0) && (
                  <div className="space-y-2 text-xs">
                    <p className="text-[10px] uppercase font-bold text-[#E9C68A] tracking-wider">
                      Submitted Verification Record ({claim.evidence.length} proof item(s))
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      {claim.answers.map((ans) => (
                        <div key={ans.id} className="p-3 rounded-xl bg-[#24151D]/50 border border-white/10">
                          <span className="text-[10px] uppercase text-[#E9C68A] font-semibold block">
                            {ans.question_text || 'Owner Clue'}
                          </span>
                          <p className="text-[#F4EAD8] mt-0.5">{ans.answer_text}</p>
                        </div>
                      ))}
                      {claim.evidence.map((ev) => (
                        <div
                          key={ev.id}
                          className="p-3 rounded-xl bg-[#24151D]/50 border border-white/10 flex items-start justify-between gap-2"
                        >
                          <div>
                            <span className="text-[10px] uppercase text-[#E9C68A] font-semibold flex items-center gap-1">
                              <FileText className="w-3 h-3" />
                              <span>{ev.evidence_type.replace(/_/g, ' ')}</span>
                            </span>
                            <p className="text-[#DCC5A3]/90 mt-0.5">{ev.description || 'Supporting document'}</p>
                          </div>
                          {ev.file_url && (
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => handleOpenPrivateFile(ev.file_url!)}
                              className="border-[#E9C68A]/40 text-[#E9C68A] text-[11px] shrink-0"
                            >
                              <Eye className="w-3 h-3 mr-1" />
                              <span>View</span>
                            </Button>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Approved Handover Workflow Controls */}
                {claim.status === 'approved' && (
                  <div className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#E9C68A]/30 space-y-3 text-xs">
                    {!linkedHandover ? (
                      schedulingClaimId === claim.id ? (
                        <div className="flex flex-col sm:flex-row sm:items-end gap-3">
                          <div className="flex-1">
                            <Input
                              label="Safe Handover Station / Location"
                              value={handoverLocation}
                              onChange={(e) => setHandoverLocation(e.target.value)}
                            />
                          </div>
                          <Button
                            variant="primary"
                            size="sm"
                            isLoading={busyHandoverId === claim.id}
                            onClick={() => handleScheduleHandover(claim.id)}
                            className="text-xs font-bold shrink-0"
                          >
                            Confirm Schedule
                          </Button>
                        </div>
                      ) : (
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                          <span className="text-[#DCC5A3]/85">
                            Verification approved! Coordinate via verified finder contact and schedule safe handover.
                          </span>
                          <Button
                            variant="primary"
                            size="sm"
                            className="text-xs font-bold shrink-0"
                            onClick={() => setSchedulingClaimId(claim.id)}
                          >
                            Schedule Safe Handover
                          </Button>
                        </div>
                      )
                    ) : (
                      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                        <div className="space-y-0.5">
                          <p className="font-semibold text-[#F4EAD8]">
                            Handover Status: <span className="text-[#E9C68A] uppercase">{linkedHandover.status}</span>
                          </p>
                          <p className="text-[#DCC5A3]/75">
                            Location: {linkedHandover.location_description || 'Station Desk'} • Owner Confirmed:{' '}
                            {linkedHandover.owner_confirmed ? 'Yes' : 'Pending'} • Finder Confirmed:{' '}
                            {linkedHandover.finder_confirmed ? 'Yes' : 'Pending'}
                          </p>
                        </div>
                        {linkedHandover.status !== 'completed' && !linkedHandover.owner_confirmed && (
                          <Button
                            variant="primary"
                            size="sm"
                            isLoading={busyHandoverId === linkedHandover.id}
                            onClick={() => handleConfirmHandover(linkedHandover.id)}
                            className="text-xs font-bold shrink-0"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                            <span>Confirm Item Received</span>
                          </Button>
                        )}
                      </div>
                    )}
                  </div>
                )}

                <div className="pt-2 flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-xs">
                  <div className="text-[#DCC5A3]/80 space-y-1">
                    <p>
                      Submitted: <strong>{claim.submitted_at ? new Date(claim.submitted_at).toLocaleDateString() : 'Recent'}</strong>
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleToggleHistory(claim.id)}
                      className="border-[#E9C68A]/40 text-[#E9C68A] hover:bg-white/10 text-xs"
                    >
                      <Clock className="w-3.5 h-3.5 mr-1" />
                      <span>{openHistoryClaimId === claim.id ? 'Hide History' : 'Verification History'}</span>
                    </Button>
                    <Link to="/dashboard/messages">
                      <Button variant="outline" size="sm" className="border-white/30 text-[#F4EAD8] hover:bg-white/10 text-xs">
                        Supervised Handover Chat
                      </Button>
                    </Link>
                  </div>
                </div>

                {openHistoryClaimId === claim.id && (
                  <div className="pt-3 border-t border-white/10 space-y-2 text-xs">
                    <p className="text-[10px] uppercase font-bold text-[#E9C68A] tracking-wider">
                      Chronological Verification Timeline
                    </p>
                    {loadingHistory ? (
                      <p className="text-[#DCC5A3]/70 italic">Loading history...</p>
                    ) : historyEntries.length === 0 ? (
                      <p className="text-[#DCC5A3]/70 italic">No verification events recorded yet.</p>
                    ) : (
                      <div className="space-y-1.5">
                        {historyEntries.map((entry) => (
                          <div key={entry.id} className="p-2.5 rounded-xl bg-[#24151D]/50 border border-white/10 flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                            <div>
                              <span className="font-semibold text-[#F4EAD8]">{entry.label}</span>
                              <span className="text-[#DCC5A3]/70"> • {entry.actor_label}</span>
                              {entry.new_status && (
                                <span className="text-[#E9C68A] font-mono text-[10px]">
                                  {' '}
                                  ({entry.old_status ? `${entry.old_status} → ` : ''}{entry.new_status})
                                </span>
                              )}
                              {entry.reason && (
                                <p className="text-[#DCC5A3]/80 text-[11px] mt-0.5">{entry.reason}</p>
                              )}
                            </div>
                            <span className="text-[10px] text-[#DCC5A3]/60 shrink-0">
                              {new Date(entry.created_at).toLocaleString()}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
