import React, { useState, useEffect, useCallback } from 'react';
import { FileSearch, MapPin, Calendar, CheckCircle2, Trash2, Search, X, AlertTriangle } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { adminService } from '@/services/admin.service';
import toast from 'react-hot-toast';

export const ReportManagementPage: React.FC = () => {
  const [filterType, setFilterType] = useState('all');
  const [search, setSearch] = useState('');
  const [reports, setReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  // Delete / Bulk Delete Modal
  const [deleteTarget, setDeleteTarget] = useState<{
    mode: 'single' | 'bulk';
    report?: any;
    permanent: boolean;
    force: boolean;
  } | null>(null);
  const [deleteReason, setDeleteReason] = useState('');
  const [bulkConfirm, setBulkConfirm] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const fetchReports = useCallback(async () => {
    setLoading(true);
    try {
      const data = await adminService.getReports({
        type: filterType !== 'all' ? filterType : undefined,
      });
      setReports(Array.isArray(data) ? data : []);
      setSelectedIds([]);
    } catch (err: any) {
      toast.error('Failed to load reports.');
    } finally {
      setLoading(false);
    }
  }, [filterType]);

  useEffect(() => {
    fetchReports();
  }, [fetchReports]);

  const handleUpdateStatus = async (reportId: string, newStatus: string) => {
    try {
      await adminService.updateReportStatus(reportId, newStatus, 'Super Admin moderation action');
      toast.success(`Report status updated to ${newStatus.toUpperCase()}`);
      await fetchReports();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to update report status.');
    }
  };

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const filteredReports = reports.filter((r) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      String(r.title || '').toLowerCase().includes(q) ||
      String(r.description || '').toLowerCase().includes(q) ||
      String(r.reporter || '').toLowerCase().includes(q) ||
      String(r.id || '').toLowerCase().includes(q)
    );
  });

  const handleDeleteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!deleteTarget) return;
    const reason = deleteReason.trim();
    if (reason.length < 5) {
      toast.error('Reason must be at least 5 characters.');
      return;
    }
    if (deleteTarget.mode === 'bulk' && !bulkConfirm) {
      toast.error('Please check the bulk deletion confirmation box.');
      return;
    }
    setSubmitting(true);
    try {
      if (deleteTarget.mode === 'single' && deleteTarget.report) {
        const entityType = deleteTarget.report.type === 'lost' ? 'lost_report' : 'found_report';
        await adminService.deleteRecord(entityType, deleteTarget.report.id, {
          reason,
          permanent: deleteTarget.permanent,
          force: deleteTarget.force,
        });
        toast.success(
          deleteTarget.permanent
            ? 'Report permanently deleted.'
            : 'Report moved to recoverable deletion.'
        );
      } else {
        const lostIds = filteredReports
          .filter((r) => selectedIds.includes(r.id) && r.type === 'lost')
          .map((r) => r.id);
        const foundIds = filteredReports
          .filter((r) => selectedIds.includes(r.id) && r.type !== 'lost')
          .map((r) => r.id);
        let okCount = 0;
        let failCount = 0;
        if (lostIds.length > 0) {
          const res = await adminService.bulkDeleteRecords('lost_report', {
            record_ids: lostIds,
            reason,
            permanent: deleteTarget.permanent,
            force: deleteTarget.force,
            confirm: true,
          });
          okCount += res.succeeded?.length || 0;
          failCount += res.failed?.length || 0;
        }
        if (foundIds.length > 0) {
          const res = await adminService.bulkDeleteRecords('found_report', {
            record_ids: foundIds,
            reason,
            permanent: deleteTarget.permanent,
            force: deleteTarget.force,
            confirm: true,
          });
          okCount += res.succeeded?.length || 0;
          failCount += res.failed?.length || 0;
        }
        toast.success(`Bulk action completed: ${okCount} succeeded, ${failCount} failed.`);
      }
      setDeleteTarget(null);
      setDeleteReason('');
      setBulkConfirm(false);
      await fetchReports();
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Deletion failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-8 text-left">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Corridor Moderation Grid
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Report Moderation & Registry
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Audit public listings, recoverably delete or permanently purge reports, and execute confirmed bulk moderation.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {['all', 'lost', 'found'].map((t) => (
            <button
              key={t}
              onClick={() => setFilterType(t)}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-all ${
                filterType === t
                  ? 'bg-[#E9C68A] text-[#24151D] shadow-md'
                  : 'bg-[#351C2B] text-[#DCC5A3]/80 hover:text-[#F4EAD8]'
              }`}
            >
              {t.toUpperCase()}
            </button>
          ))}
        </div>
      </div>

      {/* Search & Bulk Bar */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-5 shadow-2xl flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4">
        <div className="relative flex-1">
          <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-[#E9C68A]" />
          <input
            type="text"
            placeholder="Search by title, reporter, description, or report ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2 pl-11 pr-4 text-sm text-[#F4EAD8] placeholder:text-[#A77A67]/70 focus:border-[#E9C68A] focus:outline-none"
          />
        </div>
        {selectedIds.length > 0 && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-[#E9C68A] font-mono">{selectedIds.length} selected</span>
            <Button
              variant="danger"
              size="sm"
              className="text-xs"
              onClick={() => {
                setDeleteReason('');
                setBulkConfirm(false);
                setDeleteTarget({ mode: 'bulk', permanent: false, force: false });
              }}
            >
              <Trash2 className="w-3.5 h-3.5 mr-1" />
              Bulk Delete
            </Button>
          </div>
        )}
      </div>

      {/* Reports Card List */}
      <div className="space-y-4">
        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading reports from database...</p>
          </div>
        ) : filteredReports.length === 0 ? (
          <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-3">
            <FileSearch className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
            <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">No Reports Found</h3>
            <p className="text-xs text-[#DCC5A3]/80">There are currently no reports matching your filter.</p>
          </div>
        ) : (
          filteredReports.map((r, idx) => {
            const surfaceClass =
              idx % 3 === 0
                ? 'bg-[#512638] border-[#A77A67]/50'
                : idx % 3 === 1
                ? 'bg-[#29443B] border-[#E9C68A]/40'
                : 'bg-[#302333] border-[#9C5263]/60';
            const checked = selectedIds.includes(r.id);

            return (
              <div
                key={r.id}
                className={`rounded-3xl border-2 p-6 shadow-2xl flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6 ${surfaceClass}`}
              >
                <div className="flex items-start gap-3">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleSelect(r.id)}
                    className="mt-1.5 w-4 h-4 accent-[#E9C68A]"
                    aria-label={`Select report ${r.title}`}
                  />
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-3 flex-wrap">
                      <Badge variant={r.type === 'lost' ? 'danger' : 'forest'} className="text-[10px] font-semibold">
                        {r.type ? r.type.toUpperCase() : 'REPORT'}
                      </Badge>
                      <span className="text-xs text-[#E9C68A] font-mono">ID: {r.id.slice(0, 8)}...</span>
                      <Badge variant="gold" className="text-[10px]">
                        {r.status ? r.status.replace('_', ' ').toUpperCase() : 'ACTIVE'}
                      </Badge>
                    </div>

                    <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">{r.title}</h3>

                    <div className="flex flex-wrap items-center gap-3 text-xs text-[#DCC5A3]/75">
                      <span>Reporter: <strong>{r.reporter}</strong></span>
                      <span>•</span>
                      <span className="flex items-center gap-1">
                        <MapPin className="w-3.5 h-3.5 text-[#E9C68A]" />
                        <span>{r.district}</span>
                      </span>
                      <span>•</span>
                      <span className="flex items-center gap-1">
                        <Calendar className="w-3.5 h-3.5 text-[#E9C68A]" />
                        <span>{r.date}</span>
                      </span>
                    </div>
                    {r.description && (
                      <p className="text-xs text-[#DCC5A3]/70 pt-1 line-clamp-1">{r.description}</p>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0 flex-wrap">
                  {r.status !== 'recovered' && (
                    <Button
                      variant="primary"
                      size="sm"
                      className="font-bold text-xs"
                      onClick={() => handleUpdateStatus(r.id, 'recovered')}
                    >
                      <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                      <span>Recovered</span>
                    </Button>
                  )}
                  {r.status !== 'cancelled' && r.status !== 'closed' && (
                    <Button
                      variant="outline"
                      size="sm"
                      className="border-white/20 text-[#F4EAD8] hover:bg-white/10 text-xs"
                      onClick={() => handleUpdateStatus(r.id, 'cancelled')}
                    >
                      Close
                    </Button>
                  )}
                  <Button
                    variant="outline"
                    size="sm"
                    className="border-red-400/40 text-red-300 hover:bg-red-900/30 text-xs"
                    onClick={() => {
                      setDeleteReason('');
                      setDeleteTarget({ mode: 'single', report: r, permanent: false, force: false });
                    }}
                  >
                    <Trash2 className="w-3.5 h-3.5 mr-1" />
                    Delete
                  </Button>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Delete / Bulk Delete Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-md rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/50 p-6 shadow-2xl space-y-4 text-left">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-3">
              <h3 className="text-lg font-serif font-bold text-[#F4EAD8] flex items-center gap-2">
                {deleteTarget.permanent && <AlertTriangle className="w-5 h-5 text-red-400" />}
                <span>
                  {deleteTarget.mode === 'bulk'
                    ? `Bulk Delete ${selectedIds.length} Reports`
                    : `Delete Report`}
                </span>
              </h3>
              <button onClick={() => setDeleteTarget(null)} className="text-[#DCC5A3]/60 hover:text-[#F4EAD8]">
                <X className="w-5 h-5" />
              </button>
            </div>

            {deleteTarget.mode === 'single' && deleteTarget.report && (
              <p className="text-xs text-[#DCC5A3]/85">
                Report: <strong className="text-[#F4EAD8]">{deleteTarget.report.title}</strong>
              </p>
            )}

            <form onSubmit={handleDeleteSubmit} className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-[#DCC5A3] mb-1">
                  Mandatory Audit Reason * (min 5 chars)
                </label>
                <textarea
                  required
                  rows={3}
                  value={deleteReason}
                  onChange={(e) => setDeleteReason(e.target.value)}
                  placeholder="Enter reason for deleting these report(s)..."
                  className="w-full rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2 px-3 text-xs text-[#F4EAD8] focus:border-[#E9C68A] focus:outline-none"
                />
              </div>

              <label className="flex items-center gap-2 text-[#DCC5A3] cursor-pointer">
                <input
                  type="checkbox"
                  checked={deleteTarget.force}
                  onChange={(e) => setDeleteTarget({ ...deleteTarget, force: e.target.checked })}
                />
                <span>Override active claim/appeal safety lock (force=true)</span>
              </label>

              <label className="flex items-center gap-2 text-red-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={deleteTarget.permanent}
                  onChange={(e) => setDeleteTarget({ ...deleteTarget, permanent: e.target.checked })}
                />
                <span>Permanently purge report & files (cannot be restored)</span>
              </label>

              {deleteTarget.mode === 'bulk' && (
                <label className="flex items-start gap-2 text-amber-200 cursor-pointer pt-1 border-t border-white/10">
                  <input
                    type="checkbox"
                    checked={bulkConfirm}
                    onChange={(e) => setBulkConfirm(e.target.checked)}
                    className="mt-0.5"
                  />
                  <span>I confirm deleting all {selectedIds.length} selected report records.</span>
                </label>
              )}

              <div className="pt-2 flex justify-end gap-2 border-t border-white/10">
                <Button type="button" variant="outline" size="sm" onClick={() => setDeleteTarget(null)}>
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
