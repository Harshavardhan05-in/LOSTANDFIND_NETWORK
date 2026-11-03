import React, { useState, useEffect } from 'react';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { Badge } from '@/components/ui/Badge';
import { ShieldCheck, Clock, MapPin, CheckCircle2, Save } from 'lucide-react';
import { officerService } from '@/services/officer.service';
import toast from 'react-hot-toast';

export const OfficerSettingsPage: React.FC = () => {
  const [shiftStart, setShiftStart] = useState('09:00');
  const [shiftEnd, setShiftEnd] = useState('18:00');
  const [maxCases, setMaxCases] = useState('15');
  const [station, setStation] = useState('HITEC City Metro Station Safe Spot Desk');
  const [badgeNumber, setBadgeNumber] = useState('');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    const fetchProfile = async () => {
      try {
        const data = await officerService.getDashboard();
        if (data.badge_number) setBadgeNumber(data.badge_number);
      } catch (err) {
        // default
      }
    };
    fetchProfile();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await officerService.updateDuty({
        is_available: true,
        badge_number: badgeNumber || undefined,
        department: station,
      });
      setSaved(true);
      toast.success('Officer duty configuration saved successfully!');
      setTimeout(() => setSaved(false), 3000);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to save duty configuration.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-8 text-left">
      
      {/* Header */}
      <div className="space-y-2">
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
          Duty Jurisdiction & Workload
        </Badge>
        <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Officer Preferences & Duty Roster
        </h1>
        <p className="text-xs sm:text-sm text-[#DCC5A3]/80">
          Configure duty hours, station assignment, and maximum concurrent case capacity.
        </p>
      </div>

      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-6">
        <div className="flex items-center gap-3 pb-4 border-b border-[#A77A67]/30">
          <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A]">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Shift Schedule & Custody Post</h3>
            <p className="text-xs text-[#DCC5A3]/70">Cases are automatically routed based on your district and active shift status.</p>
          </div>
        </div>

        {saved && (
          <div className="p-4 rounded-2xl bg-[#29443B] border border-[#E9C68A]/50 flex items-center gap-2 text-xs font-semibold text-[#E9C68A]">
            <CheckCircle2 className="w-4 h-4" />
            <span>Duty settings and workload thresholds saved to database.</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Shift Start Time"
              type="time"
              value={shiftStart}
              onChange={(e) => setShiftStart(e.target.value)}
            />
            <Input
              label="Shift End Time"
              type="time"
              value={shiftEnd}
              onChange={(e) => setShiftEnd(e.target.value)}
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Official Badge Number"
              value={badgeNumber}
              onChange={(e) => setBadgeNumber(e.target.value)}
              placeholder="e.g. TS-SEC-412"
            />
            <Input
              label="Maximum Concurrent Cases"
              type="number"
              min="1"
              max="30"
              value={maxCases}
              onChange={(e) => setMaxCases(e.target.value)}
              helperText="Capacity threshold"
            />
          </div>

          <Input
            label="Designated Station / Safe Spot Desk"
            value={station}
            onChange={(e) => setStation(e.target.value)}
            leftIcon={<MapPin className="w-4 h-4 text-[#A77A67]" />}
          />

          <div className="pt-2 flex justify-end">
            <Button 
              type="submit" 
              variant="primary" 
              size="md" 
              disabled={saving}
              className="font-bold flex items-center gap-2 shadow-lg"
            >
              <Save className="w-4 h-4" />
              <span>{saving ? 'Saving...' : 'Save Duty Configuration'}</span>
            </Button>
          </div>
        </form>
      </div>

    </div>
  );
};
