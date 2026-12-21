import React, { useState, useEffect } from 'react';
import { Bell, Check, Sparkles, ShieldCheck, MapPin, Gift, Clock, Trash2, CheckCircle2 } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Link } from 'react-router-dom';
import { notificationService } from '@/services/notification.service';
import toast from 'react-hot-toast';

export const NotificationsPage: React.FC = () => {
  const [notifications, setNotifications] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchNotifs = async () => {
    setLoading(true);
    try {
      const data = await notificationService.list();
      const items = data.items || (Array.isArray(data) ? data : []);
      setNotifications(items);
    } catch (err: any) {
      setNotifications([]);
      toast.error(err.response?.data?.message || err.response?.data?.detail || 'Failed to load notifications.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNotifs();
  }, []);

  const handleMarkRead = async (id: string) => {
    try {
      await notificationService.markRead(id);
      setNotifications(notifications.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
      toast.success('Marked as read.');
    } catch (err) {
      toast.error('Failed to update notification.');
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await notificationService.markAllRead();
      setNotifications(notifications.map((n) => ({ ...n, is_read: true })));
      toast.success('All notifications marked as read.');
    } catch (err) {
      toast.error('Failed to mark all as read.');
    }
  };

  return (
    <div className="space-y-8 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Activity & System Signals
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Notifications & Signals
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Real-time telemetry on candidate cross-matches, officer decisions, and escrow settlements.
          </p>
        </div>

        {notifications.some((n) => !n.is_read) && (
          <Button 
            variant="outline" 
            size="sm" 
            className="border-white/30 text-[#F4EAD8] hover:bg-white/10 text-xs"
            onClick={handleMarkAllRead}
          >
            <Check className="w-3.5 h-3.5 mr-1" />
            <span>Mark All as Read</span>
          </Button>
        )}
      </div>

      {loading ? (
        <div className="py-16 text-center text-[#DCC5A3]/70">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
          <p className="mt-3 text-sm">Checking notification pipeline...</p>
        </div>
      ) : notifications.length === 0 ? (
        <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-4 shadow-2xl">
          <Bell className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
          <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">No New Notifications</h3>
          <p className="text-xs text-[#DCC5A3]/80 max-w-md mx-auto">
            You're all caught up! Real-time signals on candidate matches, officer approvals, and handover tokens will be delivered here.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {notifications.map((n, idx) => {
            const surfaceClass = n.type === 'match_found'
              ? 'bg-[#512638] border-[#A77A67]/50'
              : n.type === 'claim_updated'
              ? 'bg-[#29443B] border-[#E9C68A]/40'
              : 'bg-[#302333] border-[#9C5263]/50';

            return (
              <div
                key={n.id}
                className={`rounded-3xl border-2 p-5 sm:p-6 shadow-2xl flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 transition-all ${
                  !n.is_read ? `${surfaceClass} border-l-4 border-l-[#E9C68A]` : `${surfaceClass} opacity-80`
                }`}
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    {!n.is_read && (
                      <span className="w-2 h-2 rounded-full bg-[#E9C68A] inline-block" />
                    )}
                    <h4 className="font-serif font-bold text-base text-[#F4EAD8]">{n.title}</h4>
                    <span className="text-[10px] text-[#DCC5A3]/50 font-mono ml-2">
                      {n.created_at ? new Date(n.created_at).toLocaleString() : 'Recent'}
                    </span>
                  </div>
                  <p className="text-xs text-[#DCC5A3]/80 leading-relaxed max-w-2xl">
                    {n.message}
                  </p>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {!n.is_read && (
                    <Button 
                      variant="outline" 
                      size="sm" 
                      className="border-white/20 text-[#DCC5A3] hover:bg-white/10 text-xs py-1"
                      onClick={() => handleMarkRead(n.id)}
                    >
                      <Check className="w-3.5 h-3.5 mr-1" />
                      <span>Read</span>
                    </Button>
                  )}
                  {n.reference_type === 'match' && (
                    <Link to="/dashboard/matches">
                      <Button variant="primary" size="sm" className="font-bold text-xs py-1">
                        View Match
                      </Button>
                    </Link>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

    </div>
  );
};
