import React, { useState, useEffect } from 'react';
import { useAuthStore } from '@/stores/authStore';
import { Avatar } from '@/components/ui/Avatar';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { User, Mail, Phone, MapPin, ShieldCheck, CheckCircle2, Save } from 'lucide-react';
import { api } from '@/services/api';
import toast from 'react-hot-toast';

export const ProfilePage: React.FC = () => {
  const { user } = useAuthStore();
  const [firstName, setFirstName] = useState(user?.first_name || '');
  const [lastName, setLastName] = useState(user?.last_name || '');
  const [phone, setPhone] = useState(user?.phone || '');
  const [district, setDistrict] = useState(user?.profile?.district || 'Hyderabad');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (user) {
      setFirstName(user.first_name || '');
      setLastName(user.last_name || '');
      setPhone(user.phone || '');
      if (user.profile?.district) {
        setDistrict(user.profile.district);
      }
    }
  }, [user]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.put('/users/me', {
        first_name: firstName,
        last_name: lastName,
        phone: phone || undefined,
        district,
      });
      useAuthStore.getState().setUser(res.data);
      setSaved(true);
      toast.success('Profile details persisted successfully!');
      setTimeout(() => setSaved(false), 3000);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to update profile.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-8 text-left">
      
      {/* Header */}
      <div className="space-y-2">
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
          Identity & Verification
        </Badge>
        <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Personal Profile
        </h1>
        <p className="text-xs sm:text-sm text-[#DCC5A3]/80">
          Manage your verified contact credentials, notification endpoints, and trust tier.
        </p>
      </div>

      {/* Main Profile Card (Burgundy & Copper Surface) */}
      <div className="rounded-3xl bg-[#512638] border-2 border-[#A77A67]/40 p-6 sm:p-9 shadow-2xl space-y-8">
        
        {/* User Card Top Row */}
        <div className="flex flex-col sm:flex-row items-center gap-6 pb-6 border-b border-[#A77A67]/30">
          <Avatar
            name={user ? `${user.first_name} ${user.last_name}` : 'User'}
            src={user?.avatar_url}
            size="xl"
            className="border-2 border-[#E9C68A]/60 shadow-xl"
          />
          <div className="text-center sm:text-left space-y-1.5">
            <h2 className="text-2xl font-serif font-bold text-[#F4EAD8]">
              {user ? `${user.first_name} ${user.last_name}` : 'Member'}
            </h2>
            <p className="text-xs text-[#DCC5A3]/75 font-mono">{user?.email}</p>
            
            <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2 pt-1">
              <Badge variant="gold" className="text-[10px] uppercase font-bold">
                {user?.role ? user.role.replace('_', ' ') : 'INDIVIDUAL USER'}
              </Badge>
              <Badge variant="forest" className="text-[10px] flex items-center gap-1">
                <ShieldCheck className="w-3 h-3" />
                <span>Level 4 Trust Tier</span>
              </Badge>
            </div>
          </div>
        </div>

        {saved && (
          <div className="p-4 rounded-2xl bg-[#29443B] border border-[#E9C68A]/50 flex items-center gap-2 text-xs font-semibold text-[#E9C68A]">
            <CheckCircle2 className="w-4 h-4" />
            <span>Profile credentials updated in database successfully.</span>
          </div>
        )}

        <form onSubmit={handleSave} className="space-y-5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="First Name"
              required
              value={firstName}
              onChange={(e) => setFirstName(e.target.value)}
            />
            <Input
              label="Last Name"
              required
              value={lastName}
              onChange={(e) => setLastName(e.target.value)}
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input
              label="Verified Email"
              disabled
              value={user?.email || ''}
              helperText="Email cannot be modified directly"
            />
            <Input
              label="Phone Number"
              placeholder="+91 94401 23891"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              helperText="Used for automated handover SMS passes"
            />
          </div>

          <Input
            label="Primary Transit District"
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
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
              <span>{saving ? 'Persisting...' : 'Save Profile Changes'}</span>
            </Button>
          </div>
        </form>

      </div>

    </div>
  );
};
