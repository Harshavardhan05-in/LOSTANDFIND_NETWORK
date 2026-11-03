import React, { useState } from 'react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { Textarea } from '@/components/ui/Textarea';
import { Select } from '@/components/ui/Select';
import { api } from '@/services/api';
import { 
  Mail, 
  Phone, 
  MapPin, 
  Clock, 
  CheckCircle2, 
  HelpCircle, 
  ShieldAlert, 
  Send 
} from 'lucide-react';

export const ContactPage: React.FC = () => {
  const [formData, setFormData] = useState({
    name: '',
    email: '',
    phone: '',
    subject: '',
    category: 'general_inquiry',
    description: '',
  });
  const [submitted, setSubmitted] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await api.post('/support/tickets', formData);
      setSubmitted(res.data.ticket_number || 'FN-TKT-SUCCESS');
    } catch (err: any) {
      setError(err.response?.data?.message || err.response?.data?.detail || 'Failed to submit ticket. Please check your connection and try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#24151D] text-[#DCC5A3] py-16 px-4 sm:px-6 lg:px-8">
      <div className="max-w-6xl mx-auto space-y-16">
        
        {/* Header */}
        <div className="text-center max-w-3xl mx-auto space-y-4">
          <Badge variant="gold" className="px-4 py-1.5 text-xs uppercase tracking-widest font-semibold border border-[#E9C68A]/40">
            Support & Concierge
          </Badge>
          <h1 className="text-4xl sm:text-5xl font-serif font-black text-[#F4EAD8] tracking-tight">
            How can our recovery team assist you?
          </h1>
          <p className="text-base text-[#DCC5A3]/80 leading-relaxed font-sans">
            Need urgent assistance with an item handover, dispute resolution, or organizational onboarding? Our concierge desk operates 24/7.
          </p>
        </div>

        {/* 2-Column Layout: Contact Cards + Form */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10">
          
          {/* Left Column: Contact Channels & SLAs */}
          <div className="lg:col-span-5 space-y-6">
            
            <div className="rounded-3xl bg-[#512638] border-2 border-[#A77A67]/40 p-8 shadow-2xl space-y-6">
              <h3 className="text-xl font-serif font-bold text-[#F4EAD8]">Direct Contact Points</h3>
              
              <div className="space-y-4 text-sm">
                <div className="flex items-start gap-4">
                  <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A] shrink-0">
                    <Mail className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-xs text-[#DCC5A3]/60 uppercase tracking-wider font-semibold">Support Desk</p>
                    <a href="mailto:support@findnest.io" className="text-[#F4EAD8] font-medium hover:text-[#E9C68A] transition-colors">
                      support@findnest.io
                    </a>
                  </div>
                </div>

                <div className="flex items-start gap-4">
                  <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A] shrink-0">
                    <Phone className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-xs text-[#DCC5A3]/60 uppercase tracking-wider font-semibold">Toll-Free Helpline</p>
                    <p className="text-[#F4EAD8] font-medium">+91 1800 425 3463 (FIND)</p>
                  </div>
                </div>

                <div className="flex items-start gap-4">
                  <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A] shrink-0">
                    <Clock className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-xs text-[#DCC5A3]/60 uppercase tracking-wider font-semibold">Response SLA</p>
                    <p className="text-[#F4EAD8] font-medium">&lt; 2 hours for urgent claim disputes</p>
                  </div>
                </div>

                <div className="flex items-start gap-4">
                  <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A] shrink-0">
                    <MapPin className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-xs text-[#DCC5A3]/60 uppercase tracking-wider font-semibold">Regional Operations Hubs</p>
                    <p className="text-xs text-[#DCC5A3]/80 leading-relaxed mt-0.5">
                      • HITEC City, Hyderabad, Telangana<br />
                      • Benz Circle, Vijayawada, Andhra Pradesh
                    </p>
                  </div>
                </div>
              </div>
            </div>

            {/* Support Notice Card */}
            <div className="rounded-2xl bg-[#302333] border border-[#9C5263]/50 p-6 shadow-xl space-y-3">
              <div className="flex items-center gap-2 text-[#E9C68A]">
                <ShieldAlert className="w-5 h-5" />
                <h4 className="font-serif font-bold text-[#F4EAD8]">Active Claim Dispute?</h4>
              </div>
              <p className="text-xs text-[#DCC5A3]/80 leading-relaxed">
                If you are disputing an active item handover in progress, please select <span className="text-[#E9C68A] font-semibold">"Dispute / Complaint"</span> and include your Claim ID in the message body for priority dispatch.
              </p>
            </div>

          </div>

          {/* Right Column: Ticket Submission Form */}
          <div className="lg:col-span-7">
            {submitted ? (
              <div className="rounded-3xl bg-[#29443B] border-2 border-[#E9C68A]/60 p-10 text-center shadow-2xl space-y-6">
                <div className="w-16 h-16 rounded-2xl bg-[#E9C68A]/20 border border-[#E9C68A]/50 text-[#E9C68A] flex items-center justify-center mx-auto text-2xl font-bold">
                  <CheckCircle2 className="w-9 h-9" />
                </div>
                <div className="space-y-2">
                  <Badge variant="gold">Ticket Confirmed</Badge>
                  <h3 className="text-2xl font-serif font-bold text-[#F4EAD8]">Inquiry Logged Successfully</h3>
                  <p className="text-sm text-[#DCC5A3]/90 max-w-md mx-auto">
                    Your inquiry has been assigned tracking ID:
                  </p>
                  <div className="inline-block py-2 px-6 rounded-xl bg-[#24151D] border border-[#E9C68A]/40 font-mono text-lg font-bold text-[#E9C68A]">
                    {submitted}
                  </div>
                </div>
                <p className="text-xs text-[#DCC5A3]/70 max-w-md mx-auto">
                  A verification confirmation has been sent to your email. Our duty officer will review your message within 2 hours.
                </p>
                <div className="pt-2">
                  <Button 
                    variant="primary" 
                    size="md" 
                    onClick={() => {
                      setSubmitted(null);
                      setFormData({
                        name: '',
                        email: '',
                        phone: '',
                        subject: '',
                        category: 'general_inquiry',
                        description: '',
                      });
                    }}
                  >
                    Submit Another Inquiry
                  </Button>
                </div>
              </div>
            ) : (
              <form 
                onSubmit={handleSubmit} 
                className="rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-8 sm:p-10 shadow-2xl space-y-6"
              >
                <div>
                  <h3 className="text-2xl font-serif font-bold text-[#F4EAD8] mb-1">Submit a Support Ticket</h3>
                  <p className="text-xs text-[#DCC5A3]/70">All fields marked with an asterisk (*) are required.</p>
                </div>

                {error && (
                  <div className="p-4 rounded-xl bg-[#FF795E]/15 border border-[#FF795E]/30 text-xs font-semibold text-[#FF795E]">
                    {error}
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                  <Input
                    label="Your Full Name *"
                    required
                    placeholder="Kamal Rao"
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  />
                  <Input
                    label="Email Address *"
                    type="email"
                    required
                    placeholder="kamal@example.com"
                    value={formData.email}
                    onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                  <Input
                    label="Contact Phone"
                    type="tel"
                    placeholder="+91 98765 43210"
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                  />
                  <Select
                    label="Inquiry Category *"
                    value={formData.category}
                    onChange={(e) => setFormData({ ...formData, category: e.target.value })}
                    options={[
                      { value: 'general_inquiry', label: 'General Inquiry' },
                      { value: 'bug_report', label: 'Technical Bug Report' },
                      { value: 'account_issue', label: 'Account / Login Issue' },
                      { value: 'payment_issue', label: 'Escrow / Reward Payment' },
                      { value: 'complaint', label: 'Dispute / Claim Complaint' },
                      { value: 'feedback', label: 'Platform Feedback' },
                    ]}
                  />
                </div>

                <Input
                  label="Subject *"
                  required
                  placeholder="e.g. Issue verifying serial number on MacBook Pro"
                  value={formData.subject}
                  onChange={(e) => setFormData({ ...formData, subject: e.target.value })}
                />

                <Textarea
                  label="Detailed Message *"
                  required
                  rows={4}
                  placeholder="Provide specific details including item identifiers, station name, or claim IDs..."
                  value={formData.description}
                  onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                />

                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  className="w-full font-bold flex items-center justify-center gap-2 shadow-lg"
                  isLoading={loading}
                >
                  <Send className="w-4 h-4" />
                  <span>Send Ticket to Concierge</span>
                </Button>
              </form>
            )}
          </div>

        </div>

      </div>
    </div>
  );
};