import React, { useState, useEffect } from 'react';
import { Users, Search, Filter, ShieldCheck, UserCheck, ShieldAlert, MoreVertical, Edit2, Ban, CheckCircle2, X } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { adminService } from '@/services/admin.service';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';

export const UserManagementPage: React.FC = () => {
  const [users, setUsers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('all');

  // Edit role modal state
  const [roleModalUser, setRoleModalUser] = useState<any | null>(null);
  const [newRole, setNewRole] = useState('individual');
  const [roleReason, setRoleReason] = useState('Admin role revision');
  const [roleUpdating, setRoleUpdating] = useState(false);

  const fetchUsers = async () => {
    setLoading(true);
    try {
      const data = await adminService.getUsers({
        role: roleFilter !== 'all' ? roleFilter : undefined,
      });
      setUsers(Array.isArray(data) ? data : []);
    } catch (err: any) {
      toast.error('Failed to load user directory.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, [roleFilter]);

  const handleToggleSuspend = async (user: any) => {
    const isSuspended = user.status === 'suspended';
    const targetStatus = isSuspended ? 'active' : 'suspended';
    const promptReason = isSuspended
      ? 'Administrative reactivation'
      : window.prompt(`Enter reason for suspending user ${user.first_name} ${user.last_name}:`, 'Policy violation or suspicious claims activity');

    if (promptReason === null) return; // user cancelled prompt

    try {
      await adminService.updateUser(user.id, {
        status: targetStatus,
        reason: promptReason || 'Administrative decision',
      });
      toast.success(`User ${user.first_name} is now ${targetStatus.toUpperCase()}`);
      await fetchUsers();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to update user status.');
    }
  };

  const handleRoleChangeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!roleModalUser) return;
    setRoleUpdating(true);
    try {
      await adminService.updateUser(roleModalUser.id, {
        role: newRole,
        reason: roleReason || 'Administrative role override',
      });
      toast.success(`Role updated to ${newRole.toUpperCase()}`);
      setRoleModalUser(null);
      await fetchUsers();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to update role.');
    } finally {
      setRoleUpdating(false);
    }
  };

  const filteredUsers = users.filter((u) => {
    const name = `${u.first_name || ''} ${u.last_name || ''}`.toLowerCase();
    const email = (u.email || '').toLowerCase();
    const query = search.toLowerCase();
    return name.includes(query) || email.includes(query);
  });

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Access Control & Governance
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            User Directory & Access Control
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Inspect platform profiles, assign Security Officer authority, or enforce immediate account suspensions.
          </p>
        </div>

        <Link to="/admin/officers">
          <Button variant="primary" size="sm" className="font-bold flex items-center gap-1.5 shadow-md">
            <UserCheck className="w-4 h-4" />
            <span>Accredit Officer</span>
          </Button>
        </Link>
      </div>

      {/* Filter and Search Bar */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 shadow-2xl space-y-4">
        <div className="flex flex-col sm:flex-row gap-4">
          <div className="relative flex-1">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-[#E9C68A]" />
            <input
              type="text"
              placeholder="Search user by name or email..."
              className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2.5 pl-11 pr-4 text-sm text-[#F4EAD8] placeholder:text-[#A77A67]/70 focus:border-[#E9C68A] focus:outline-none focus:ring-1 focus:ring-[#E9C68A]/30"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <div className="flex items-center gap-2 overflow-x-auto">
            {['all', 'individual', 'security_officer', 'super_admin'].map((role) => (
              <button
                key={role}
                onClick={() => setRoleFilter(role)}
                className={`px-3 py-2 rounded-xl text-xs font-semibold whitespace-nowrap transition-all ${
                  roleFilter === role
                    ? 'bg-[#E9C68A] text-[#24151D] shadow-md'
                    : 'bg-[#24151D]/60 text-[#DCC5A3]/80 hover:text-[#F4EAD8]'
                }`}
              >
                {role === 'all' ? 'All Roles' : role.replace('_', ' ').toUpperCase()}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* User Table (Burgundy & Wine Surface) */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 shadow-2xl overflow-x-auto">
        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading users from database...</p>
          </div>
        ) : filteredUsers.length === 0 ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <p className="text-sm">No matching users found.</p>
          </div>
        ) : (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#A77A67]/30 text-[#DCC5A3]/70 uppercase tracking-wider text-[10px]">
                <th className="pb-3 px-3">User & Email</th>
                <th className="pb-3 px-3">Role</th>
                <th className="pb-3 px-3">Account Status</th>
                <th className="pb-3 px-3">Email Verified</th>
                <th className="pb-3 px-3">Joined Date</th>
                <th className="pb-3 px-3 text-right">Moderation Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#A77A67]/20">
              {filteredUsers.map((u) => {
                const isSuspended = u.status === 'suspended';
                const roleBadgeVariant = u.role === 'super_admin' ? 'gold' : u.role === 'security_officer' ? 'forest' : 'rosewood';

                return (
                  <tr key={u.id} className="hover:bg-[#24151D]/40 transition-colors">
                    <td className="py-4 px-3">
                      <p className="font-serif font-bold text-sm text-[#F4EAD8]">
                        {u.first_name} {u.last_name}
                      </p>
                      <p className="text-[11px] text-[#DCC5A3]/60 font-mono">{u.email}</p>
                    </td>
                    <td className="py-4 px-3">
                      <Badge variant={roleBadgeVariant} className="text-[10px] font-mono">
                        {u.role ? u.role.replace('_', ' ').toUpperCase() : 'USER'}
                      </Badge>
                    </td>
                    <td className="py-4 px-3">
                      <Badge variant={isSuspended ? 'danger' : 'forest'} className="text-[10px]">
                        {u.status ? u.status.toUpperCase() : 'ACTIVE'}
                      </Badge>
                    </td>
                    <td className="py-4 px-3">
                      <Badge variant={u.email_verified ? 'forest' : 'rosewood'} className="text-[10px]">
                        {u.email_verified ? 'VERIFIED' : 'PENDING'}
                      </Badge>
                    </td>
                    <td className="py-4 px-3 text-[#DCC5A3]/70 font-mono">
                      {u.created_at ? new Date(u.created_at).toLocaleDateString() : 'N/A'}
                    </td>
                    <td className="py-4 px-3 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <Button 
                          variant="outline" 
                          size="sm" 
                          className="border-white/20 text-[#F4EAD8] hover:bg-white/10 text-xs px-2.5 py-1"
                          onClick={() => {
                            setRoleModalUser(u);
                            setNewRole(u.role || 'individual');
                          }}
                        >
                          Edit Role
                        </Button>
                        <Button 
                          variant={isSuspended ? 'outline' : 'danger'} 
                          size="sm" 
                          className="text-xs px-2.5 py-1"
                          onClick={() => handleToggleSuspend(u)}
                        >
                          {isSuspended ? 'Unsuspend' : 'Suspend'}
                        </Button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Edit Role Modal */}
      {roleModalUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-md rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/50 p-6 shadow-2xl space-y-5 text-left">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-3">
              <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">
                Modify Role for {roleModalUser.first_name} {roleModalUser.last_name}
              </h3>
              <button 
                onClick={() => setRoleModalUser(null)}
                className="text-[#DCC5A3]/60 hover:text-[#F4EAD8]"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleRoleChangeSubmit} className="space-y-4">
              <Select
                label="Assigned System Role *"
                value={newRole}
                onChange={(e) => setNewRole(e.target.value)}
                options={[
                  { value: 'individual', label: 'Individual User' },
                  { value: 'security_officer', label: 'Security Officer' },
                  { value: 'super_admin', label: 'Super Admin' },
                ]}
              />

              <div>
                <label className="block text-xs font-semibold text-[#DCC5A3] mb-1">
                  Mandatory Audit Reason *
                </label>
                <input
                  type="text"
                  required
                  value={roleReason}
                  onChange={(e) => setRoleReason(e.target.value)}
                  placeholder="e.g. Promoted to Safe Spot Desk Officer"
                  className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2 px-3 text-xs text-[#F4EAD8] focus:border-[#E9C68A] focus:outline-none"
                />
              </div>

              <div className="pt-2 flex justify-end gap-2 border-t border-white/10">
                <Button 
                  type="button" 
                  variant="outline" 
                  size="sm" 
                  onClick={() => setRoleModalUser(null)}
                >
                  Cancel
                </Button>
                <Button 
                  type="submit" 
                  variant="primary" 
                  size="sm" 
                  disabled={roleUpdating}
                >
                  {roleUpdating ? 'Saving...' : 'Apply Role Update'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

    </div>
  );
};
