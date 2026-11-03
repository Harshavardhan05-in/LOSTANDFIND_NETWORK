import React from 'react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Link } from 'react-router-dom';
import { 
  Camera, 
  BrainCircuit, 
  ShieldCheck, 
  MapPin, 
  CheckCircle2, 
  Sparkles, 
  ArrowRight, 
  Lock, 
  EyeOff, 
  Cpu, 
  Gift, 
  Compass
} from 'lucide-react';

export const HowItWorksPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-[#24151D] text-[#DCC5A3] py-16 px-4 sm:px-6 lg:px-8">
      <div className="max-w-6xl mx-auto space-y-20">
        
        {/* Header Hero */}
        <div className="text-center max-w-3xl mx-auto space-y-4">
          <Badge variant="gold" className="px-4 py-1.5 text-xs uppercase tracking-widest font-semibold border border-[#E9C68A]/40">
            Intelligent Recovery Architecture
          </Badge>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-serif font-black text-[#F4EAD8] tracking-tight leading-tight">
            How FindNest Works
          </h1>
          <p className="text-base sm:text-lg text-[#DCC5A3]/80 leading-relaxed font-sans">
            A fusion of computer vision, geospatial intelligence, and verified human authority — engineered to reconnect you with what matters in hours, not weeks.
          </p>
        </div>

        {/* 4 Coloured Stage Cards (Reference 2 Design) */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          
          {/* Step 1: Deep Burgundy Surface */}
          <div className="relative rounded-3xl bg-[#512638] border-2 border-[#A77A67]/50 p-8 sm:p-10 shadow-2xl shadow-black/50 transition-all hover:border-[#E9C68A]/60 hover:-translate-y-1">
            <div className="flex items-center justify-between mb-6">
              <span className="w-12 h-12 rounded-2xl bg-[#E9C68A]/20 border border-[#E9C68A]/40 text-[#E9C68A] font-serif font-bold text-xl flex items-center justify-center shadow-inner">
                01
              </span>
              <Badge variant="gold" className="text-xs">Initial Ingestion</Badge>
            </div>
            <div className="w-14 h-14 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A] mb-6">
              <Camera className="w-7 h-7" />
            </div>
            <h3 className="text-2xl font-serif font-bold text-[#F4EAD8] mb-3">
              1. Multi-Vector Report Ingestion
            </h3>
            <p className="text-sm text-[#DCC5A3]/90 leading-relaxed mb-6">
              Submit your lost or found record in under 60 seconds. Our ingestion pipeline parses high-resolution photos, generates automated visual tags, records timestamped coordinates, and logs district telemetry across Telangana and Andhra Pradesh.
            </p>
            <div className="p-4 rounded-xl bg-[#24151D]/50 border border-[#A77A67]/30 space-y-2">
              <div className="flex items-center gap-2 text-xs text-[#E9C68A] font-semibold">
                <EyeOff className="w-4 h-4 text-[#E9C68A]" />
                <span>Zero-Knowledge Confidential Clues</span>
              </div>
              <p className="text-xs text-[#DCC5A3]/70">
                Owners define secret identifying characteristics (scratches, lockscreen wallpaper, engravings) hidden from public sight to prevent fraudulent claims.
              </p>
            </div>
          </div>

          {/* Step 2: Dark Plum / Lavender Surface */}
          <div className="relative rounded-3xl bg-[#302333] border-2 border-[#9C5263]/60 p-8 sm:p-10 shadow-2xl shadow-black/50 transition-all hover:border-[#E9C68A]/60 hover:-translate-y-1">
            <div className="flex items-center justify-between mb-6">
              <span className="w-12 h-12 rounded-2xl bg-[#9C5263]/30 border border-[#9C5263] text-[#F4EAD8] font-serif font-bold text-xl flex items-center justify-center shadow-inner">
                02
              </span>
              <Badge variant="rosewood" className="text-xs">Neural Engine</Badge>
            </div>
            <div className="w-14 h-14 rounded-2xl bg-[#24151D]/60 border border-[#9C5263]/50 flex items-center justify-center text-[#9C5263] mb-6">
              <BrainCircuit className="w-7 h-7 text-[#E9C68A]" />
            </div>
            <h3 className="text-2xl font-serif font-bold text-[#F4EAD8] mb-3">
              2. Multimodal AI Cross-Matching
            </h3>
            <p className="text-sm text-[#DCC5A3]/90 leading-relaxed mb-6">
              Every newly submitted report is instantly vectorized. Our pipeline performs high-dimensional similarity matching comparing OpenAI CLIP image embeddings, semantic descriptions, transit corridor proximity, and temporal decay windows.
            </p>
            <div className="p-4 rounded-xl bg-[#24151D]/50 border border-[#9C5263]/40 space-y-2">
              <div className="flex items-center justify-between text-xs text-[#E9C68A] font-semibold">
                <span className="flex items-center gap-1.5">
                  <Cpu className="w-4 h-4" /> Real-time Weight Matrix
                </span>
                <span className="text-[#F4EAD8] font-mono">4-Way Fusion</span>
              </div>
              <div className="grid grid-cols-4 gap-1 text-[11px] font-mono text-center pt-1 text-[#DCC5A3]/90">
                <div className="p-1 rounded bg-[#351C2B]">Vision 40%</div>
                <div className="p-1 rounded bg-[#351C2B]">Text 30%</div>
                <div className="p-1 rounded bg-[#351C2B]">Geo 20%</div>
                <div className="p-1 rounded bg-[#351C2B]">Time 10%</div>
              </div>
            </div>
          </div>

          {/* Step 3: Deep Wine / Espresso Surface */}
          <div className="relative rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/50 p-8 sm:p-10 shadow-2xl shadow-black/50 transition-all hover:border-[#E9C68A]/60 hover:-translate-y-1">
            <div className="flex items-center justify-between mb-6">
              <span className="w-12 h-12 rounded-2xl bg-[#A77A67]/20 border border-[#A77A67]/40 text-[#E9C68A] font-serif font-bold text-xl flex items-center justify-center shadow-inner">
                03
              </span>
              <Badge variant="gold" className="text-xs">Security Protocol</Badge>
            </div>
            <div className="w-14 h-14 rounded-2xl bg-[#24151D]/60 border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A] mb-6">
              <ShieldCheck className="w-7 h-7" />
            </div>
            <h3 className="text-2xl font-serif font-bold text-[#F4EAD8] mb-3">
              3. Officer-Verified Ownership Claims
            </h3>
            <p className="text-sm text-[#DCC5A3]/90 leading-relaxed mb-6">
              When an owner identifies their potential match, they submit an encrypted Claim. Claimants must answer the confidential identifying questions and may optionally attach proof of purchase or IMEI/serial documentation.
            </p>
            <div className="p-4 rounded-xl bg-[#24151D]/50 border border-[#A77A67]/30 space-y-2">
              <div className="flex items-center gap-2 text-xs text-[#E9C68A] font-semibold">
                <Lock className="w-4 h-4 text-[#E9C68A]" />
                <span>Station Officer Adjudication</span>
              </div>
              <p className="text-xs text-[#DCC5A3]/70">
                Designated transit authorities or security officers review the confidential clues side-by-side with submitted claimant answers before any handoff is sanctioned.
              </p>
            </div>
          </div>

          {/* Step 4: Deep Forest Surface */}
          <div className="relative rounded-3xl bg-[#29443B] border-2 border-[#E9C68A]/40 p-8 sm:p-10 shadow-2xl shadow-black/50 transition-all hover:border-[#E9C68A] hover:-translate-y-1">
            <div className="flex items-center justify-between mb-6">
              <span className="w-12 h-12 rounded-2xl bg-[#E9C68A]/20 border border-[#E9C68A]/50 text-[#E9C68A] font-serif font-bold text-xl flex items-center justify-center shadow-inner">
                04
              </span>
              <Badge variant="gold" className="text-xs">Protected Handoff</Badge>
            </div>
            <div className="w-14 h-14 rounded-2xl bg-[#24151D]/60 border border-[#E9C68A]/30 flex items-center justify-center text-[#E9C68A] mb-6">
              <MapPin className="w-7 h-7" />
            </div>
            <h3 className="text-2xl font-serif font-bold text-[#F4EAD8] mb-3">
              4. Safe Handover & Escrowed Settlement
            </h3>
            <p className="text-sm text-[#DCC5A3]/90 leading-relaxed mb-6">
              Exchange items securely at verified Safe Handover Spots — such as Metro Station Customer Desks, University Proctor Offices, or Police Helpdesks. Both parties verify physical handover using cryptographic QR recovery codes.
            </p>
            <div className="p-4 rounded-xl bg-[#24151D]/50 border border-[#E9C68A]/30 space-y-2">
              <div className="flex items-center gap-2 text-xs text-[#E9C68A] font-semibold">
                <Gift className="w-4 h-4 text-[#E9C68A]" />
                <span>Reputation Credits & Safe Rewards</span>
              </div>
              <p className="text-xs text-[#DCC5A3]/70">
                Finders are recognized with platform trust score increments, public leaderboards, and optional owner-funded monetary rewards disbursed through our integrated escrow wallet.
              </p>
            </div>
          </div>

        </div>

        {/* Technical Architecture Highlight Section */}
        <div className="rounded-3xl bg-gradient-to-br from-[#351C2B] via-[#512638] to-[#24151D] border-2 border-[#A77A67]/40 p-8 sm:p-12 shadow-2xl space-y-8">
          <div className="max-w-2xl">
            <Badge variant="gold" className="mb-3">Security & Trust Protocol</Badge>
            <h2 className="text-3xl sm:text-4xl font-serif font-bold text-[#F4EAD8]">
              Why FindNest is fundamentally different
            </h2>
            <p className="text-sm text-[#DCC5A3]/80 mt-2">
              Unlike unstructured social media posts, WhatsApp groups, or bulletin boards where item images are exposed to opportunistic scammers:
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-6">
            <div className="p-6 rounded-2xl bg-[#24151D]/70 border border-[#A77A67]/30 space-y-3">
              <div className="w-10 h-10 rounded-xl bg-[#E9C68A]/10 text-[#E9C68A] flex items-center justify-center">
                <CheckCircle2 className="w-5 h-5" />
              </div>
              <h4 className="font-serif font-bold text-[#F4EAD8] text-lg">Anti-Scam Architecture</h4>
              <p className="text-xs text-[#DCC5A3]/70 leading-relaxed">
                Images of found high-value items can be blurred or watermark-protected until a preliminary clue match is recorded.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-[#24151D]/70 border border-[#A77A67]/30 space-y-3">
              <div className="w-10 h-10 rounded-xl bg-[#E9C68A]/10 text-[#E9C68A] flex items-center justify-center">
                <Compass className="w-5 h-5" />
              </div>
              <h4 className="font-serif font-bold text-[#F4EAD8] text-lg">Transit Route Intelligence</h4>
              <p className="text-xs text-[#DCC5A3]/70 leading-relaxed">
                Items lost on transit (e.g. Hyderabad Metro Red Line, TSRTC Intercity) correlate with findings along the complete travel corridor.
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-[#24151D]/70 border border-[#A77A67]/30 space-y-3">
              <div className="w-10 h-10 rounded-xl bg-[#E9C68A]/10 text-[#E9C68A] flex items-center justify-center">
                <Sparkles className="w-5 h-5" />
              </div>
              <h4 className="font-serif font-bold text-[#F4EAD8] text-lg">Instant Match Alerts</h4>
              <p className="text-xs text-[#DCC5A3]/70 leading-relaxed">
                Subscribers receive immediate push notifications and emails the second a candidate item scoring above 70% confidence is uploaded.
              </p>
            </div>
          </div>
        </div>

        {/* CTA Banner */}
        <div className="text-center bg-[#512638] border-2 border-[#E9C68A]/40 rounded-3xl p-10 sm:p-14 space-y-6 shadow-2xl">
          <h2 className="text-3xl sm:text-4xl font-serif font-bold text-[#F4EAD8]">
            Lost something today or found an item?
          </h2>
          <p className="text-sm sm:text-base text-[#DCC5A3]/90 max-w-xl mx-auto font-sans">
            It takes less than two minutes to submit a report and activate our neural recovery network across Telangana and Andhra Pradesh.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-4 pt-2">
            <Link to="/register">
              <Button variant="primary" size="lg" className="font-bold flex items-center gap-2 px-8">
                <span>Join FindNest Now</span>
                <ArrowRight className="w-4 h-4" />
              </Button>
            </Link>
            <Link to="/discover">
              <Button variant="outline" size="lg" className="border-[#E9C68A]/50 text-[#F4EAD8] hover:bg-[#E9C68A]/10">
                Browse Public Directory
              </Button>
            </Link>
          </div>
        </div>

      </div>
    </div>
  );
};