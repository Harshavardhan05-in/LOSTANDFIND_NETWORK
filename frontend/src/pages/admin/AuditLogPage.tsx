import React, { useState, useEffect, useCallback } from 'react';
import {
  Shield,
  Lock,
  Search,
  Download,
  CheckCircle2,
  AlertTriangle,
  Eye,
  X,
  ChevronLeft,
  ChevronRight,
  ShieldCheck,
} from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import {
  adminService,
  AuditLogEntry,
  AuditSummary,
  AuditVerifyResult,
} from '@/services/admin.service';
import toast from 'react-hot-toast';

export const AuditLogPage: React.FC = () => {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [summary, setSummary] = useState<AuditSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [actionFilter, setActionFilter] = useState('all');
  const [entityFilter, setEntityFilter] = useState('all');
  const [outcomeFilter, setOutcomeFilter] = useState('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [total, setTotal] = useState(0);

  const [verifying, setVerifying] = useState(false);
  const [verifyResult, setVerifyResult] = useState<AuditVerifyResult | null>(null);
  const [exporting, setExporting] = useState(false);
  const [selectedLog, setSelectedLog] = useState<AuditLogEntry | null>(null);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const [pageData, summaryData] = await Promise.all([
        adminService.searchAuditLogs({
          search: search.trim() || undefined,
          action: actionFilter !== 'all' ? actionFilter : undefined,
          entity_type: entityFilter !== 'all' ? entityFilter : undefined,
          outcome: outcomeFilter !== 'all' ? outcomeFilter : undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          page,
          page_size: 25,
        }),
        adminService.getAuditSummary(),
      ]);
      setLogs(Array.isArray(pageData.items) ? pageData.items : []);
      setTotal(pageData.total ?? 0);
      setTotalPages(Math.max(1, pageData.total_pages ?? 1));
      setSummary(summaryData);
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to load audit history.');
    } finally {
      setLoading(false);
    }
  }, [search, actionFilter, entityFilter, outcomeFilter, dateFrom, dateTo, page]);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleVerify = async () => {
    setVerifying(true);
    try {
      const result = await adminService.verifyAuditLogs();
      setVerifyResult(result);
      if (result.valid) {
        toast.success(`Hash chain verified (${result.verified_entries} of ${result.checked_entries} chained entries intact).`);
      } else {
        toast.error(`Hash chain integrity issue detected at ${result.broken_at_id}!`);
      }
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to verify hash chain.');
    } finally {
      setVerifying(false);
    }
  };

  const handleExportCsv = async () => {
    setExporting(true);
    try {
      const csv = await adminService.exportAuditLogsCsv({
        search: search.trim() || undefined,
        action: actionFilter !== 'all' ? actionFilter : undefined,
        entity_type: entityFilter !== 'all' ? entityFilter : undefined,
        outcome: outcomeFilter !== 'all' ? outcomeFilter : undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        limit: 1000,
      });
      const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `findnest-audit-logs-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      toast.success('Audit history exported as CSV.');
    } catch (err: any) {
      toast.error('Failed to export audit logs.');
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="space-y-8 text-left">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Cryptographic Integrity & Governance
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Super Admin Activity History
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Append-only, SHA-256 hash-chained record of all administrative actions, deletions, suspensions, and failures.
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <Button
            variant="outline"
            size="sm"
            className="border-[#E9C68A]/50 text-[#E9C68A] hover:bg-[#512638] text-xs"
            onClick={handleVerify}
            disabled={verifying}
          >
            <ShieldCheck className="w-4 h-4 mr-1.5" />
            {verifying ? 'Verifying...' : 'Verify Hash Chain'}
          </Button>
          <Button
            variant="primary"
            size="sm"
            className="text-xs font-bold"
            onClick={handleExportCsv}
            disabled={exporting}
          >
            <Download className="w-4 h-4 mr-1.5" />
            {exporting ? 'Exporting...' : 'Export CSV'}
          </Button>
        </div>
      </div>

      {/* Integrity Banner */}
      {verifyResult && (
        <div
          className={`rounded-2xl p-4 border text-xs flex items-center gap-3 ${
            verifyResult.valid
              ? 'bg-[#29443B]/80 border-[#E9C68A]/50 text-[#F4EAD8]'
              : 'bg-red-950/70 border-red-400/60 text-red-100'
          }`}
        >
          {verifyResult.valid ? (
            <CheckCircle2 className="w-5 h-5 text-[#E9C68A] shrink-0" />
          ) : (
            <AlertTriangle className="w-5 h-5 text-red-300 shrink-0" />
          )}
          <div>
            <p className="font-bold">
              {verifyResult.valid
                ? `Hash chain intact — ${verifyResult.verified_entries}/${verifyResult.checked_entries} chained entry/entries verified.`
                : `Hash chain mismatch detected at entry ${verifyResult.broken_at_id}.`}
            </p>
            {verifyResult.reason && (
              <p className="text-[11px] opacity-80 mt-0.5">{verifyResult.reason}</p>
            )}
          </div>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        {[
          { label: 'Total Actions', value: summary?.total_actions ?? 0, bg: 'bg-[#512638]' },
          { label: 'Deleted Users', value: summary?.total_deleted_users ?? 0, bg: 'bg-[#351C2B]' },
          { label: 'Deleted Records', value: summary?.total_deleted_records ?? 0, bg: 'bg-[#302333]' },
          { label: 'Suspended Users', value: summary?.total_suspended_users ?? 0, bg: 'bg-[#512638]' },
          { label: 'Failed Actions', value: summary?.total_failed_actions ?? 0, bg: 'bg-[#351C2B]' },
          { label: 'Recoverable', value: summary?.recoverable_deleted_records ?? 0, bg: 'bg-[#29443B]' },
        ].map((kpi) => (
          <div
            key={kpi.label}
            className={`rounded-2xl ${kpi.bg} border border-[#A77A67]/40 p-4 shadow-lg`}
          >
            <p className="text-[10px] uppercase tracking-wider text-[#DCC5A3]/75">{kpi.label}</p>
            <p className="text-2xl font-serif font-black text-[#E9C68A] mt-1">{kpi.value}</p>
          </div>
        ))}
      </div>

      {/* Filters */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-5 shadow-2xl space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 text-xs">
          <div className="relative lg:col-span-2">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#E9C68A]" />
            <input
              type="text"
              placeholder="Search record ID, actor, reason, request ID..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-xl border border-[#A77A67]/40 bg-[#24151D] py-2 pl-10 pr-3 text-[#F4EAD8] placeholder:text-[#A77A67]/70 focus:border-[#E9C68A] focus:outline-none"
            />
          </div>

          <select
            value={actionFilter}
            onChange={(e) => {
              setActionFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-xl border border-[#A77A67]/40 bg-[#24151D] py-2 px-3 text-[#F4EAD8] focus:border-[#E9C68A] focus:outline-none"
          >
            <option value="all">All Actions</option>
            {['CREATE', 'UPDATE', 'SUSPEND', 'UNSUSPEND', 'DELETE', 'PERMANENT_DELETE', 'RESTORE'].map((a) => (
              <option key={a} value={a}>{a}</option>
            ))}
          </select>

          <select
            value={entityFilter}
            onChange={(e) => {
              setEntityFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-xl border border-[#A77A67]/40 bg-[#24151D] py-2 px-3 text-[#F4EAD8] focus:border-[#E9C68A] focus:outline-none"
          >
            <option value="all">All Entities</option>
            {[
              'user', 'lost_report', 'found_report', 'claim', 'verification_question',
              'verification_answer', 'claim_appeal', 'dispute', 'claim_evidence',
              'report_photograph', 'notification', 'support_ticket', 'organization',
            ].map((et) => (
              <option key={et} value={et}>{et}</option>
            ))}
          </select>

          <select
            value={outcomeFilter}
            onChange={(e) => {
              setOutcomeFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-xl border border-[#A77A67]/40 bg-[#24151D] py-2 px-3 text-[#F4EAD8] focus:border-[#E9C68A] focus:outline-none"
          >
            <option value="all">All Outcomes</option>
            <option value="SUCCESS">SUCCESS</option>
            <option value="FAILURE">FAILURE</option>
          </select>

          <div className="flex gap-2">
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setPage(1);
              }}
              className="w-1/2 rounded-xl border border-[#A77A67]/40 bg-[#24151D] py-2 px-2 text-[#F4EAD8] focus:border-[#E9C68A] focus:outline-none"
              aria-label="Date from"
            />
            <input
              type="date"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setPage(1);
              }}
              className="w-1/2 rounded-xl border border-[#A77A67]/40 bg-[#24151D] py-2 px-2 text-[#F4EAD8] focus:border-[#E9C68A] focus:outline-none"
              aria-label="Date to"
            />
          </div>
        </div>
      </div>

      {/* Log Entries */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-4">
        <div className="flex items-center justify-between pb-4 border-b border-[#A77A67]/30">
          <div className="flex items-center gap-2">
            <Shield className="w-5 h-5 text-[#E9C68A]" />
            <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Append-Only Hash Chain</h3>
          </div>
          <span className="text-xs font-mono text-[#DCC5A3]/70">{total} entries</span>
        </div>

        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading security audit records...</p>
          </div>
        ) : logs.length === 0 ? (
          <div className="p-8 text-center text-[#DCC5A3]/70">
            <p className="text-sm">No administrative audit records match your filters.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {logs.map((log) => {
              const timestamp = log.created_at ? new Date(log.created_at).toUTCString() : 'Unknown';
              const actorLabel = log.actor_email || log.actor_name || (log.user_id ? `${String(log.user_id).slice(0, 8)}...` : 'System');
              const isFailure = (log.outcome || 'SUCCESS').toUpperCase() === 'FAILURE';

              return (
                <div
                  key={log.id}
                  className={`p-4 rounded-2xl border space-y-2 text-xs ${
                    isFailure
                      ? 'bg-red-950/30 border-red-400/40'
                      : 'bg-[#24151D]/60 border-[#A77A67]/30'
                  }`}
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge variant={isFailure ? 'danger' : 'forest'} className="text-[10px] font-mono">
                        {log.outcome || 'SUCCESS'}
                      </Badge>
                      <Badge variant="gold" className="text-[10px] font-mono">
                        {log.action}
                      </Badge>
                      <span className="font-semibold text-[#F4EAD8]">{actorLabel}</span>
                      {log.actor_role && (
                        <span className="text-[10px] text-[#DCC5A3]/60 font-mono">({log.actor_role})</span>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] text-[#DCC5A3]/60 font-mono">{timestamp}</span>
                      <Button
                        variant="outline"
                        size="sm"
                        className="border-white/15 text-[#E9C68A] px-2 py-1 text-[10px]"
                        onClick={() => setSelectedLog(log)}
                      >
                        <Eye className="w-3 h-3 mr-1" />
                        Details
                      </Button>
                    </div>
                  </div>

                  <div className="text-[#DCC5A3]/80 flex flex-wrap items-center gap-x-2 gap-y-1">
                    <span>
                      Entity: <strong className="text-[#F4EAD8]">{log.resource_type}</strong>
                      {log.entity_label ? ` — ${log.entity_label}` : ''}
                      {log.resource_id ? ` (#${String(log.resource_id).slice(0, 8)})` : ''}
                    </span>
                    {log.reason && (
                      <>
                        <span>•</span>
                        <span>Reason: <em>{log.reason}</em></span>
                      </>
                    )}
                    {log.request_id && (
                      <>
                        <span>•</span>
                        <span className="font-mono text-[10px]">req:{log.request_id.slice(0, 12)}</span>
                      </>
                    )}
                  </div>

                  <div className="pt-1 border-t border-white/5 flex items-center gap-1.5 text-[10px] font-mono text-[#A77A67]">
                    <Lock className="w-3 h-3 text-[#E9C68A] shrink-0" />
                    <span className="truncate">
                      {log.entry_hash ? `sha256:${log.entry_hash}` : 'Legacy entry (no hash chain link)'}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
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

      {/* Audit Detail Modal */}
      {selectedLog && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#12080D]/80 backdrop-blur-xs">
          <div className="relative w-full max-w-2xl max-h-[85vh] overflow-y-auto rounded-3xl bg-[#351C2B] border-2 border-[#E9C68A]/50 p-6 shadow-2xl space-y-4 text-left text-xs">
            <div className="flex items-center justify-between border-b border-[#A77A67]/30 pb-3">
              <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Audit Entry Detail</h3>
              <button onClick={() => setSelectedLog(null)} className="text-[#DCC5A3]/60 hover:text-[#F4EAD8]">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-4 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/25">
              <div><span className="text-[#DCC5A3]/60">Audit ID:</span> <p className="font-mono text-[#F4EAD8] break-all">{selectedLog.id}</p></div>
              <div><span className="text-[#DCC5A3]/60">Timestamp (UTC):</span> <p className="font-mono text-[#F4EAD8]">{new Date(selectedLog.created_at).toISOString()}</p></div>
              <div><span className="text-[#DCC5A3]/60">Actor:</span> <p className="text-[#F4EAD8]">{selectedLog.actor_name || 'N/A'} ({selectedLog.actor_email || selectedLog.user_id || 'System'})</p></div>
              <div><span className="text-[#DCC5A3]/60">Outcome / Action:</span> <p className="font-mono text-[#E9C68A]">{selectedLog.outcome} / {selectedLog.action}</p></div>
              <div><span className="text-[#DCC5A3]/60">Entity Type:</span> <p className="font-mono text-[#F4EAD8]">{selectedLog.resource_type}</p></div>
              <div><span className="text-[#DCC5A3]/60">Record ID:</span> <p className="font-mono text-[#F4EAD8] break-all">{selectedLog.resource_id || 'N/A'}</p></div>
              <div><span className="text-[#DCC5A3]/60">Request ID:</span> <p className="font-mono text-[#F4EAD8] break-all">{selectedLog.request_id || 'N/A'}</p></div>
              <div><span className="text-[#DCC5A3]/60">Client IP:</span> <p className="font-mono text-[#F4EAD8]">{selectedLog.ip_address || 'N/A'}</p></div>
              <div className="sm:col-span-2"><span className="text-[#DCC5A3]/60">Reason:</span> <p className="text-[#F4EAD8]">{selectedLog.reason || 'N/A'}</p></div>
              <div className="sm:col-span-2"><span className="text-[#DCC5A3]/60">Previous Hash:</span> <p className="font-mono text-[11px] text-[#A77A67] break-all">{selectedLog.prev_hash || 'GENESIS / LEGACY'}</p></div>
              <div className="sm:col-span-2"><span className="text-[#DCC5A3]/60">Entry Hash (SHA-256):</span> <p className="font-mono text-[11px] text-[#E9C68A] break-all">{selectedLog.entry_hash || 'LEGACY'}</p></div>
            </div>

            {selectedLog.old_values && (
              <div>
                <h4 className="font-semibold text-[#E9C68A] uppercase tracking-wider text-[10px] mb-1">Before Metadata</h4>
                <pre className="p-3 rounded-xl bg-[#24151D] border border-[#A77A67]/25 overflow-x-auto text-[11px] text-[#DCC5A3]">
                  {JSON.stringify(selectedLog.old_values, null, 2)}
                </pre>
              </div>
            )}
            {selectedLog.new_values && (
              <div>
                <h4 className="font-semibold text-[#E9C68A] uppercase tracking-wider text-[10px] mb-1">After Metadata</h4>
                <pre className="p-3 rounded-xl bg-[#24151D] border border-[#A77A67]/25 overflow-x-auto text-[11px] text-[#DCC5A3]">
                  {JSON.stringify(selectedLog.new_values, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
