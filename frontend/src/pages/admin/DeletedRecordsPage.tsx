import React, { useState, useEffect, useCallback } from 'react';
import {
  ArchiveRestore,
  Search,
  RotateCcw,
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
  DeletedRecordItem,
  SUPPORTED_ENTITY_TYPES,
} from '@/services/admin.service';
import toast from 'react-hot-toast';

export const DeletedRecordsPage: React.FC = () => {
  const [items, setItems] = useState<DeletedRecordItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [entityFilter, setEntityFilter] = useState('all');
  const [includeRestored, setIncludeRestored] = useState(false);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);

  const [purgeTarget, setPurgeTarget] = useState<DeletedRecordItem | null>(null);
  const [purgeReason, setPurgeReason] = useState('');
  const [confirmPermanent, setConfirmPermanent] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const fetchItems = useCallback(async () => {
    setLoading(true);
    try {
      const data = await adminService.listDeletedRecords({
        entity_type: entityFilter !== 'all' ? entityFilter : undefined,
        include_restored: includeRestored,
        search: search.trim() || undefined,
        page,
        page_size: 20,
      });
      setItems(Array.isArray(data.items) ? data.items : []);
      setTotal(data.total ?? 0);
      setTotalPages(Math.max(1, data.total_pages ?? 1));
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to load deleted records archive.');
    } finally {
      setLoading(false);
    }
  }, [entityFilter, includeRestored, search, page]);

  useEffect(() => {
    fetchItems();
  }, [fetchItems]);

  const handleRestore = async (rec: DeletedRecordItem) => {
    const reason = window.prompt(`Reason for restoring ${rec.entity_label}:`, 'Restored by Super Admin');
    if (reason === null) return;
    try {
      await adminService.restoreDeletedRecord(rec.id, reason.trim() || 'Restored by Super Admin');
      toast.success(`Restored ${rec.entity_label}.`);
      await fetchItems();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to restore record.');
    }
  };

  const handlePurgeSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!purgeTarget) return;
    if (!confirmPermanent) {
      toast.error('Please check the explicit permanent purge confirmation.');
      return;
    }
    if (purgeReason.trim().length < 5) {
      toast.error('Please provide a reason of at least 5 characters.');
      return;
    }
    setSubmitting(true);
    try {
      await adminService.purgeDeletedRecord(purgeTarget.id, purgeReason.trim(), true);
      toast.success(`Permanently purged ${purgeTarget.entity_label}.`);
      setPurgeTarget(null);
      setPurgeReason('');
      setConfirmPermanent(false);
      await fetchItems();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Permanent purge failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-8 text-left">
      <div>
        <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
          Recovery & Permanent Purge
        </Badge>
        <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
          Deleted Records Archive
        </h1>
        <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
          Restore recoverable deletions or execute explicitly confirmed permanent purges. Associated audit entries are always retained.
        </p>
      </div>

      {/* Filters */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-5 shadow-2xl flex flex-col lg:flex-row gap-4 items-stretch lg:items-center">
        <select
          value={entityFilter}
          onChange={(e) => {
            setEntityFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2.5 px-4 text-sm text-[#E9C68A] focus:border-[#E9C68A] focus:outline-none"
        >
          <option value="all">All Entity Types</option>
          <option value="user">Users</option>
          {SUPPORTED_ENTITY_TYPES.map((t) => (
            <option key={t.value} value={t.value}>{t.label}</option>
          ))}
        </select>

        <div className="relative flex-1">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-[#E9C68A]" />
          <input
            type="text"
            placeholder="Search label, reason, or entity ID..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2.5 pl-11 pr-4 text-sm text-[#F4EAD8] placeholder:text-[#A77A67]/70 focus:border-[#E9C68A] focus:outline-none"
          />
        </div>

        <label className="flex items-center gap-2 text-xs text-[#DCC5A3] cursor-pointer shrink-0">
          <input
            type="checkbox"
            checked={includeRestored}
            onChange={(e) => {
              setIncludeRestored(e.target.checked);
              setPage(1);
            }}
          />
          <span>Show Restored History</span>
        </label>

        <span className="text-xs font-mono text-[#DCC5A3]/70 shrink-0">{total} items</span>
      </div>

      {/* List */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 shadow-2xl space-y-3">
        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">Loading archive...</div>
        ) : items.length === 0 ? (
          <div className="py-12 text-center text-[#DCC5A3]/70 space-y-2">
            <ArchiveRestore className="w-10 h-10 text-[#E9C68A] mx-auto opacity-60" />
            <p className="text-sm">No deleted records match the current filter.</p>
          </div>
        ) : (
          items.map((rec) => (
            <div
              key={rec.id}
              className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 flex flex-col lg:flex-row lg:items-center justify-between gap-4 text-xs"
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <Badge variant="gold" className="text-[10px] font-mono">{rec.entity_type}</Badge>
                  <Badge variant={rec.is_restored ? 'forest' : 'danger'} className="text-[10px]">
                    {rec.is_restored ? 'RESTORED' : rec.storage_mode.toUpperCase()}
                  </Badge>
                  {rec.has_file && <Badge variant="rosewood" className="text-[10px]">FILE RETAINED</Badge>}
                </div>
                <p className="text-sm font-serif font-bold text-[#F4EAD8]">{rec.entity_label}</p>
                <p className="text-[#DCC5A3]/80">
                  Reason: <em>{rec.reason}</em> • Deleted by {rec.deleted_by_email || 'Super Admin'} on{' '}
                  {rec.deleted_at ? new Date(rec.deleted_at).toLocaleString() : 'N/A'}
                </p>
                {rec.is_restored && (
                  <p className="text-emerald-300/80 text-[11px]">
                    Restored by {rec.restored_by_email || 'Super Admin'} on{' '}
                    {rec.restored_at ? new Date(rec.restored_at).toLocaleString() : 'N/A'}
                  </p>
                )}
              </div>

              <div className="flex items-center gap-2 shrink-0">
                {!rec.is_restored && (
                  <Button
                    variant="outline"
                    size="sm"
                    className="border-[#E9C68A]/50 text-[#E9C68A] hover:bg-[#E9C68A]/10 text-xs"
                    onClick={() => handleRestore(rec)}
                  >
                    <RotateCcw className="w-3.5 h-3.5 mr-1" />
                    Restore
                  </Button>
                )}
                <Button
                  variant="danger"
                  size="sm"
                  className="text-xs"
                  onClick={() => {
                    setPurgeTarget(rec);
                    setPurgeReason('');
                    setConfirmPermanent(false);
                  }}
                >
                  <Trash2 className="w-3.5 h-3.5 mr-1" />
                  Permanent Purge
                </Button>
              </div>
            </div>
          ))
        )}

        {totalPages > 1 && (
          <div className="flex items-center justify-between pt-4 border-t border-[#A77A67]/20 text-xs text-[#DCC5A3]">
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

      {/* Permanent Purge Modal */}
      {purgeTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-md rounded-3xl bg-[#351C2B] border-2 border-red-400/60 p-6 shadow-2xl space-y-4 text-left text-xs">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-3">
              <h3 className="text-lg font-serif font-bold text-[#F4EAD8] flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-red-400" />
                <span>Permanent Purge</span>
              </h3>
              <button onClick={() => setPurgeTarget(null)} className="text-[#DCC5A3]/60 hover:text-[#F4EAD8]">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="p-3 rounded-xl bg-red-950/50 border border-red-400/40 text-red-200">
              Permanently purging <strong>{purgeTarget.entity_label}</strong> deletes the recovery snapshot and any retained storage files irreversibly.
            </div>

            <form onSubmit={handlePurgeSubmit} className="space-y-4">
              <div>
                <label className="block font-semibold text-[#DCC5A3] mb-1">
                  Mandatory Audit Reason * (min 5 chars)
                </label>
                <textarea
                  required
                  rows={3}
                  value={purgeReason}
                  onChange={(e) => setPurgeReason(e.target.value)}
                  className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2 px-3 text-xs text-[#F4EAD8] focus:border-[#E9C68A] focus:outline-none"
                />
              </div>

              <label className="flex items-start gap-2 text-amber-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={confirmPermanent}
                  onChange={(e) => setConfirmPermanent(e.target.checked)}
                  className="mt-0.5"
                />
                <span>I confirm this action is permanent and cannot be undone.</span>
              </label>

              <div className="pt-2 flex justify-end gap-2 border-t border-white/10">
                <Button type="button" variant="outline" size="sm" onClick={() => setPurgeTarget(null)}>
                  Cancel
                </Button>
                <Button type="submit" variant="danger" size="sm" disabled={submitting}>
                  {submitting ? 'Purging...' : 'Purge Permanently'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
