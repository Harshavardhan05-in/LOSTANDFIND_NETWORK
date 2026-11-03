import React, { useState, useEffect } from 'react';
import { MessageSquare, Lock, ShieldCheck, Send, User, CheckCheck, Clock, MapPin } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Avatar } from '@/components/ui/Avatar';
import { messageService } from '@/services/message.service';
import { useAuthStore } from '@/stores/authStore';
import toast from 'react-hot-toast';

export const MessagesPage: React.FC = () => {
  const { user } = useAuthStore();
  const [conversations, setConversations] = useState<any[]>([]);
  const [activeConversation, setActiveConversation] = useState<any | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [replyText, setReplyText] = useState('');
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);

  const fetchConversations = async () => {
    setLoading(true);
    try {
      const data = await messageService.listConversations();
      const items = data.items || (Array.isArray(data) ? data : []);
      setConversations(items);
      if (items.length > 0 && !activeConversation) {
        setActiveConversation(items[0]);
      }
    } catch (err) {
      setConversations([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchConversations();
  }, []);

  useEffect(() => {
    if (!activeConversation) return;
    const fetchMsgs = async () => {
      try {
        const data = await messageService.listMessages(activeConversation.id);
        const items = data.items || (Array.isArray(data) ? data : []);
        setMessages(items);
      } catch (err) {
        setMessages([]);
      }
    };
    fetchMsgs();
  }, [activeConversation]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!replyText.trim() || !activeConversation) return;

    setSending(true);
    try {
      const sent = await messageService.sendMessage(activeConversation.id, replyText);
      setMessages((prev) => [...prev, sent]);
      setReplyText('');
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to send message.');
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-6 text-left">
      
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <Badge variant="gold" className="text-xs uppercase tracking-wider font-semibold border border-[#E9C68A]/40 mb-1">
            Encrypted Custody Communications
          </Badge>
          <h1 className="text-3xl sm:text-4xl font-serif font-black text-[#F4EAD8] tracking-tight">
            Handover Messaging
          </h1>
          <p className="text-xs sm:text-sm text-[#DCC5A3]/80 mt-1">
            Direct, officer-supervised channels established only after initial verification approval.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs text-[#E9C68A] bg-[#351C2B] px-3.5 py-1.5 rounded-full border border-[#A77A67]/40">
          <ShieldCheck className="w-4 h-4" />
          <span>Officer Supervised Thread</span>
        </div>
      </div>

      {loading ? (
        <div className="py-16 text-center text-[#DCC5A3]/70">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-b-2 border-[#E9C68A]" />
          <p className="mt-3 text-sm">Connecting to secure messaging channels...</p>
        </div>
      ) : conversations.length === 0 ? (
        <div className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-12 text-center space-y-4 shadow-2xl">
          <MessageSquare className="w-12 h-12 text-[#E9C68A] mx-auto opacity-70" />
          <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">No Active Handover Channels</h3>
          <p className="text-xs text-[#DCC5A3]/80 max-w-md mx-auto">
            Private communications are locked by default to protect user privacy. When an ownership claim is reviewed and approved by a security officer, a supervised communication channel is created here automatically.
          </p>
        </div>
      ) : (
        /* Chat Container (Split layout) */
        <div className="grid grid-cols-1 lg:grid-cols-12 rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 shadow-2xl overflow-hidden min-h-[550px]">
          
          {/* Left Thread List (4 cols) */}
          <div className="lg:col-span-4 border-r border-[#A77A67]/30 bg-[#2E1825] p-4 space-y-3">
            <p className="text-xs font-semibold text-[#DCC5A3]/70 uppercase tracking-wider px-2">Active Channels</p>
            
            <div className="space-y-2">
              {conversations.map((c) => (
                <div
                  key={c.id}
                  onClick={() => setActiveConversation(c)}
                  className={`p-3.5 rounded-2xl cursor-pointer transition-all space-y-1.5 ${
                    activeConversation?.id === c.id
                      ? 'bg-[#512638] border-2 border-[#E9C68A]/50'
                      : 'bg-[#24151D]/60 border border-white/5 hover:bg-[#351C2B]'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-serif font-bold text-sm text-[#F4EAD8]">
                      Case #{c.claim_id ? c.claim_id.slice(0, 8) : c.id.slice(0, 8)}
                    </span>
                    <Badge variant="forest" className="text-[9px]">ACTIVE</Badge>
                  </div>
                  <p className="text-[11px] text-[#DCC5A3]/75 line-clamp-1">
                    Supervised Handover Coordination
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Right Message View (8 cols) */}
          <div className="lg:col-span-8 flex flex-col justify-between bg-[#24151D]/50">
            
            {/* Conversation Header */}
            <div className="p-4 border-b border-[#A77A67]/30 bg-[#291722] flex items-center justify-between">
              <div>
                <h4 className="font-serif font-bold text-[#F4EAD8] text-base">
                  Custody Handover Coordination
                </h4>
                <p className="text-[11px] text-[#E9C68A]">
                  Encrypted thread • Logged for handover verification
                </p>
              </div>
              <Badge variant="gold" className="text-[10px]">VERIFIED CHANNEL</Badge>
            </div>

            {/* Messages Scroll Area */}
            <div className="p-4 sm:p-6 space-y-4 flex-1 overflow-y-auto max-h-[420px]">
              {messages.length === 0 ? (
                <div className="py-12 text-center text-[#DCC5A3]/60 italic text-xs">
                  No messages yet. Send a greeting or coordinate meeting time at the safe spot desk.
                </div>
              ) : (
                messages.map((m: any, idx: number) => {
                  const isMe = m.sender_id === user?.id;

                  return (
                    <div
                      key={m.id || idx}
                      className={`flex flex-col ${isMe ? 'items-end' : 'items-start'}`}
                    >
                      <span className="text-[10px] text-[#DCC5A3]/60 mb-1 px-1">
                        {isMe ? 'You' : 'Counterparty'}
                      </span>
                      <div
                        className={`max-w-[85%] rounded-2xl p-4 text-xs shadow-md leading-relaxed ${
                          isMe
                            ? 'bg-[#E9C68A] text-[#24151D] font-medium rounded-tr-none'
                            : 'bg-[#512638] text-[#F4EAD8] border border-[#A77A67]/40 rounded-tl-none'
                        }`}
                      >
                        {m.content}
                      </div>
                      <span className="text-[9px] text-[#DCC5A3]/50 mt-1 font-mono">
                        {m.created_at ? new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'Sent'}
                      </span>
                    </div>
                  );
                })
              )}
            </div>

            {/* Message Input Box */}
            <form onSubmit={handleSend} className="p-4 border-t border-[#A77A67]/30 bg-[#291722] flex items-center gap-3">
              <input
                type="text"
                placeholder="Type coordination message regarding handover pass..."
                className="flex-1 rounded-2xl border border-[#A77A67]/40 bg-[#24151D] py-2.5 px-4 text-xs text-[#F4EAD8] placeholder:text-[#A77A67]/70 focus:border-[#E9C68A] focus:outline-none"
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
              />
              <Button type="submit" variant="primary" size="sm" disabled={sending} className="font-bold shrink-0">
                <Send className="w-3.5 h-3.5 mr-1" />
                <span>{sending ? 'Sending...' : 'Send'}</span>
              </Button>
            </form>

          </div>

        </div>
      )}

    </div>
  );
};
