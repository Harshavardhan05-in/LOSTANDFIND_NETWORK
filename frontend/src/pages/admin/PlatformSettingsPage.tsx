import React, { useState, useEffect } from 'react';
import { Settings, Sliders, Shield, Zap, CheckCircle2, Save, AlertTriangle } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { adminService } from '@/services/admin.service';
import toast from 'react-hot-toast';

export const PlatformSettingsPage: React.FC = () => {
  const [imgWeight, setImgWeight] = useState('0.40');
  const [txtWeight, setTxtWeight] = useState('0.30');
  const [locWeight, setLocWeight] = useState('0.15');
  const [timeWeight, setTimeWeight] = useState('0.15');
  const [threshold, setThreshold] = useState('0.60');
  const [radiusKm, setRadiusKm] = useState('15');
  const [escrowFee, setEscrowFee] = useState('0.0');

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const fetchSettings = async () => {
      setLoading(true);
      try {
        const s = await adminService.getSettings();
        if (s) {
          setImgWeight(String(s.vision_weight ?? '0.40'));
          setTxtWeight(String(s.text_weight ?? '0.30'));
          setLocWeight(String(s.geo_weight ?? '0.15'));
          setTimeWeight(String(s.time_weight ?? '0.15'));
          setThreshold(String(s.alert_threshold ?? '0.60'));
          setRadiusKm(String(s.officer_radius_km ?? '15'));
          setEscrowFee(String(s.escrow_fee_percent ?? '0.0'));
        }
      } catch (err) {
        toast.error('Failed to load platform settings from server.');
      } finally {
        setLoading(false);
      }
    };
    fetchSettings();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    const sum = Number(imgWeight) + Number(txtWeight) + Number(locWeight) + Number(timeWeight);
    if (Math.abs(sum - 1.0) > 0.01) {
      toast.error(`Weights must sum to 1.00 (current sum: ${sum.toFixed(2)})`);
      return;
    }

    setSaving(true);
    try {
      await adminService.updateSettings({
        vision_weight: Number(imgWeight),
        text_weight: Number(txtWeight),
        geo_weight: Number(locWeight),
        time_weight: Number(timeWeight),
        alert_threshold: Number(threshold),
        officer_radius_km: Number(radiusKm),
        escrow_fee_percent: Number(escrowFee),
      });
      setSaved(true);
      toast.success('Platform parameters persisted and synced across workers!');
      setTimeout(() => setSaved(false), 4000);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to save settings.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8 text-left">
      
      {/* Header */}
      <div className="space-y-2">
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
          Global Runtime Configuration
        </Badge>
        <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Platform Parameters & AI Weights
        </h1>
        <p className="text-xs sm:text-sm text-[#DCC5A3]/80">
          Calibrate neural cross-matching coefficients, alert thresholds, and regional escrow policies. Changes persist across worker restarts.
        </p>
      </div>

      {saved && (
        <div className="p-4 rounded-2xl bg-[#29443B] border border-[#E9C68A]/50 flex items-center gap-2 text-xs font-semibold text-[#E9C68A]">
          <CheckCircle2 className="w-4 h-4" />
          <span>Global platform parameters updated and synced across all backend worker nodes.</span>
        </div>
      )}

      {loading ? (
        <div className="p-12 text-center text-[#DCC5A3]/70">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
          <p className="mt-3 text-sm">Loading platform parameters...</p>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-8">
          
          {/* Section 1: AI Formula Weights (Burgundy Card) */}
          <div className="rounded-3xl bg-[#512638] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-6">
            <div className="flex items-center gap-2.5 pb-4 border-b border-[#A77A67]/30">
              <Sliders className="w-5 h-5 text-[#E9C68A]" />
              <div>
                <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Multimodal Neural Fusion Weights</h3>
                <p className="text-xs text-[#DCC5A3]/70">Weights must sum exactly to 1.00 (100%).</p>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              <Input
                label="Vision Weight"
                value={imgWeight}
                onChange={(e) => setImgWeight(e.target.value)}
                helperText="CLIP ViT-B/32"
              />
              <Input
                label="Text Semantic"
                value={txtWeight}
                onChange={(e) => setTxtWeight(e.target.value)}
                helperText="MiniLM Sentence"
              />
              <Input
                label="Geo Proximity"
                value={locWeight}
                onChange={(e) => setLocWeight(e.target.value)}
                helperText="Transit Corridor"
              />
              <Input
                label="Time Decay"
                value={timeWeight}
                onChange={(e) => setTimeWeight(e.target.value)}
                helperText="Decay Window"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
              <Input
                label="Minimum Alert Notification Threshold"
                value={threshold}
                onChange={(e) => setThreshold(e.target.value)}
                helperText="Matches above this score immediately trigger user notifications and officer triage."
              />
              <Input
                label="Officer Routing Radius (km)"
                value={radiusKm}
                onChange={(e) => setRadiusKm(e.target.value)}
                helperText="Geographic geofence for automatically dispatching claims to station officers."
              />
            </div>
          </div>

          {/* Section 2: Financial Escrow & Security (Deep Wine Card) */}
          <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-6">
            <div className="flex items-center gap-2.5 pb-4 border-b border-[#A77A67]/30">
              <Shield className="w-5 h-5 text-[#E9C68A]" />
              <div>
                <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Escrow & Protection Policies</h3>
                <p className="text-xs text-[#DCC5A3]/70">Cryptographic dual-token verification parameters.</p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Platform Recovery Escrow Fee (%)"
                value={escrowFee}
                onChange={(e) => setEscrowFee(e.target.value)}
                helperText="Fee deducted on monetary reward disbursement (currently 0% promotion)."
              />
            </div>

            <div className="pt-2 flex justify-end">
              <Button 
                type="submit" 
                variant="primary" 
                size="md" 
                disabled={saving}
                className="font-bold flex items-center gap-2 shadow-lg"
              >
                <Save className="w-4 h-4" />
                <span>{saving ? 'Persisting Parameters...' : 'Save & Deploy Parameters'}</span>
              </Button>
            </div>
          </div>

        </form>
      )}

    </div>
  );
};
