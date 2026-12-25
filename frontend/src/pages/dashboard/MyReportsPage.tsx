import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { FileQuestion, PackageCheck, MapPin, Calendar, ArrowRight, Edit3, Trash2, Phone, Lock, HelpCircle } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Input } from '@/components/ui/Input';
import { Textarea } from '@/components/ui/Textarea';
import { api } from '@/services/api';
import { reportService, VerificationQuestionItem } from '@/services/report.service';
import { validateReporterPhone } from '@/lib/phoneValidation';
import { resolveImageUrl } from '@/lib/constants';
import toast from 'react-hot-toast';

export const MyReportsPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'all' | 'lost' | 'found'>('all');
  const [reports, setReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [editingPhoneReportId, setEditingPhoneReportId] = useState<string | null>(null);
  const [phoneDraft, setPhoneDraft] = useState('');
  const [savingPhone, setSavingPhone] = useState(false);
  const [editingPrivateReportId, setEditingPrivateReportId] = useState<string | null>(null);
  const [privateDraft, setPrivateDraft] = useState({
    unique_marks: '',
    hidden_characteristics: '',
    contents_description: '',
    confidential_clues: '',
  });
  const [savingPrivate, setSavingPrivate] = useState(false);
  const [editingQuestionsReportId, setEditingQuestionsReportId] = useState<string | null>(null);
  const [reportQuestions, setReportQuestions] = useState<VerificationQuestionItem[]>([]);
  const [newQuestionText, setNewQuestionText] = useState('');
  const [savingQuestion, setSavingQuestion] = useState(false);

  const fetchUserReports = async () => {
    setLoading(true);
    try {
      const res = await api.get('/reports/my?page_size=50');
      const items = res.data.items || (Array.isArray(res.data) ? res.data : []);
      setReports(items);
    } catch (err: any) {
      toast.error('Failed to load your reports.');
      setReports([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUserReports();
  }, []);

  const handleCancelReport = async (reportId: string, itemName: string) => {
    if (!window.confirm(`Are you sure you want to cancel the listing for "${itemName}"?`)) return;

    try {
      await api.delete(`/reports/${reportId}`);
      toast.success('Report cancelled successfully.');
      await fetchUserReports();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to cancel report.');
    }
  };

  const handleDeletePhoto = async (reportId: string, photoId: string) => {
    try {
      const updated = await reportService.deleteReportPhoto(reportId, photoId);
      setReports((prev) =>
        prev.map((r) => (r.id === reportId ? { ...r, photographs: updated.photographs || [] } : r))
      );
      toast.success('Photograph removed.');
    } catch (err: any) {
      toast.error(err.response?.data?.message || err.response?.data?.detail || 'Failed to remove photograph.');
    }
  };

  const handleOpenPhoneEditor = async (reportId: string) => {
    if (editingPhoneReportId === reportId) {
      setEditingPhoneReportId(null);
      setPhoneDraft('');
      return;
    }
    setEditingPhoneReportId(reportId);
    setPhoneDraft('');
    try {
      const contact = await reportService.getReportContact(reportId);
      setPhoneDraft(contact.reporter_phone || '');
    } catch {
      setPhoneDraft('');
    }
  };

  const handleSavePhone = async (reportId: string) => {
    const check = validateReporterPhone(phoneDraft, { required: true });
    if (!check.valid || !check.normalized) {
      toast.error(check.error || 'Enter a valid mobile number.');
      return;
    }
    setSavingPhone(true);
    try {
      await reportService.updateReport(reportId, { reporter_phone: check.normalized });
      toast.success('Private contact mobile number updated.');
      setEditingPhoneReportId(null);
      setPhoneDraft('');
    } catch (err: any) {
      toast.error(err.response?.data?.message || err.response?.data?.detail || 'Failed to update mobile number.');
    } finally {
      setSavingPhone(false);
    }
  };

  const handleOpenPrivateEditor = async (reportId: string) => {
    if (editingPrivateReportId === reportId) {
      setEditingPrivateReportId(null);
      return;
    }
    setEditingPrivateReportId(reportId);
    setPrivateDraft({
      unique_marks: '',
      hidden_characteristics: '',
      contents_description: '',
      confidential_clues: '',
    });
    try {
      const detail: any = await reportService.getReportById(reportId);
      const pd = detail?.private_details || {};
      setPrivateDraft({
        unique_marks: pd.unique_marks || '',
        hidden_characteristics: pd.hidden_characteristics || '',
        contents_description: pd.contents_description || '',
        confidential_clues: pd.confidential_clues || '',
      });
    } catch {
      toast.error('Unable to load private verification details.');
    }
  };

  const handleSavePrivateDetails = async (reportId: string) => {
    setSavingPrivate(true);
    try {
      await reportService.updateReport(reportId, {
        private_details: {
          unique_marks: privateDraft.unique_marks.trim() || null,
          hidden_characteristics: privateDraft.hidden_characteristics.trim() || null,
          contents_description: privateDraft.contents_description.trim() || null,
          confidential_clues: privateDraft.confidential_clues.trim() || null,
        },
      });
      toast.success('Private verification details updated securely.');
      setEditingPrivateReportId(null);
    } catch (err: any) {
      toast.error(err.response?.data?.message || err.response?.data?.detail || 'Failed to update private details.');
    } finally {
      setSavingPrivate(false);
    }
  };

  const handleOpenQuestionsEditor = async (reportId: string) => {
    if (editingQuestionsReportId === reportId) {
      setEditingQuestionsReportId(null);
      return;
    }
    setEditingQuestionsReportId(reportId);
    setNewQuestionText('');
    try {
      const qs = await reportService.getReportQuestions(reportId, true);
      setReportQuestions(qs);
    } catch {
      toast.error('Unable to load verification questions.');
      setReportQuestions([]);
    }
  };

  const handleAddReportQuestion = async (reportId: string) => {
    const cleaned = newQuestionText.trim();
    if (cleaned.length < 5) {
      toast.error('Question must be at least 5 characters.');
      return;
    }
    setSavingQuestion(true);
    try {
      const created = await reportService.addReportQuestion(reportId, cleaned);
      setReportQuestions((prev) => [...prev, created]);
      setNewQuestionText('');
      toast.success('Custom verification question added.');
    } catch (err: any) {
      toast.error(err.response?.data?.message || err.response?.data?.detail || 'Failed to add question.');
    } finally {
      setSavingQuestion(false);
    }
  };

  const handleToggleQuestionActive = async (reportId: string, question: VerificationQuestionItem) => {
    try {
      const updated = await reportService.updateReportQuestion(reportId, question.id, {
        is_active: !question.is_active,
      });
      setReportQuestions((prev) => prev.map((q) => (q.id === updated.id ? updated : q)));
      toast.success(updated.is_active ? 'Question enabled.' : 'Question deactivated.');
    } catch (err: any) {
      toast.error(err.response?.data?.message || err.response?.data?.detail || 'Unable to update question.');
    }
  };

  const filteredReports = reports.filter((r) => {
    if (activeTab === 'all') return true;
    return r.type === activeTab;
  });

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Custody & Active Listings
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            My Incident Reports
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Manage your registered lost and found items, review AI match notifications, and monitor recovery progress.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Link to="/dashboard/report-lost">
            <Button variant="danger" size="sm" className="font-bold flex items-center gap-1.5 shadow-md text-xs">
              <FileQuestion className="w-4 h-4" />
              <span>Report Lost</span>
            </Button>
          </Link>
          <Link to="/dashboard/report-found">
            <Button variant="primary" size="sm" className="font-bold flex items-center gap-1.5 shadow-md text-xs">
              <PackageCheck className="w-4 h-4" />
              <span>Report Found</span>
            </Button>
          </Link>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-2 border-b border-[#A77A67]/30 pb-3">
        {(['all', 'lost', 'found'] as const).map((tab) => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`px-4 py-2 rounded-xl text-xs font-semibold uppercase tracking-wider transition-all ${
              activeTab === tab
                ? 'bg-[#E9C68A] text-[#24151D] shadow-md font-bold'
                : 'bg-[#351C2B] text-[#DCC5A3]/80 hover:text-[#F4EAD8]'
            }`}
          >
            {tab === 'all' ? 'All Active Reports' : `${tab.toUpperCase()} Reports`}
          </button>
        ))}
      </div>

      {/* Reports List */}
      <div className="space-y-4">
        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Retrieving your incident reports from registry...</p>
          </div>
        ) : filteredReports.length === 0 ? (
          <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-4 shadow-2xl">
            <FileQuestion className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
            <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">
              {activeTab === 'all' ? 'No Incident Reports Yet' : `No ${activeTab.toUpperCase()} Reports Found`}
            </h3>
            <p className="text-xs text-[#DCC5A3]/80 max-w-md mx-auto">
              You haven't submitted any {activeTab === 'all' ? 'lost or found' : activeTab} reports. Submit a report to initiate neural similarity scans across transit corridors.
            </p>
            <div className="flex items-center justify-center gap-3 pt-2">
              <Link to="/dashboard/report-lost">
                <Button variant="danger" size="sm" className="font-bold text-xs">
                  Report Lost Belonging
                </Button>
              </Link>
              <Link to="/dashboard/report-found">
                <Button variant="primary" size="sm" className="font-bold text-xs">
                  Report Found Belonging
                </Button>
              </Link>
            </div>
          </div>
        ) : (
          filteredReports.map((report, idx) => {
            const surfaceClass = idx % 3 === 0 
              ? 'bg-[#512638] border-[#A77A67]/50' 
              : idx % 3 === 1 
              ? 'bg-[#302333] border-[#9C5263]/60' 
              : 'bg-[#29443B] border-[#E9C68A]/40';

            return (
              <div
                key={report.id}
                className={`rounded-3xl border-2 p-6 shadow-2xl transition-all ${surfaceClass}`}
              >
                <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6">
                  <div className="space-y-2">
                    <div className="flex items-center gap-3">
                      <Badge variant={report.type === 'lost' ? 'danger' : 'forest'} className="text-[11px] font-semibold">
                        {report.type ? report.type.toUpperCase() : 'REPORT'}
                      </Badge>
                      <Badge variant="gold" className="text-[10px] uppercase font-mono">
                        {report.status ? report.status.replace('_', ' ').toUpperCase() : 'ACTIVE'}
                      </Badge>
                      <span className="text-xs text-[#DCC5A3]/60 font-mono">ID: {report.id.slice(0, 8)}...</span>
                    </div>

                    <h3 className="text-2xl font-serif font-bold text-[#F4EAD8]">
                      {report.item_name || report.title}
                    </h3>

                    <div className="flex flex-wrap items-center gap-4 text-xs text-[#DCC5A3]/80">
                      <span className="flex items-center gap-1.5">
                        <MapPin className="w-3.5 h-3.5 text-[#E9C68A]" />
                        <span>{report.landmark || report.area || 'Transit Post'}, {report.district || 'Hyderabad'}</span>
                      </span>
                      <span>•</span>
                      <span className="flex items-center gap-1.5">
                        <Calendar className="w-3.5 h-3.5 text-[#E9C68A]" />
                        <span>{report.event_date ? new Date(report.event_date).toLocaleDateString() : 'Recent'}</span>
                      </span>
                      {Number(report.reward_amount) > 0 && (
                        <>
                          <span>•</span>
                          <span className="font-mono text-[#E9C68A] font-bold">
                            ₹{report.reward_amount} Bounty
                          </span>
                        </>
                      )}
                    </div>

                    {Array.isArray(report.photographs) && report.photographs.length > 0 && (
                      <div className="flex flex-wrap gap-2 pt-2">
                        {report.photographs.map((photo: any) => {
                          const imgSrc = resolveImageUrl(photo.thumbnail_url || photo.file_url);
                          if (!imgSrc) return null;
                          return (
                            <div
                              key={photo.id}
                              className="relative group w-16 h-16 rounded-xl overflow-hidden bg-[#24151D] border border-[#E9C68A]/30 shrink-0"
                            >
                              <img
                                src={imgSrc}
                                alt={report.item_name || 'Report photo'}
                                className="w-full h-full object-cover"
                              />
                              {photo.is_primary && (
                                <span className="absolute bottom-0.5 left-0.5 bg-[#E9C68A] text-[#24151D] text-[8px] font-bold px-1 rounded">
                                  Primary
                                </span>
                              )}
                              {report.status === 'active' && (
                                <button
                                  type="button"
                                  onClick={() => handleDeletePhoto(report.id, photo.id)}
                                  className="absolute top-0.5 right-0.5 w-5 h-5 rounded-full bg-black/70 hover:bg-red-600 text-white opacity-0 group-hover:opacity-100 flex items-center justify-center transition-opacity"
                                  title="Delete photograph"
                                >
                                  <Trash2 className="w-3 h-3" />
                                </button>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-3">
                    {report.type === 'found' && report.status === 'active' && (
                      <>
                        <Button
                          variant="outline"
                          size="sm"
                          className="border-[#E9C68A]/40 text-[#E9C68A] hover:bg-white/10 text-xs"
                          onClick={() => handleOpenPhoneEditor(report.id)}
                        >
                          <Phone className="w-3.5 h-3.5 mr-1" />
                          <span>{editingPhoneReportId === report.id ? 'Close Contact' : 'Contact Number'}</span>
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          className="border-[#E9C68A]/40 text-[#E9C68A] hover:bg-white/10 text-xs"
                          onClick={() => handleOpenPrivateEditor(report.id)}
                        >
                          <Lock className="w-3.5 h-3.5 mr-1" />
                          <span>{editingPrivateReportId === report.id ? 'Close Details' : 'Hidden Details'}</span>
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          className="border-[#E9C68A]/40 text-[#E9C68A] hover:bg-white/10 text-xs"
                          onClick={() => handleOpenQuestionsEditor(report.id)}
                        >
                          <HelpCircle className="w-3.5 h-3.5 mr-1" />
                          <span>{editingQuestionsReportId === report.id ? 'Close Questions' : 'Questions'}</span>
                        </Button>
                      </>
                    )}
                    <Link to="/dashboard/matches">
                      <Button variant="primary" size="sm" className="font-bold flex items-center gap-1.5 text-xs">
                        <span>Check AI Matches</span>
                        <ArrowRight className="w-3.5 h-3.5" />
                      </Button>
                    </Link>

                    {report.status === 'active' && (
                      <Button 
                        variant="outline" 
                        size="sm" 
                        className="border-white/20 text-[#FF795E] hover:bg-white/10 text-xs"
                        onClick={() => handleCancelReport(report.id, report.item_name || report.title)}
                      >
                        <Trash2 className="w-3.5 h-3.5 mr-1" />
                        <span>Cancel</span>
                      </Button>
                    )}
                  </div>
                </div>

                {editingPhoneReportId === report.id && (
                  <div className="mt-4 pt-4 border-t border-white/10 flex flex-col sm:flex-row items-stretch sm:items-end gap-3">
                    <div className="flex-1">
                      <Input
                        label="Private Reporter Mobile Number (Shared only after Officer Approval)"
                        type="tel"
                        placeholder="+91 9876543210"
                        value={phoneDraft}
                        onChange={(e) => setPhoneDraft(e.target.value)}
                      />
                    </div>
                    <Button
                      variant="primary"
                      size="sm"
                      isLoading={savingPhone}
                      onClick={() => handleSavePhone(report.id)}
                      className="text-xs font-bold shrink-0"
                    >
                      <Edit3 className="w-3.5 h-3.5 mr-1" />
                      <span>Save Number</span>
                    </Button>
                  </div>
                )}

                {editingPrivateReportId === report.id && (
                  <div className="mt-4 pt-4 border-t border-white/10 space-y-3">
                    <p className="text-[11px] text-[#E9C68A] font-medium">
                      Private Found-Item Verification Details (Visible only to you and authorized reviewing officers)
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <Input
                        label="Unique Marks / Scratches"
                        value={privateDraft.unique_marks}
                        onChange={(e) => setPrivateDraft({ ...privateDraft, unique_marks: e.target.value })}
                      />
                      <Input
                        label="Hidden Characteristics"
                        value={privateDraft.hidden_characteristics}
                        onChange={(e) => setPrivateDraft({ ...privateDraft, hidden_characteristics: e.target.value })}
                      />
                      <Textarea
                        label="Internal Contents"
                        rows={2}
                        value={privateDraft.contents_description}
                        onChange={(e) => setPrivateDraft({ ...privateDraft, contents_description: e.target.value })}
                      />
                      <Textarea
                        label="Additional Confidential Clues"
                        rows={2}
                        value={privateDraft.confidential_clues}
                        onChange={(e) => setPrivateDraft({ ...privateDraft, confidential_clues: e.target.value })}
                      />
                    </div>
                    <div className="flex justify-end">
                      <Button
                        variant="primary"
                        size="sm"
                        isLoading={savingPrivate}
                        onClick={() => handleSavePrivateDetails(report.id)}
                        className="text-xs font-bold"
                      >
                        <Edit3 className="w-3.5 h-3.5 mr-1" />
                        <span>Save Hidden Details</span>
                      </Button>
                    </div>
                  </div>
                )}

                {editingQuestionsReportId === report.id && (
                  <div className="mt-4 pt-4 border-t border-white/10 space-y-3">
                    <p className="text-[11px] text-[#E9C68A] font-medium">
                      Verification Questions for Claimants (Never include expected answers)
                    </p>
                    <div className="space-y-2">
                      {reportQuestions.map((q) => (
                        <div
                          key={q.id}
                          className="p-2.5 rounded-xl bg-[#24151D]/60 border border-white/10 flex items-center justify-between gap-3 text-xs"
                        >
                          <span className={q.is_active ? 'text-[#F4EAD8]' : 'text-[#DCC5A3]/40 line-through'}>
                            {q.question_text}
                          </span>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => handleToggleQuestionActive(report.id, q)}
                            className="border-white/20 text-[10px] shrink-0"
                          >
                            {q.is_active ? 'Disable' : 'Enable'}
                          </Button>
                        </div>
                      ))}
                    </div>
                    <div className="flex flex-col sm:flex-row gap-2">
                      <div className="flex-1">
                        <Input
                          label="Add Custom Verification Question"
                          placeholder="Ask something only the true owner would know..."
                          value={newQuestionText}
                          onChange={(e) => setNewQuestionText(e.target.value)}
                        />
                      </div>
                      <Button
                        variant="primary"
                        size="sm"
                        isLoading={savingQuestion}
                        onClick={() => handleAddReportQuestion(report.id)}
                        className="text-xs font-bold sm:self-end shrink-0"
                      >
                        Add Question
                      </Button>
                    </div>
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
