import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Upload, MapPin, Calendar, Clock, Lock, Sparkles, ShieldAlert, ArrowRight, EyeOff } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Textarea } from '@/components/ui/Textarea';
import { Select } from '@/components/ui/Select';
import { Badge } from '@/components/ui/Badge';
import { CATEGORIES, INDIAN_STATES, TELANGANA_DISTRICTS, AP_DISTRICTS } from '@/lib/constants';
import { CategoryOption, reportService } from '@/services/report.service';
import toast from 'react-hot-toast';

export const ReportLostPage: React.FC = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [categories, setCategories] = useState<CategoryOption[]>([]);
  const [state, setState] = useState('Telangana');
  const [district, setDistrict] = useState('Hyderabad');

  useEffect(() => {
    reportService.getCategories().then(setCategories).catch(() => {});
  }, []);

  const districts = state === 'Telangana' ? TELANGANA_DISTRICTS : AP_DISTRICTS;

  const [formData, setFormData] = useState({
    item_name: '',
    category_id: 'electronics',
    brand: '',
    color: '',
    model_name: '',
    description: '',
    city: '',
    area: '',
    landmark: '',
    event_date: new Date().toISOString().split('T')[0],
    reward_amount: 0,
    unique_marks: '',
    hidden_characteristics: '',
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const catUuid = reportService.resolveCategoryUuid(formData.category_id, categories);
      await reportService.createReport({
        type: 'lost',
        category_id: catUuid,
        item_name: formData.item_name,
        brand: formData.brand || undefined,
        color: formData.color || undefined,
        model_name: formData.model_name || undefined,
        description: formData.description,
        state,
        district,
        city: formData.city || undefined,
        area: formData.area || undefined,
        landmark: formData.landmark || undefined,
        event_date: formData.event_date,
        reward_amount: Number(formData.reward_amount),
        private_details: {
          unique_marks: formData.unique_marks || undefined,
          hidden_characteristics: formData.hidden_characteristics || undefined,
        },
      });
      toast.success('Lost item reported successfully! AI matching scan is running.');
      navigate('/dashboard/my-reports');
    } catch (err: any) {
      toast.error(err.response?.data?.message || err.response?.data?.detail || err.message || 'Failed to submit report');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8 text-left">
      
      {/* Header Banner */}
      <div className="space-y-2">
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40">
          Lost Item Registration
        </Badge>
        <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Report a Lost Belonging
        </h1>
        <p className="text-xs sm:text-sm text-[#DCC5A3]/80">
          Provide public visual characteristics for AI neural matching, along with confidential clues that prove indisputable ownership.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-8">
        
        {/* Section 1: Item Information (Burgundy Card) */}
        <div className="rounded-3xl bg-[#512638] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-6">
          <div className="border-b border-[#A77A67]/30 pb-4">
            <h2 className="text-xl font-serif font-bold text-[#F4EAD8]">1. Item Characteristics</h2>
            <p className="text-xs text-[#DCC5A3]/70">Public descriptors utilized by the multimodal vector similarity engine.</p>
          </div>

          <div className="space-y-4">
            <Input
              label="Item Name *"
              required
              placeholder="e.g. Midnight Blue Dell XPS 15 Laptop"
              value={formData.item_name}
              onChange={(e) => setFormData({ ...formData, item_name: e.target.value })}
            />

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Select
                label="Item Category *"
                value={formData.category_id}
                onChange={(e) => setFormData({ ...formData, category_id: e.target.value })}
                options={CATEGORIES.map((c) => ({ value: c.id, label: c.name }))}
              />
              <Input
                label="Brand / Manufacturer"
                placeholder="Apple, Dell, Sony, Titan, Wildhorn"
                value={formData.brand}
                onChange={(e) => setFormData({ ...formData, brand: e.target.value })}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Primary Exterior Color"
                placeholder="Matte Black / Space Gray"
                value={formData.color}
                onChange={(e) => setFormData({ ...formData, color: e.target.value })}
              />
              <Input
                label="Model Number / Series"
                placeholder="XPS 9520 / A2484 / Watch Series 8"
                value={formData.model_name}
                onChange={(e) => setFormData({ ...formData, model_name: e.target.value })}
              />
            </div>

            <Textarea
              label="Public Visual Description *"
              required
              rows={3}
              placeholder="Describe outer features, visible case, exterior stickers, or recognizable wear patterns..."
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
            />
          </div>
        </div>

        {/* Section 2: Location & Occurrence Date (Deep Wine Card) */}
        <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-6">
          <div className="border-b border-[#A77A67]/30 pb-4">
            <h2 className="text-xl font-serif font-bold text-[#F4EAD8]">2. Location & Occurrence Telemetry</h2>
            <p className="text-xs text-[#DCC5A3]/70">Where and approximately when was the item misplaced?</p>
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
                placeholder="Gachibowli / Madhapur"
                value={formData.city}
                onChange={(e) => setFormData({ ...formData, city: e.target.value })}
              />
              <Input
                label="Specific Area / Zone"
                placeholder="Metro Station / Food Court"
                value={formData.area}
                onChange={(e) => setFormData({ ...formData, area: e.target.value })}
              />
              <Input
                label="Landmark"
                placeholder="Platform 2 Gate B, Near CCD"
                value={formData.landmark}
                onChange={(e) => setFormData({ ...formData, landmark: e.target.value })}
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Date Misplaced *"
                type="date"
                required
                max={new Date().toISOString().split('T')[0]}
                value={formData.event_date}
                onChange={(e) => setFormData({ ...formData, event_date: e.target.value })}
              />
              <Input
                label="Optional Reward (₹ INR)"
                type="number"
                min="0"
                placeholder="0"
                value={formData.reward_amount}
                onChange={(e) => setFormData({ ...formData, reward_amount: Number(e.target.value) })}
              />
            </div>
          </div>
        </div>

        {/* Section 3: Confidential Clues (Plum & Gold Border Card) */}
        <div className="rounded-3xl bg-[#302333] border-2 border-[#E9C68A]/50 p-6 sm:p-8 shadow-2xl space-y-6">
          <div className="flex items-center justify-between border-b border-[#9C5263]/40 pb-4">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-[#24151D] border border-[#E9C68A]/40 flex items-center justify-center text-[#E9C68A]">
                <Lock className="w-4 h-4" />
              </div>
              <div>
                <h2 className="text-xl font-serif font-bold text-[#F4EAD8]">3. Zero-Knowledge Proof Clues</h2>
                <p className="text-xs text-[#E9C68A] font-medium">Strictly Confidential — Hidden from Public Directory</p>
              </div>
            </div>
            <Badge variant="gold" className="text-[10px]">Officer Eyes Only</Badge>
          </div>

          <div className="p-4 rounded-xl bg-[#24151D]/60 border border-[#A77A67]/30 flex items-start gap-3">
            <EyeOff className="w-5 h-5 text-[#E9C68A] shrink-0 mt-0.5" />
            <p className="text-xs text-[#DCC5A3]/80 leading-relaxed">
              These details are encrypted and will never appear on public search cards. When someone reports finding your item, an accredited Security Officer compares their findings against these secret marks to authorize physical custody release.
            </p>
          </div>

          <div className="space-y-4">
            <Input
              label="Unique Scratches / Private Markings"
              placeholder="e.g. Tiny crack on upper-left corner of screen, Batman decal inside laptop lid"
              value={formData.unique_marks}
              onChange={(e) => setFormData({ ...formData, unique_marks: e.target.value })}
            />
            <Textarea
              label="Hidden Interior Contents / Identification"
              rows={3}
              placeholder="e.g. Blue Parker pen in side pocket, driver license ending in 4821, specific family photo wallpaper..."
              value={formData.hidden_characteristics}
              onChange={(e) => setFormData({ ...formData, hidden_characteristics: e.target.value })}
            />
          </div>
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
            <span>Submit Lost Report</span>
            <ArrowRight className="w-4 h-4" />
          </Button>
        </div>

      </form>
    </div>
  );
};