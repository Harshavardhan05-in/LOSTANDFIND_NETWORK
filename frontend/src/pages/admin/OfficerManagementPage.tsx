import React, { useState, useEffect } from 'react';
import { ShieldCheck, Plus, MapPin, Award, CheckCircle2, UserCheck, Phone, X, AlertCircle } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Select } from '@/components/ui/Select';
import { adminService } from '@/services/admin.service';
import { TELANGANA_DISTRICTS, AP_DISTRICTS } from '@/lib/constants';
import toast from 'react-hot-toast';

export const OfficerManagementPage: React.FC = () => {
  const [officers, setOfficers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Form state
  const [formData, setFormData] = useState({
    firstName: '',
    lastName: '',
    email: '',
    password: '',
    phone: '',
    badgeNumber: '',
    station: '',
    state: 'Telangana',
    district: 'Hyderabad',
  });

  const fetchOfficers = async () => {
    setLoading(true);
    try {
      const data = await adminService.getOfficers();
      setOfficers(Array.isArray(data) ? data : []);
    } catch (err: any) {
      toast.error('Failed to load accredited officers.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOfficers();
  }, []);

  const handleCreateOfficer = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await adminService.createOfficer({
        email: formData.email,
        password: formData.password,
        first_name: formData.firstName,
        last_name: formData.lastName,
        phone: formData.phone || undefined,
        badge_number: formData.badgeNumber || undefined,
        station: formData.station,
        district: formData.district,
        state: formData.state,
      });
      toast.success(`Officer ${formData.firstName} ${formData.lastName} accredited successfully!`);
      setModalOpen(false);
      setFormData({
        firstName: '',
        lastName: '',
        email: '',
        password: '',
        phone: '',
        badgeNumber: '',
        station: '',
        state: 'Telangana',
        district: 'Hyderabad',
      });
      await fetchOfficers();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to accredit officer.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleDuty = async (officer: any) => {
    try {
      const updated = await adminService.updateOfficer(officer.id, {
        is_available: !officer.is_available,
      });
      toast.success(`Officer ${officer.name} is now ${updated.is_available ? 'On Duty' : 'Off Duty'}`);
      await fetchOfficers();
    } catch (err: any) {
      toast.error('Failed to update officer duty status.');
    }
  };

  const districts = formData.state === 'Telangana' ? TELANGANA_DISTRICTS : AP_DISTRICTS;

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Human Authority & Verification Network
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Security Officer Roster
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Accredit station officers, issue official badges, and monitor physical custody clearance rates across corridors.
          </p>
        </div>

        <Button 
          variant="primary" 
          size="sm" 
          className="font-bold flex items-center gap-1.5 shadow-md"
          onClick={() => setModalOpen(true)}
        >
          <Plus className="w-4 h-4" />
          <span>Accredit New Officer</span>
        </Button>
      </div>

      {/* Loading state */}
      {loading ? (
        <div className="p-12 text-center text-[#DCC5A3]/70">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
          <p className="mt-3 text-sm">Loading security officer roster from database...</p>
        </div>
      ) : officers.length === 0 ? (
        <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-4">
          <ShieldCheck className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
          <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">No Accredited Officers Yet</h3>
          <p className="text-xs text-[#DCC5A3]/80 max-w-md mx-auto">
            Click "Accredit New Officer" above to register and issue verification authority to your first Safe Spot or Station Officer.
          </p>
          <Button variant="primary" size="sm" onClick={() => setModalOpen(true)}>
            Accredit Officer
          </Button>
        </div>
      ) : (
        /* Officers Grid */
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {officers.map((off, idx) => {
            const surfaceClass = idx % 3 === 0 
              ? 'bg-[#512638] border-[#A77A67]/50' 
              : idx % 3 === 1 
              ? 'bg-[#302333] border-[#9C5263]/60' 
              : 'bg-[#351C2B] border-[#A77A67]/50';

            return (
              <div
                key={off.id}
                className={`rounded-3xl border-2 p-6 shadow-2xl flex flex-col justify-between space-y-5 ${surfaceClass}`}
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <Badge variant="gold" className="text-[10px] font-mono font-bold">
                      {off.badge_number}
                    </Badge>
                    <Badge variant={off.is_available ? 'forest' : 'rosewood'} className="text-[10px]">
                      {off.is_available ? 'ON DUTY' : 'OFF DUTY'}
                    </Badge>
                  </div>

                  <div>
                    <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">{off.name}</h3>
                    <p className="text-xs text-[#E9C68A] flex items-center gap-1.5 mt-0.5">
                      <MapPin className="w-3.5 h-3.5" />
                      <span>{off.district}</span>
                    </p>
                  </div>

                  <div className="p-3.5 rounded-2xl bg-[#24151D]/60 border border-white/10 space-y-1.5 text-xs text-[#DCC5A3]/80">
                    <p><strong>Post:</strong> {off.station}</p>
                    <p><strong>Phone:</strong> {off.phone || 'Not recorded'}</p>
                    <p><strong>Email:</strong> {off.email}</p>
                  </div>
                </div>

                <div className="pt-2 border-t border-white/10 flex items-center justify-between">
                  <div className="text-xs">
                    <span className="text-[#DCC5A3]/60 block text-[10px] uppercase">Active Cases / Recoveries</span>
                    <span className="font-serif font-bold text-base text-[#F4EAD8]">
                      {off.active_cases || 0} / {off.total_clearances || 0}
                    </span>
                  </div>
                  <Button 
                    variant="outline" 
                    size="sm" 
                    className="border-white/30 text-[#F4EAD8] hover:bg-white/10 text-xs"
                    onClick={() => handleToggleDuty(off)}
                  >
                    {off.is_available ? 'Set Off Duty' : 'Set On Duty'}
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Accredit Officer Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-lg rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/50 p-6 sm:p-8 shadow-2xl space-y-6 text-left">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-4">
              <div className="flex items-center gap-2.5">
                <ShieldCheck className="w-6 h-6 text-[#E9C68A]" />
                <h3 className="text-2xl font-serif font-bold text-[#F4EAD8]">Accredit Security Officer</h3>
              </div>
              <button 
                onClick={() => setModalOpen(false)} 
                className="text-[#DCC5A3]/60 hover:text-[#F4EAD8] p-1 rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleCreateOfficer} className="space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="First Name *"
                  required
                  placeholder="e.g. Ramesh"
                  value={formData.firstName}
                  onChange={(e) => setFormData({ ...formData, firstName: e.target.value })}
                />
                <Input
                  label="Last Name *"
                  required
                  placeholder="e.g. Sundaram"
                  value={formData.lastName}
                  onChange={(e) => setFormData({ ...formData, lastName: e.target.value })}
                />
              </div>

              <Input
                label="Official Email *"
                type="email"
                required
                placeholder="sundaram.officer@findnest.io"
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
              />

              <div className="grid grid-cols-2 gap-3">
                <Input
                  label="Temporary Password *"
                  type="password"
                  required
                  placeholder="Min 8 characters"
                  value={formData.password}
                  onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                />
                <Input
                  label="Phone Number"
                  placeholder="+91 94401 23891"
                  value={formData.phone}
                  onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <Select
                  label="State *"
                  value={formData.state}
                  onChange={(e) => setFormData({ ...formData, state: e.target.value })}
                  options={[
                    { value: 'Telangana', label: 'Telangana' },
                    { value: 'Andhra Pradesh', label: 'Andhra Pradesh' },
                  ]}
                />
                <Select
                  label="Jurisdiction District *"
                  value={formData.district}
                  onChange={(e) => setFormData({ ...formData, district: e.target.value })}
                  options={districts.map((d) => ({ value: d, label: d }))}
                />
              </div>

              <Input
                label="Station / Safe Spot Post *"
                required
                placeholder="e.g. HITEC City Metro Station Safe Spot Desk"
                value={formData.station}
                onChange={(e) => setFormData({ ...formData, station: e.target.value })}
              />

              <Input
                label="Badge Number (Optional - Auto-generated if blank)"
                placeholder="e.g. TS-SEC-412"
                value={formData.badgeNumber}
                onChange={(e) => setFormData({ ...formData, badgeNumber: e.target.value })}
              />

              <div className="pt-3 flex justify-end gap-3 border-t border-white/10">
                <Button 
                  type="button" 
                  variant="outline" 
                  size="sm" 
                  onClick={() => setModalOpen(false)}
                >
                  Cancel
                </Button>
                <Button 
                  type="submit" 
                  variant="primary" 
                  size="sm" 
                  disabled={submitting} 
                  className="font-bold flex items-center gap-1.5"
                >
                  <Plus className="w-4 h-4" />
                  <span>{submitting ? 'Accrediting...' : 'Accredit Officer'}</span>
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
};
