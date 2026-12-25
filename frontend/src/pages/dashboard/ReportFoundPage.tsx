import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { PackageCheck, MapPin, Calendar, Clock, ShieldCheck, ArrowRight, Sparkles, Camera, AlertCircle, Trash2, Lock, EyeOff } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Textarea } from '@/components/ui/Textarea';
import { Select } from '@/components/ui/Select';
import { Badge } from '@/components/ui/Badge';
import { ImageUpload } from '@/components/ui/ImageUpload';
import { CATEGORIES, INDIAN_STATES, TELANGANA_DISTRICTS, AP_DISTRICTS, MAX_IMAGES_PER_REPORT, resolveImageUrl } from '@/lib/constants';
import { validateReporterPhone } from '@/lib/phoneValidation';
import { CategoryOption, PhotoUploadPartialError, reportService, VerificationQuestionTemplate } from '@/services/report.service';
import { ReportPhotograph } from '@/types/report.types';
import toast from 'react-hot-toast';

export const ReportFoundPage: React.FC = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [categories, setCategories] = useState<CategoryOption[]>([]);
  const [photos, setPhotos] = useState<File[]>([]);
  const [createdReportId, setCreatedReportId] = useState<string | null>(null);
  const [uploadedPhotographs, setUploadedPhotographs] = useState<ReportPhotograph[]>([]);
  const [photoUploadError, setPhotoUploadError] = useState<string | null>(null);
  const [questionSaveError, setQuestionSaveError] = useState<string | null>(null);
  const [pendingQuestions, setPendingQuestions] = useState<string[]>([]);
  const [phoneError, setPhoneError] = useState<string | null>(null);
  const [privateDetailsError, setPrivateDetailsError] = useState<string | null>(null);
  const [state, setState] = useState('Telangana');
  const [district, setDistrict] = useState('Hyderabad');
  const [questionTemplates, setQuestionTemplates] = useState<VerificationQuestionTemplate[]>([]);
  const [customQuestions, setCustomQuestions] = useState<string[]>([]);
  const [newQuestionDraft, setNewQuestionDraft] = useState('');

  useEffect(() => {
    reportService.getCategories().then(setCategories).catch(() => {});
  }, []);

  const districts = state === 'Telangana' ? TELANGANA_DISTRICTS : AP_DISTRICTS;

  const [formData, setFormData] = useState({
    item_name: '',
    category_id: 'electronics',
    brand: '',
    color: '',
    description: '',
    city: '',
    area: '',
    landmark: '',
    reporter_phone: '',
    event_date: new Date().toISOString().split('T')[0],
    unique_marks: '',
    hidden_characteristics: '',
    contents_description: '',
    confidential_clues: '',
  });

  useEffect(() => {
    reportService
      .getQuestionTemplates({ category_slug: formData.category_id })
      .then(setQuestionTemplates)
      .catch(() => setQuestionTemplates([]));
  }, [formData.category_id]);

  const handleAddCustomQuestion = () => {
    const cleaned = newQuestionDraft.trim();
    if (cleaned.length < 5) {
      toast.error('Custom question must be at least 5 characters.');
      return;
    }
    if (customQuestions.length >= 5) {
      toast.error('You can add up to 5 custom verification questions.');
      return;
    }
    setCustomQuestions((prev) => [...prev, cleaned]);
    setNewQuestionDraft('');
  };

  const handleDeleteUploadedPhoto = async (photoId: string) => {
    if (!createdReportId) return;
    try {
      const updated = await reportService.deleteReportPhoto(createdReportId, photoId);
      setUploadedPhotographs(updated.photographs || []);
      toast.success('Uploaded photograph removed.');
    } catch (err: any) {
      toast.error(err.response?.data?.message || err.response?.data?.detail || err.message || 'Failed to delete photograph');
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setPhotoUploadError(null);
    setQuestionSaveError(null);
    try {
      if (createdReportId) {
        let remainingFailedPhotos = false;
        if (photos.length > 0 && photoUploadError) {
          try {
            const updated = await reportService.uploadReportPhotos(createdReportId, photos);
            setUploadedPhotographs(updated.photographs || []);
            setPhotos([]);
          } catch (uploadErr: any) {
            remainingFailedPhotos = true;
            setPhotoUploadError(uploadErr.message || 'Photograph upload failed. Retry or remove failing files.');
          }
        }

        const questionsToSave = pendingQuestions.length > 0 ? pendingQuestions : [];
        if (questionsToSave.length > 0) {
          const results = await Promise.allSettled(
            questionsToSave.map((qText, idx) =>
              reportService.addReportQuestion(createdReportId, qText, 100 + idx)
            )
          );
          const failed = questionsToSave.filter((_, idx) => results[idx].status === 'rejected');
          setPendingQuestions(failed);
          if (failed.length > 0) {
            const msg = `${failed.length} custom verification question(s) could not be saved. Retry or continue to your reports.`;
            setQuestionSaveError(msg);
            toast.error(msg);
            return;
          }
        }

        if (remainingFailedPhotos) {
          toast.error('Some photographs could not be uploaded. Please retry.');
          return;
        }

        toast.success('Saved report verified! Redirecting to your reports.');
        navigate('/dashboard/my-reports');
        return;
      }

      const phoneValidation = validateReporterPhone(formData.reporter_phone, { required: true });
      if (!phoneValidation.valid || !phoneValidation.normalized) {
        setPhoneError(phoneValidation.error);
        toast.error(phoneValidation.error || 'Please enter a valid contact mobile number.');
        setLoading(false);
        return;
      }
      setPhoneError(null);

      const hasPrivateDetail = [
        formData.unique_marks,
        formData.hidden_characteristics,
        formData.contents_description,
        formData.confidential_clues,
      ].some((val) => val.trim().length > 0);
      if (!hasPrivateDetail) {
        const msg = 'Please provide at least one hidden verification detail that only the true owner would know.';
        setPrivateDetailsError(msg);
        toast.error(msg);
        setLoading(false);
        return;
      }
      setPrivateDetailsError(null);

      const catUuid = reportService.resolveCategoryUuid(formData.category_id, categories);
      const created = await reportService.createReport(
        {
          type: 'found',
          category_id: catUuid,
          item_name: formData.item_name,
          brand: formData.brand || undefined,
          color: formData.color || undefined,
          description: formData.description,
          state,
          district,
          city: formData.city || undefined,
          area: formData.area || undefined,
          landmark: formData.landmark || undefined,
          reporter_phone: phoneValidation.normalized,
          event_date: formData.event_date,
          private_details: {
            unique_marks: formData.unique_marks.trim() || undefined,
            hidden_characteristics: formData.hidden_characteristics.trim() || undefined,
            contents_description: formData.contents_description.trim() || undefined,
            confidential_clues: formData.confidential_clues.trim() || undefined,
          },
        },
        photos
      );
      setUploadedPhotographs(created.photographs || []);
      if (customQuestions.length > 0) {
        const results = await Promise.allSettled(
          customQuestions.map((qText, idx) =>
            reportService.addReportQuestion(created.id, qText, 100 + idx)
          )
        );
        const failed = customQuestions.filter((_, idx) => results[idx].status === 'rejected');
        if (failed.length > 0) {
          setCreatedReportId(created.id);
          setPendingQuestions(failed);
          const msg = `Found report saved, but ${failed.length} of ${customQuestions.length} custom verification question(s) failed to save. Click retry below or skip to your reports.`;
          setQuestionSaveError(msg);
          toast.error(msg);
          return;
        }
      }
      toast.success(
        photos.length > 0
          ? `Found item reported with ${photos.length} photograph(s)! AI matching scan is running.`
          : 'Found item reported successfully! AI matching scan is running.'
      );
      navigate('/dashboard/my-reports');
    } catch (err: any) {
      if (err instanceof PhotoUploadPartialError) {
        setCreatedReportId(err.report.id);
        setUploadedPhotographs(err.report.photographs || []);
        setPhotoUploadError(err.message);
        if (customQuestions.length > 0) {
          setPendingQuestions(customQuestions);
        }
        toast.error(err.message);
      } else if (createdReportId) {
        const msg = err.message || 'Photograph upload failed. Retry or remove failing files.';
        setPhotoUploadError(msg);
        toast.error(msg);
      } else {
        toast.error(err.response?.data?.message || err.response?.data?.detail || err.message || 'Failed to submit report');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8 text-left">
      
      {/* Header Banner */}
      <div className="space-y-2">
        <Badge variant="forest" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40">
          Good Samaritan Registry
        </Badge>
        <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Report a Found Belonging
        </h1>
        <p className="text-xs sm:text-sm text-[#DCC5A3]/80">
          Assist an anxious owner in recovering what they misplaced. Your honest submission earns trust credits and potential owner bounties.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-8">
        
        {/* Section 1: Found Item Details (Deep Forest & Gold Card) */}
        <div className="rounded-3xl bg-[#29443B] border-2 border-[#E9C68A]/40 p-6 sm:p-8 shadow-2xl space-y-6">
          <div className="border-b border-[#E9C68A]/20 pb-4">
            <h2 className="text-xl font-serif font-bold text-[#F4EAD8]">1. Found Item Characteristics</h2>
            <p className="text-xs text-[#DCC5A3]/70">General observable features. Do not reveal private serial numbers or internal bag contents.</p>
          </div>

          <div className="space-y-4">
            <Input
              label="Item Name *"
              required
              placeholder="e.g. Black Leather Bi-Fold Wallet with Red Stitching"
              value={formData.item_name}
              onChange={(e) => setFormData({ ...formData, item_name: e.target.value })}
            />

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <Select
                label="Item Category *"
                value={formData.category_id}
                onChange={(e) => setFormData({ ...formData, category_id: e.target.value })}
                options={CATEGORIES.map((c) => ({ value: c.id, label: c.name }))}
              />
              <Input
                label="Brand (if visible)"
                placeholder="Wildhorn, Fossil, Titan"
                value={formData.brand}
                onChange={(e) => setFormData({ ...formData, brand: e.target.value })}
              />
              <Input
                label="Primary Color"
                placeholder="Dark Brown / Black"
                value={formData.color}
                onChange={(e) => setFormData({ ...formData, color: e.target.value })}
              />
            </div>

            <Textarea
              label="General Description *"
              required
              rows={3}
              placeholder="Describe where it was lying, general exterior condition, or generic accessories without disclosing secret contents..."
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
            />

            <Input
              label="Reporter Contact Mobile Number *"
              type="tel"
              required
              placeholder="e.g. +91 9876543210"
              value={formData.reporter_phone}
              error={phoneError || undefined}
              helperText="Kept strictly private — revealed only to Security Officers and the verified rightful owner after claim approval."
              onChange={(e) => {
                setFormData({ ...formData, reporter_phone: e.target.value });
                if (phoneError) setPhoneError(null);
              }}
            />
          </div>
        </div>

        {/* Section 2: Discovery Location & Time (Deep Wine Card) */}
        <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-6">
          <div className="border-b border-[#A77A67]/30 pb-4">
            <h2 className="text-xl font-serif font-bold text-[#F4EAD8]">2. Discovery Location & Coordinates</h2>
            <p className="text-xs text-[#DCC5A3]/70">Where and when did you discover or secure custody of the item?</p>
          </div>

          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Select
                label="State *"
                value={state}
                onChange={(e) => {
                  setState(e.target.value);
                  setDistrict(e.target.value === 'Telangana' ? TELANGANA_DISTRICTS[0] : AP_DISTRICTS[0]);
                }}
                options={INDIAN_STATES.map((s) => ({ value: s.name, label: s.name }))}
              />
              <Select
                label="District *"
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
                options={districts.map((d) => ({ value: d, label: d }))}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <Input
                label="City / Town"
                placeholder="Secunderabad / Vijayawada"
                value={formData.city}
                onChange={(e) => setFormData({ ...formData, city: e.target.value })}
              />
              <Input
                label="Specific Area / Zone"
                placeholder="Bus Station / University Library"
                value={formData.area}
                onChange={(e) => setFormData({ ...formData, area: e.target.value })}
              />
              <Input
                label="Landmark"
                placeholder="Bench near Gate 3"
                value={formData.landmark}
                onChange={(e) => setFormData({ ...formData, landmark: e.target.value })}
              />
            </div>

            <Input
              label="Date Found *"
              type="date"
              required
              max={new Date().toISOString().split('T')[0]}
              value={formData.event_date}
              onChange={(e) => setFormData({ ...formData, event_date: e.target.value })}
            />
          </div>
        </div>

        {/* Section 3: Private Ownership Verification Details (Plum & Gold Border Card) */}
        <div className="rounded-3xl bg-[#302333] border-2 border-[#E9C68A]/50 p-6 sm:p-8 shadow-2xl space-y-6">
          <div className="flex items-center justify-between border-b border-[#9C5263]/40 pb-4">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-[#24151D] border border-[#E9C68A]/40 flex items-center justify-center text-[#E9C68A]">
                <Lock className="w-4 h-4" />
              </div>
              <div>
                <h2 className="text-xl font-serif font-bold text-[#F4EAD8]">3. Private Verification Details *</h2>
                <p className="text-xs text-[#E9C68A] font-medium">Strictly Confidential — Never Shown to Claimants or Public APIs</p>
              </div>
            </div>
            <Badge variant="gold" className="text-[10px]">Officer Eyes Only</Badge>
          </div>

          <div className="p-4 rounded-xl bg-[#24151D]/60 border border-[#A77A67]/30 flex items-start gap-3">
            <EyeOff className="w-5 h-5 text-[#E9C68A] shrink-0 mt-0.5" />
            <p className="text-xs text-[#DCC5A3]/80 leading-relaxed">
              Record at least one private detail that only the true owner would know (do not repeat this in the public description). Authorized Admins and Security Officers will compare these details against each claimant&apos;s independent answers.
            </p>
          </div>

          {privateDetailsError && (
            <div className="flex items-start gap-2 p-3 rounded-xl bg-red-900/30 border border-red-500/40 text-red-200 text-xs">
              <AlertCircle className="w-4 h-4 shrink-0 text-red-400 mt-0.5" />
              <span>{privateDetailsError}</span>
            </div>
          )}

          <div className="space-y-4">
            <Input
              label="Unique Marks / Scratches / Engravings"
              placeholder="e.g. Small scratch on bottom corner, initials engraved inside clasp"
              value={formData.unique_marks}
              onChange={(e) => {
                setFormData({ ...formData, unique_marks: e.target.value });
                if (privateDetailsError) setPrivateDetailsError(null);
              }}
            />
            <Textarea
              label="Hidden Characteristics / Unlisted Features"
              rows={2}
              placeholder="e.g. Sticker inside battery cover, lockscreen wallpaper description, custom keychain tag"
              value={formData.hidden_characteristics}
              onChange={(e) => {
                setFormData({ ...formData, hidden_characteristics: e.target.value });
                if (privateDetailsError) setPrivateDetailsError(null);
              }}
            />
            <Textarea
              label="Internal Contents Description"
              rows={2}
              placeholder="e.g. Transit card, specific receipts, or items stored inside compartments"
              value={formData.contents_description}
              onChange={(e) => {
                setFormData({ ...formData, contents_description: e.target.value });
                if (privateDetailsError) setPrivateDetailsError(null);
              }}
            />
            <Textarea
              label="Additional Confidential Clues"
              rows={2}
              placeholder="Any other private detail only the rightful owner can accurately describe..."
              value={formData.confidential_clues}
              onChange={(e) => {
                setFormData({ ...formData, confidential_clues: e.target.value });
                if (privateDetailsError) setPrivateDetailsError(null);
              }}
            />

            <div className="pt-4 border-t border-[#9C5263]/40 space-y-3">
              <div>
                <p className="text-xs font-semibold text-[#E9C68A]">
                  Category Verification Questions (Auto-attached for Claimants)
                </p>
                <p className="text-[11px] text-[#DCC5A3]/70">
                  Do not include answers in questions. Claimants will answer these independently when filing a claim.
                </p>
              </div>
              {questionTemplates.length > 0 && (
                <ul className="space-y-1.5 text-[11px] text-[#DCC5A3]/85">
                  {questionTemplates.map((t) => (
                    <li key={t.key} className="p-2.5 rounded-xl bg-[#24151D]/50 border border-white/10">
                      {t.question_text}
                    </li>
                  ))}
                </ul>
              )}
              {customQuestions.length > 0 && (
                <div className="space-y-1.5">
                  <p className="text-[10px] uppercase font-bold text-[#E9C68A]">Your Custom Questions</p>
                  {customQuestions.map((qText, idx) => (
                    <div
                      key={`${qText}-${idx}`}
                      className="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-[#24151D]/70 border border-[#E9C68A]/30 text-[11px] text-[#F4EAD8]"
                    >
                      <span>{qText}</span>
                      <button
                        type="button"
                        onClick={() => setCustomQuestions((prev) => prev.filter((_, i) => i !== idx))}
                        className="text-red-300 hover:text-red-200"
                        title="Remove custom question"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
              <div className="flex flex-col sm:flex-row gap-2">
                <div className="flex-1">
                  <Input
                    label="Add Custom Question (Optional)"
                    placeholder="e.g. What sticker is inside the compartment?"
                    value={newQuestionDraft}
                    onChange={(e) => setNewQuestionDraft(e.target.value)}
                  />
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleAddCustomQuestion}
                  className="border-[#E9C68A]/40 text-[#E9C68A] hover:bg-white/10 text-xs sm:self-end shrink-0"
                >
                  Add Question
                </Button>
              </div>
            </div>
          </div>
        </div>

        {/* Section 4: Found Item Photographs (Optional) */}
        <div className="rounded-3xl bg-[#512638] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-6">
          <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-4">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-[#24151D] border border-[#E9C68A]/40 flex items-center justify-center text-[#E9C68A]">
                <Camera className="w-4 h-4" />
              </div>
              <div>
                <h2 className="text-xl font-serif font-bold text-[#F4EAD8]">4. Found Item Photographs</h2>
                <p className="text-xs text-[#DCC5A3]/70">Optional clear photos of the exterior item (up to 5 images, max 5MB each) for AI visual matching.</p>
              </div>
            </div>
            <Badge variant="gold" className="text-[10px]">Optional</Badge>
          </div>

          {questionSaveError && (
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl bg-amber-900/30 border border-amber-500/40 text-amber-100 text-xs">
              <div className="flex items-start gap-2">
                <AlertCircle className="w-4 h-4 shrink-0 text-[#E9C68A] mt-0.5" />
                <span>{questionSaveError}</span>
              </div>
              {createdReportId && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="border-[#E9C68A]/40 text-[#F4EAD8] hover:bg-white/10 text-xs shrink-0"
                  onClick={() => navigate('/dashboard/my-reports')}
                >
                  Skip &amp; View Reports
                </Button>
              )}
            </div>
          )}

          {photoUploadError && (
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl bg-red-900/30 border border-red-500/40 text-red-200 text-xs">
              <div className="flex items-start gap-2">
                <AlertCircle className="w-4 h-4 shrink-0 text-red-400 mt-0.5" />
                <span>{photoUploadError}</span>
              </div>
              {createdReportId && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="border-red-300/40 text-[#F4EAD8] hover:bg-white/10 text-xs shrink-0"
                  onClick={() => navigate('/dashboard/my-reports')}
                >
                  Skip &amp; View Reports
                </Button>
              )}
            </div>
          )}

          {uploadedPhotographs.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-medium text-[#E9C68A]">Uploaded Photographs ({uploadedPhotographs.length})</p>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                {uploadedPhotographs.map((photo) => {
                  const src = resolveImageUrl(photo.thumbnail_url || photo.file_url);
                  return (
                    <div
                      key={photo.id}
                      className="relative rounded-xl overflow-hidden bg-[#24151D] border border-[#E9C68A]/40 aspect-square"
                    >
                      {src && <img src={src} alt="Uploaded found item" className="w-full h-full object-cover" />}
                      <button
                        type="button"
                        onClick={() => handleDeleteUploadedPhoto(photo.id)}
                        className="absolute top-1.5 right-1.5 w-6 h-6 rounded-full bg-black/70 hover:bg-red-600 text-white flex items-center justify-center transition-colors"
                        title="Delete uploaded photograph"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          <ImageUpload
            images={photos}
            onChange={setPhotos}
            maxImages={MAX_IMAGES_PER_REPORT}
            maxSizeMB={5}
            disabled={loading}
          />
        </div>

        {/* Action Buttons */}
        <div className="flex items-center justify-end gap-4 pt-2">
          <Button type="button" variant="outline" className="border-[#A77A67]/50 text-[#F4EAD8] hover:bg-[#512638]" onClick={() => navigate(-1)}>
            Cancel
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="lg"
            className="font-bold shadow-xl flex items-center gap-2 px-8"
            isLoading={loading}
          >
            <span>
              {createdReportId
                ? pendingQuestions.length > 0
                  ? 'Retry Saving Questions'
                  : 'Retry Photo Upload'
                : 'Log Found Report'}
            </span>
            <ArrowRight className="w-4 h-4" />
          </Button>
        </div>

      </form>
    </div>
  );
};