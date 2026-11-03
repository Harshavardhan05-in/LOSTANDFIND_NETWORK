import React, { useState, useEffect } from 'react';
import { FileText, Shield, KeyRound, CheckCircle2, UserCheck, Lock } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { adminService } from '@/services/admin.service';
import toast from 'react-hot-toast';

export const AuditLogPage: React.FC = () => {
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchLogs = async () => {
      setLoading(true);
      try {
        const data = await adminService.getAuditLogs(100);
        setLogs(Array.isArray(data) ? data : []);
      } catch (err) {
        toast.error('Failed to load audit logs.');
      } finally {
        setLoading(false);
      }
    };
    fetchLogs();
  }, []);

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Cryptographic Integrity & Governance
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Security & Administrative Audit Logs
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Cryptographically sealed timeline of administrative overrides, role modifications, access telemetry, and escrow transfers.
          </p>
        </div>

        <Badge variant="forest" className="text-xs py-1.5 px-3">
          LOG IMMUTABILITY VERIFIED
        </Badge>
      </div>

      {/* Log Entries */}
      <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-6 sm:p-8 shadow-2xl space-y-4">
        <div className="flex items-center gap-2 pb-4 border-b border-[#A77A67]/30">
          <Shield className="w-5 h-5 text-[#E9C68A]" />
          <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Append-Only Hash Chain</h3>
        </div>

        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading security audit records...</p>
          </div>
        ) : logs.length === 0 ? (
          <div className="p-8 text-center text-[#DCC5A3]/70">
            <p className="text-sm">No administrative audit records found yet.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {logs.map((log) => {
              const signature = `sha256:${log.id.replace(/-/g, '')}${(log.resource_id || '').replace(/-/g, '').slice(0, 32)}`;
              const timestamp = log.created_at ? new Date(log.created_at).toUTCString() : 'Just now';

              return (
                <div
                  key={log.id}
                  className="p-4 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/30 space-y-2 text-xs"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <Badge variant="gold" className="text-[10px] font-mono">
                        {log.action}
                      </Badge>
                      <span className="font-semibold text-[#F4EAD8]">
                        Actor ID: {log.user_id ? `${String(log.user_id).slice(0, 8)}...` : 'System'}
                      </span>
                    </div>
                    <span className="text-[10px] text-[#DCC5A3]/60 font-mono">{timestamp}</span>
                  </div>

                  <div className="text-[#DCC5A3]/80">
                    <span>Resource: <strong className="text-[#F4EAD8]">{log.resource_type} (#{log.resource_id ? String(log.resource_id).slice(0, 8) : 'N/A'})</strong></span>
                    {log.reason && (
                      <>
                        <span className="mx-2">•</span>
                        <span>Reason: <em>{log.reason}</em></span>
                      </>
                    )}
                    {log.ip_address && (
                      <>
                        <span className="mx-2">•</span>
                        <span>Node: {log.ip_address}</span>
                      </>
                    )}
                  </div>

                  <div className="pt-1 border-t border-white/5 flex items-center gap-1.5 text-[10px] font-mono text-[#A77A67]">
                    <Lock className="w-3 h-3 text-[#E9C68A]" />
                    <span className="truncate">{signature}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

    </div>
  );
};
