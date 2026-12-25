import React, { useState, useEffect, useCallback } from 'react';
import {
  Search,
  UserCheck,
  X,
  Eye,
  Trash2,
  RotateCcw,
  Ban,
  ChevronLeft,
  ChevronRight,
  AlertTriangle,
} from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Select';
import { adminService, AdminUserDetails } from '@/services/admin.service';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';

export const UserManagementPage: React.FC = () => {
  const [users, setUsers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);

  // Edit role modal state
  const [roleModalUser, setRoleModalUser] = useState<any | null>(null);
  const [newRole, setNewRole] = useState('individual');
  const [roleReason, setRoleReason] = useState('Admin role revision');
  const [roleUpdating, setRoleUpdating] = useState(false);

  // Details modal state
  const [detailsUser, setDetailsUser] = useState<AdminUserDetails | null>(null);
  const [detailsLoading, setDetailsLoading] = useState(false);

  // Action modal (suspend / unsuspend / delete / permanent delete)
  const [actionModal, setActionModal] = useState<{
    mode: 'suspend' | 'unsuspend' | 'restore' | 'delete' | 'permanent_delete';
    user: any;
  } | null>(null);
  const [actionReason, setActionReason] = useState('');
  const [confirmSuperAdmin, setConfirmSuperAdmin] = useState(false);
  const [actionSubmitting, setActionSubmitting] = useState(false);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(search.trim());
      setPage(1);
    }, 250);
    return () => clearTimeout(t);
  }, [search]);

  const fetchUsers = useCallback(async () => {
    setLoading(true);
    try {
      const data = await adminService.searchUsers({
        search: debouncedSearch || undefined,
        role: roleFilter !== 'all' ? roleFilter : undefined,
        status: statusFilter !== 'all' ? statusFilter : undefined,
        page,
        page_size: 20,
      });
      setUsers(Array.isArray(data.items) ? data.items : []);
      setTotal(data.total ?? 0);
      setTotalPages(Math.max(1, data.total_pages ?? 1));
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to load user directory.');
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, roleFilter, statusFilter, page]);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const openDetails = async (userId: string) => {
    setDetailsLoading(true);
    setDetailsUser(null);
    try {
      const detail = await adminService.getUserDetails(userId);
      setDetailsUser(detail);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to load user details.');
    } finally {
      setDetailsLoading(false);
    }
  };

  const openActionModal = (
    mode: 'suspend' | 'unsuspend' | 'restore' | 'delete' | 'permanent_delete',
    user: any
  ) => {
    setActionModal({ mode, user });
    setActionReason(mode === 'unsuspend' || mode === 'restore' ? 'Access restored by Super Admin' : '');
    setConfirmSuperAdmin(false);
  };

  const handleActionSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!actionModal) return;
    const trimmed = actionReason.trim();
    if (trimmed.length < 5 && (actionModal.mode === 'suspend' || actionModal.mode === 'delete' || actionModal.mode === 'permanent_delete')) {
      toast.error('Please enter a reason of at least 5 characters.');
      return;
    }
    setActionSubmitting(true);
    try {
      const { mode, user } = actionModal;
      if (mode === 'suspend') {
        await adminService.suspendUser(user.id, trimmed);
        toast.success(`Suspended ${user.email} and revoked active sessions.`);
      } else if (mode === 'unsuspend') {
        await adminService.unsuspendUser(user.id, trimmed || 'Access restored by Super Admin');
        toast.success(`Restored access for ${user.email}.`);
      } else if (mode === 'restore') {
        await adminService.restoreUser(user.id, trimmed || 'Account restored by Super Admin');
        toast.success(`Account restored for ${user.email}.`);
      } else if (mode === 'delete') {
        await adminService.deleteUser(user.id, {
          reason: trimmed,
          permanent: false,
          confirm_super_admin_delete: confirmSuperAdmin,
        });
        toast.success(`Moved ${user.email} to recoverable deletion.`);
      } else if (mode === 'permanent_delete') {
        await adminService.deleteUser(user.id, {
          reason: trimmed,
          permanent: true,
          confirm_super_admin_delete: confirmSuperAdmin,
        });
        toast.success(`Permanently deleted ${user.email}. Audit record preserved.`);
      }
      setActionModal(null);
      await fetchUsers();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Administrative action failed.');
    } finally {
      setActionSubmitting(false);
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
            Search users (including suspended & deleted history), suspend with session revocation, restore, or delete safely.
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
        <div className="flex flex-col lg:flex-row gap-4">
          <div className="relative flex-1">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-[#E9C68A]" />
            <input
              type="text"
              placeholder="Search user by name, email, or user ID..."
              className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2.5 pl-11 pr-4 text-sm text-[#F4EAD8] placeholder:text-[#A77A67]/70 focus:border-[#E9C68A] focus:outline-none focus:ring-1 focus:ring-[#E9C68A]/30"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <div className="flex items-center gap-2 overflow-x-auto">
            {['all', 'individual', 'security_officer', 'super_admin'].map((role) => (
              <button
                key={role}
                onClick={() => {
                  setRoleFilter(role);
                  setPage(1);
                }}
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

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[#A77A67]/20">
          <div className="flex items-center gap-2 overflow-x-auto">
            {['all', 'active', 'suspended', 'deactivated', 'deleted'].map((st) => (
              <button
                key={st}
                onClick={() => {
                  setStatusFilter(st);
                  setPage(1);
                }}
                className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold uppercase tracking-wide transition-all ${
                  statusFilter === st
                    ? 'bg-[#512638] text-[#E9C68A] border border-[#E9C68A]/50'
                    : 'bg-[#24151D]/40 text-[#DCC5A3]/70 hover:text-[#F4EAD8] border border-transparent'
                }`}
              >
                {st}
              </button>
            ))}
          </div>
          <span className="text-[11px] font-mono text-[#DCC5A3]/70">{total} total accounts</span>
        </div>
      </div>

      {/* User Table */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 shadow-2xl overflow-x-auto">
        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading users from database...</p>
          </div>
        ) : users.length === 0 ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <p className="text-sm">No matching users found.</p>
          </div>
        ) : (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#A77A67]/30 text-[#DCC5A3]/70 uppercase tracking-wider text-[10px]">
                <th className="pb-3 px-3">User & Email</th>
                <th className="pb-3 px-3">Role</th>
                <th className="pb-3 px-3">Status</th>
                <th className="pb-3 px-3">Verified</th>
                <th className="pb-3 px-3">Joined</th>
                <th className="pb-3 px-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#A77A67]/20">
              {users.map((u) => {
                const isSuspended = u.status === 'suspended';
                const isDeleted = u.status === 'deleted';
                const roleBadgeVariant = u.role === 'super_admin' ? 'gold' : u.role === 'security_officer' ? 'forest' : 'rosewood';
                const statusVariant = isDeleted || isSuspended ? 'danger' : u.status === 'deactivated' ? 'rosewood' : 'forest';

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
                      <Badge variant={statusVariant} className="text-[10px]">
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
                      <div className="flex items-center justify-end gap-1.5 flex-wrap">
                        <Button
                          variant="outline"
                          size="sm"
                          className="border-white/15 text-[#DCC5A3] hover:bg-white/10 text-[11px] px-2 py-1"
                          onClick={() => openDetails(u.id)}
                          title="Inspect Activity"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          className="border-white/20 text-[#F4EAD8] hover:bg-white/10 text-[11px] px-2 py-1"
                          onClick={() => {
                            setRoleModalUser(u);
                            setNewRole(u.role || 'individual');
                            setRoleReason('Admin role revision');
                          }}
                        >
                          Role
                        </Button>
                        {isDeleted ? (
                          <Button
                            variant="outline"
                            size="sm"
                            className="border-[#E9C68A]/50 text-[#E9C68A] hover:bg-[#E9C68A]/10 text-[11px] px-2 py-1"
                            onClick={() => openActionModal('restore', u)}
                          >
                            <RotateCcw className="w-3 h-3 mr-1" />
                            Restore
                          </Button>
                        ) : isSuspended ? (
                          <Button
                            variant="outline"
                            size="sm"
                            className="border-[#E9C68A]/50 text-[#E9C68A] hover:bg-[#E9C68A]/10 text-[11px] px-2 py-1"
                            onClick={() => openActionModal('unsuspend', u)}
                          >
                            Unsuspend
                          </Button>
                        ) : (
                          <Button
                            variant="danger"
                            size="sm"
                            className="text-[11px] px-2 py-1"
                            onClick={() => openActionModal('suspend', u)}
                          >
                            <Ban className="w-3 h-3 mr-1" />
                            Suspend
                          </Button>
                        )}
                        {!isDeleted && (
                          <Button
                            variant="outline"
                            size="sm"
                            className="border-red-400/40 text-red-300 hover:bg-red-900/30 text-[11px] px-2 py-1"
                            onClick={() => openActionModal('delete', u)}
                            title="Recoverable Delete"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </Button>
                        )}
                        <Button
                          variant="danger"
                          size="sm"
                          className="text-[11px] px-2 py-1"
                          onClick={() => openActionModal('permanent_delete', u)}
                          title="Permanent Delete"
                        >
                          Purge
                        </Button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}

        {totalPages > 1 && (
          <div className="flex items-center justify-between pt-4 mt-4 border-t border-[#A77A67]/20 text-xs text-[#DCC5A3]">
            <span>
              Page {page} of {totalPages}
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="w-4 h-4" />
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              >
                <ChevronRight className="w-4 h-4" />
              </Button>
            </div>
          </div>
        )}
      </div>

      {/* User Details Modal */}
      {(detailsLoading || detailsUser) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-2xl max-h-[85vh] overflow-y-auto rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/50 p-6 shadow-2xl space-y-4 text-left">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-3">
              <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">User Account & Activity</h3>
              <button
                onClick={() => {
                  setDetailsUser(null);
                  setDetailsLoading(false);
                }}
                className="text-[#DCC5A3]/60 hover:text-[#F4EAD8]"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            {detailsLoading ? (
              <div className="py-10 text-center text-[#DCC5A3]/70">Loading account activity...</div>
            ) : detailsUser ? (
              <div className="space-y-4 text-xs">
                <div className="grid grid-cols-2 gap-3 p-4 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/25">
                  <div>
                    <p className="text-[#DCC5A3]/60">Full Name</p>
                    <p className="font-bold text-[#F4EAD8]">
                      {detailsUser.first_name} {detailsUser.last_name}
                    </p>
                  </div>
                  <div>
                    <p className="text-[#DCC5A3]/60">Email</p>
                    <p className="font-mono text-[#E9C68A]">{detailsUser.email}</p>
                  </div>
                  <div>
                    <p className="text-[#DCC5A3]/60">Role / Status</p>
                    <p className="text-[#F4EAD8]">
                      {detailsUser.role.toUpperCase()} • {detailsUser.status.toUpperCase()}
                    </p>
                  </div>
                  <div>
                    <p className="text-[#DCC5A3]/60">Token Version</p>
                    <p className="font-mono text-[#F4EAD8]">v{detailsUser.token_version}</p>
                  </div>
                </div>

                <div>
                  <h4 className="font-semibold text-[#E9C68A] uppercase tracking-wider text-[10px] mb-2">
                    Record Counts
                  </h4>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                    {Object.entries(detailsUser.activity_counts).map(([k, v]) => (
                      <div key={k} className="rounded-xl bg-[#24151D]/50 border border-[#A77A67]/20 p-2.5 text-center">
                        <p className="text-lg font-serif font-bold text-[#F4EAD8]">{v}</p>
                        <p className="text-[10px] text-[#DCC5A3]/70 uppercase">{k.replace(/_/g, ' ')}</p>
                      </div>
                    ))}
                  </div>
                </div>

                <div>
                  <h4 className="font-semibold text-[#E9C68A] uppercase tracking-wider text-[10px] mb-2">
                    Recent Audit Events
                  </h4>
                  {detailsUser.recent_audit_events.length === 0 ? (
                    <p className="text-[#DCC5A3]/60 italic">No audit events recorded for this user.</p>
                  ) : (
                    <div className="space-y-2 max-h-52 overflow-y-auto pr-1">
                      {detailsUser.recent_audit_events.map((ev) => (
                        <div key={ev.id} className="p-2.5 rounded-xl bg-[#24151D]/60 border border-[#A77A67]/20">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-mono font-bold text-[#E9C68A]">
                              {ev.action} ({ev.outcome})
                            </span>
                            <span className="text-[10px] text-[#DCC5A3]/60 font-mono">
                              {ev.created_at ? new Date(ev.created_at).toLocaleString() : ''}
                            </span>
                          </div>
                          {ev.reason && <p className="text-[#DCC5A3]/80 mt-0.5">{ev.reason}</p>}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}

      {/* Action Confirmation Modal */}
      {actionModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-md rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/50 p-6 shadow-2xl space-y-4 text-left">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-3">
              <h3 className="text-lg font-serif font-bold text-[#F4EAD8] flex items-center gap-2">
                {actionModal.mode === 'permanent_delete' && (
                  <AlertTriangle className="w-5 h-5 text-red-400" />
                )}
                <span className="capitalize">{actionModal.mode.replace('_', ' ')} User</span>
              </h3>
              <button onClick={() => setActionModal(null)} className="text-[#DCC5A3]/60 hover:text-[#F4EAD8]">
                <X className="w-5 h-5" />
              </button>
            </div>

            <p className="text-xs text-[#DCC5A3]/85">
              Target account: <strong className="text-[#F4EAD8]">{actionModal.user.email}</strong>
            </p>

            {actionModal.mode === 'permanent_delete' && (
              <div className="p-3 rounded-xl bg-red-950/50 border border-red-400/40 text-xs text-red-200">
                Permanent deletion removes the user account and cascading records/files irreversibly.
                Accounts with disputes or payment records are protected and cannot be purged. Audit history is preserved permanently.
              </div>
            )}

            <form onSubmit={handleActionSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-[#DCC5A3] mb-1">
                  Mandatory Audit Reason * (min 5 chars)
                </label>
                <textarea
                  required
                  rows={3}
                  value={actionReason}
                  onChange={(e) => setActionReason(e.target.value)}
                  placeholder="Provide the justification for this administrative action..."
                  className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2 px-3 text-xs text-[#F4EAD8] focus:border-[#E9C68A] focus:outline-none"
                />
              </div>

              {(actionModal.mode === 'delete' || actionModal.mode === 'permanent_delete') &&
                actionModal.user.role === 'super_admin' && (
                  <label className="flex items-start gap-2 text-xs text-amber-200 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={confirmSuperAdmin}
                      onChange={(e) => setConfirmSuperAdmin(e.target.checked)}
                      className="mt-0.5"
                    />
                    <span>I explicitly confirm deleting another Super Admin account.</span>
                  </label>
                )}

              <div className="pt-2 flex justify-end gap-2 border-t border-white/10">
                <Button type="button" variant="outline" size="sm" onClick={() => setActionModal(null)}>
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant={actionModal.mode === 'unsuspend' || actionModal.mode === 'restore' ? 'primary' : 'danger'}
                  size="sm"
                  disabled={actionSubmitting}
                >
                  {actionSubmitting ? 'Processing...' : 'Confirm Action'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Role Modal */}
      {roleModalUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-md rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/50 p-6 shadow-2xl space-y-5 text-left">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-3">
              <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">
                Modify Role for {roleModalUser.first_name} {roleModalUser.last_name}
              </h3>
              <button onClick={() => setRoleModalUser(null)} className="text-[#DCC5A3]/60 hover:text-[#F4EAD8]">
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
                <Button type="button" variant="outline" size="sm" onClick={() => setRoleModalUser(null)}>
                  Cancel
                </Button>
                <Button type="submit" variant="primary" size="sm" disabled={roleUpdating}>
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
