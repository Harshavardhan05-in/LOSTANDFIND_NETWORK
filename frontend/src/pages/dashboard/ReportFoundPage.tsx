import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { PackageCheck, MapPin, Calendar, Clock, ShieldCheck, ArrowRight, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Textarea } from '@/components/ui/Textarea';
import { Select } from '@/components/ui/Select';
import { Badge } from '@/components/ui/Badge';
import { CATEGORIES, INDIAN_STATES, TELANGANA_DISTRICTS, AP_DISTRICTS } from '@/lib/constants';
import { CategoryOption, reportService } from '@/services/report.service';
import toast from 'react-hot-toast';

export const ReportFoundPage: React.FC = () => {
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
    description: '',
    city: '',
    area: '',
    landmark: '',
    event_date: new Date().toISOString().split('T')[0],
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const catUuid = reportService.resolveCategoryUuid(formData.category_id, categories);
      await reportService.createReport({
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
        event_date: formData.event_date,
      });
      toast.success('Found item reported successfully! AI matching scan is running.');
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
            <span>Log Found Report</span>
            <ArrowRight className="w-4 h-4" />
          </Button>
        </div>

      </form>
    </div>
  );
};