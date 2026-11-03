import React, { useState, useEffect } from 'react';
import { FileSearch, Filter, MapPin, Calendar, Eye, ShieldAlert, CheckCircle2, Trash2 } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { adminService } from '@/services/admin.service';
import toast from 'react-hot-toast';

export const ReportManagementPage: React.FC = () => {
  const [filterType, setFilterType] = useState('all');
  const [reports, setReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchReports = async () => {
    setLoading(true);
    try {
      const data = await adminService.getReports({
        type: filterType !== 'all' ? filterType : undefined,
      });
      setReports(Array.isArray(data) ? data : []);
    } catch (err: any) {
      toast.error('Failed to load reports.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReports();
  }, [filterType]);

  const handleUpdateStatus = async (reportId: string, newStatus: string) => {
    try {
      await adminService.updateReportStatus(reportId, newStatus, 'Super Admin moderation action');
      toast.success(`Report status updated to ${newStatus.toUpperCase()}`);
      await fetchReports();
    } catch (err: any) {
      toast.error('Failed to update report status.');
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
            Audit public listings, verify content policy compliance, and inspect suspect records.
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

      {/* Reports Table / Card List */}
      <div className="space-y-4">
        {loading ? (
          <div className="py-12 text-center text-[#DCC5A3]/70">
            <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
            <p className="mt-3 text-sm">Loading reports from database...</p>
          </div>
        ) : reports.length === 0 ? (
          <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-3">
            <FileSearch className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
            <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">No Reports Found</h3>
            <p className="text-xs text-[#DCC5A3]/80">
              There are currently no reports matching the selected filter.
            </p>
          </div>
        ) : (
          reports.map((r, idx) => {
            const surfaceClass = idx % 3 === 0 
              ? 'bg-[#512638] border-[#A77A67]/50' 
              : idx % 3 === 1 
              ? 'bg-[#29443B] border-[#E9C68A]/40' 
              : 'bg-[#302333] border-[#9C5263]/60';

            return (
              <div
                key={r.id}
                className={`rounded-3xl border-2 p-6 shadow-2xl flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6 ${surfaceClass}`}
              >
                <div className="space-y-1.5">
                  <div className="flex items-center gap-3">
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

                <div className="flex items-center gap-2.5 shrink-0">
                  {r.status !== 'recovered' && (
                    <Button 
                      variant="primary" 
                      size="sm" 
                      className="font-bold text-xs"
                      onClick={() => handleUpdateStatus(r.id, 'recovered')}
                    >
                      <CheckCircle2 className="w-3.5 h-3.5 mr-1" />
                      <span>Mark Recovered</span>
                    </Button>
                  )}
                  {r.status !== 'cancelled' && r.status !== 'closed' && (
                    <Button 
                      variant="outline" 
                      size="sm" 
                      className="border-white/20 text-[#F4EAD8] hover:bg-white/10 text-xs"
                      onClick={() => handleUpdateStatus(r.id, 'cancelled')}
                    >
                      <span>Close Report</span>
                    </Button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

    </div>
  );
};
