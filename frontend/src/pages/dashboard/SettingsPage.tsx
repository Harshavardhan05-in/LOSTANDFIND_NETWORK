import React, { useState } from 'react';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Badge } from '@/components/ui/Badge';
import { Lock, ShieldAlert, KeyRound, CheckCircle2, AlertTriangle, Save } from 'lucide-react';
import { api } from '@/services/api';
import toast from 'react-hot-toast';

export const SettingsPage: React.FC = () => {
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [saving, setSaving] = useState(false);
  const [passwordSaved, setPasswordSaved] = useState(false);

  const handlePasswordSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPassword !== confirmPassword) {
      toast.error('New passwords do not match.');
      return;
    }
    if (newPassword.length < 8) {
      toast.error('Password must be at least 8 characters long.');
      return;
    }

    setSaving(true);
    try {
      await api.post('/auth/change-password', {
        current_password: currentPassword,
        new_password: newPassword,
      });
      setPasswordSaved(true);
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      toast.success('Password updated successfully in database.');
      setTimeout(() => setPasswordSaved(false), 3000);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to update password.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-8 text-left">
      
      {/* Header */}
      <div className="space-y-2">
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
          Security & Access Control
        </Badge>
        <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Account Settings
        </h1>
        <p className="text-xs sm:text-sm text-[#DCC5A3]/80">
          Manage cryptographic authentication credentials, active sessions, and privacy flags.
        </p>
      </div>

      {/* Password Update Card (Deep Wine & Copper) */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-6">
        <div className="flex items-center gap-3 pb-4 border-b border-[#A77A67]/30">
          <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A]">
            <KeyRound className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Change Password</h3>
            <p className="text-xs text-[#DCC5A3]/70">Use a strong password with at least 8 characters including special symbols.</p>
          </div>
        </div>

        {passwordSaved && (
          <div className="p-4 rounded-2xl bg-[#29443B] border border-[#E9C68A]/50 flex items-center gap-2 text-xs font-semibold text-[#E9C68A]">
            <CheckCircle2 className="w-4 h-4" />
            <span>Password updated successfully.</span>
          </div>
        )}

        <form onSubmit={handlePasswordSubmit} className="space-y-4">
          <Input 
            label="Current Password" 
            type="password" 
            required
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Input 
              label="New Password" 
              type="password" 
              required
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              helperText="Min. 8 characters"
            />
            <Input 
              label="Confirm New Password" 
              type="password" 
              required
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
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
              <span>{saving ? 'Updating Password...' : 'Save New Password'}</span>
            </Button>
          </div>
        </form>
      </div>

    </div>
  );
};
