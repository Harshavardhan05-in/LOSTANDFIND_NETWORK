import React, { useState, useEffect, useCallback } from 'react';
import {
  Database,
  Search,
  Trash2,
  X,
  ChevronLeft,
  ChevronRight,
  AlertTriangle,
} from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import {
  adminService,
  AdminRecordItem,
  SUPPORTED_ENTITY_TYPES,
} from '@/services/admin.service';
import toast from 'react-hot-toast';

export const RecordManagementPage: React.FC = () => {
  const [entityType, setEntityType] = useState<string>('lost_report');
  const [items, setItems] = useState<AdminRecordItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  const [deleteModal, setDeleteModal] = useState<{
    mode: 'single' | 'bulk';
    item?: AdminRecordItem;
    permanent: boolean;
    force: boolean;
  } | null>(null);
  const [reason, setReason] = useState('');
  const [bulkConfirm, setBulkConfirm] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const fetchItems = useCallback(async () => {
    setLoading(true);
    try {
      const data = await adminService.listRecords(entityType, {
        search: search.trim() || undefined,
        page,
        page_size: 20,
      });
      setItems(Array.isArray(data.items) ? data.items : []);
      setTotal(data.total ?? 0);
      setTotalPages(Math.max(1, data.total_pages ?? 1));
      setSelectedIds([]);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to load platform records.');
    } finally {
      setLoading(false);
    }
  }, [entityType, search, page]);

  useEffect(() => {
    fetchItems();
  }, [fetchItems]);

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const toggleSelectAll = () => {
    if (selectedIds.length === items.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(items.map((i) => i.id));
    }
  };

  const handleConfirmDelete = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!deleteModal) return;
    const cleanReason = reason.trim();
    if (cleanReason.length < 5) {
      toast.error('Please enter a deletion reason (at least 5 characters).');
      return;
    }
    if (deleteModal.mode === 'bulk' && !bulkConfirm) {
      toast.error('Please check the confirmation box for bulk deletion.');
      return;
    }
    setSubmitting(true);
    try {
      if (deleteModal.mode === 'single' && deleteModal.item) {
        await adminService.deleteRecord(entityType, deleteModal.item.id, {
          reason: cleanReason,
          permanent: deleteModal.permanent,
          force: deleteModal.force,
        });
        toast.success(deleteModal.permanent ? 'Record permanently purged.' : 'Record archived for recovery.');
      } else {
        const res = await adminService.bulkDeleteRecords(entityType, {
          record_ids: selectedIds,
          reason: cleanReason,
          permanent: deleteModal.permanent,
          force: deleteModal.force,
          confirm: true,
        });
        toast.success(`Bulk delete: ${res.succeeded?.length ?? 0} succeeded, ${res.failed?.length ?? 0} failed.`);
      }
      setDeleteModal(null);
      setReason('');
      setBulkConfirm(false);
      await fetchItems();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Deletion failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-8 text-left">
      <div>
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
          Unified Record Explorer
        </Badge>
        <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Platform Record Management
        </h1>
        <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
          Browse, search, and manage all 12 platform-managed record types. Protected system tables and audit history cannot be deleted.
        </p>
      </div>

      {/* Controls */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-5 shadow-2xl flex flex-col lg:flex-row gap-4 items-stretch lg:items-center">
        <select
          value={entityType}
          onChange={(e) => {
            setEntityType(e.target.value);
            setPage(1);
            setSearch('');
          }}
          className="rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2.5 px-4 text-sm font-semibold text-[#E9C68A] focus:border-[#E9C68A] focus:outline-none"
        >
          {SUPPORTED_ENTITY_TYPES.map((t) => (
            <option key={t.value} value={t.value}>
              {t.label}
            </option>
          ))}
        </select>

        <div className="relative flex-1">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-[#E9C68A]" />
          <input
            type="text"
            placeholder="Search within selected record type..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2.5 pl-11 pr-4 text-sm text-[#F4EAD8] placeholder:text-[#A77A67]/70 focus:border-[#E9C68A] focus:outline-none"
          />
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <span className="text-xs font-mono text-[#DCC5A3]/70">{total} total</span>
          {selectedIds.length > 0 && (
            <Button
              variant="danger"
              size="sm"
              className="text-xs"
              onClick={() => {
                setReason('');
                setBulkConfirm(false);
                setDeleteModal({ mode: 'bulk', permanent: false, force: false });
              }}
            >
              <Trash2 className="w-3.5 h-3.5 mr-1" />
              Bulk Delete ({selectedIds.length})
            </Button>
          )}
        </div>
      </div>

      {/* Table */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 shadow-2xl overflow-x-auto">
        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">Loading records...</div>
        ) : items.length === 0 ? (
          <div className="py-12 text-center text-[#DCC5A3]/70 space-y-2">
            <Database className="w-10 h-10 text-[#E9C68A] mx-auto opacity-60" />
            <p className="text-sm">No records found for this entity type.</p>
          </div>
        ) : (
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#A77A67]/30 text-[#DCC5A3]/70 uppercase tracking-wider text-[10px]">
                <th className="pb-3 px-2 w-8">
                  <input
                    type="checkbox"
                    checked={items.length > 0 && selectedIds.length === items.length}
                    onChange={toggleSelectAll}
                    className="w-4 h-4 accent-[#E9C68A]"
                  />
                </th>
                <th className="pb-3 px-3">Record</th>
                <th className="pb-3 px-3">Status</th>
                <th className="pb-3 px-3">Owner</th>
                <th className="pb-3 px-3">Summary</th>
                <th className="pb-3 px-3">Created</th>
                <th className="pb-3 px-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#A77A67]/20">
              {items.map((item) => (
                <tr key={item.id} className="hover:bg-[#24151D]/40 transition-colors">
                  <td className="py-3 px-2">
                    <input
                      type="checkbox"
                      checked={selectedIds.includes(item.id)}
                      onChange={() => toggleSelect(item.id)}
                      className="w-4 h-4 accent-[#E9C68A]"
                    />
                  </td>
                  <td className="py-3 px-3">
                    <p className="font-semibold text-[#F4EAD8]">{item.label}</p>
                    <p className="text-[10px] font-mono text-[#DCC5A3]/55">{item.id}</p>
                  </td>
                  <td className="py-3 px-3">
                    <Badge variant="gold" className="text-[10px] font-mono">{item.status}</Badge>
                  </td>
                  <td className="py-3 px-3 font-mono text-[11px] text-[#DCC5A3]/70">
                    {item.owner_user_id ? `${item.owner_user_id.slice(0, 8)}...` : '—'}
                  </td>
                  <td className="py-3 px-3 text-[#DCC5A3]/80 max-w-xs truncate">{item.summary}</td>
                  <td className="py-3 px-3 font-mono text-[#DCC5A3]/70">
                    {item.created_at ? new Date(item.created_at).toLocaleDateString() : 'N/A'}
                  </td>
                  <td className="py-3 px-3 text-right">
                    <Button
                      variant="outline"
                      size="sm"
                      className="border-red-400/40 text-red-300 hover:bg-red-900/30 text-[11px] px-2.5 py-1"
                      onClick={() => {
                        setReason('');
                        setDeleteModal({ mode: 'single', item, permanent: false, force: false });
                      }}
                    >
                      <Trash2 className="w-3.5 h-3.5 mr-1" />
                      Delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {totalPages > 1 && (
          <div className="flex items-center justify-between pt-4 mt-4 border-t border-[#A77A67]/20 text-xs text-[#DCC5A3]">
            <span>Page {page} of {totalPages}</span>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
                <ChevronLeft className="w-4 h-4" />
              </Button>
              <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => setPage((p) => Math.min(totalPages, p + 1))}>
                <ChevronRight className="w-4 h-4" />
              </Button>
            </div>
          </div>
        )}
      </div>

      {/* Delete Modal */}
      {deleteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-md rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/50 p-6 shadow-2xl space-y-4 text-left text-xs">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-3">
              <h3 className="text-lg font-serif font-bold text-[#F4EAD8] flex items-center gap-2">
                {deleteModal.permanent && <AlertTriangle className="w-5 h-5 text-red-400" />}
                <span>
                  {deleteModal.mode === 'bulk'
                    ? `Bulk Delete ${selectedIds.length} Records`
                    : `Delete ${entityType}`}
                </span>
              </h3>
              <button onClick={() => setDeleteModal(null)} className="text-[#DCC5A3]/60 hover:text-[#F4EAD8]">
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={handleConfirmDelete} className="space-y-4">
              <div>
                <label className="block font-semibold text-[#DCC5A3] mb-1">
                  Mandatory Audit Reason * (min 5 chars)
                </label>
                <textarea
                  required
                  rows={3}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2 px-3 text-xs text-[#F4EAD8] focus:border-[#E9C68A] focus:outline-none"
                />
              </div>

              {(entityType === 'lost_report' || entityType === 'found_report' || entityType === 'claim') && (
                <label className="flex items-center gap-2 text-[#DCC5A3] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={deleteModal.force}
                    onChange={(e) => setDeleteModal({ ...deleteModal, force: e.target.checked })}
                  />
                  <span>Override active claim/appeal safety lock</span>
                </label>
              )}

              <label className="flex items-center gap-2 text-red-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={deleteModal.permanent}
                  onChange={(e) => setDeleteModal({ ...deleteModal, permanent: e.target.checked })}
                />
                <span>Permanent deletion (irreversible; cleans up storage files)</span>
              </label>

              {deleteModal.mode === 'bulk' && (
                <label className="flex items-start gap-2 text-amber-200 cursor-pointer pt-1 border-t border-white/10">
                  <input
                    type="checkbox"
                    checked={bulkConfirm}
                    onChange={(e) => setBulkConfirm(e.target.checked)}
                    className="mt-0.5"
                  />
                  <span>I explicitly confirm deleting {selectedIds.length} selected records.</span>
                </label>
              )}

              <div className="pt-2 flex justify-end gap-2 border-t border-white/10">
                <Button type="button" variant="outline" size="sm" onClick={() => setDeleteModal(null)}>
                  Cancel
                </Button>
                <Button type="submit" variant="danger" size="sm" disabled={submitting}>
                  {submitting ? 'Deleting...' : 'Confirm Delete'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
