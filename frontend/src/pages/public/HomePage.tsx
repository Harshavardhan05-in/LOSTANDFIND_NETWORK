import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Briefcase,
  CheckCircle2,
  Compass,
  FileQuestion,
  FileText,
  Key,
  Lock,
  MapPin,
  Package,
  PackageCheck,
  Search,
  Shield,
  ShieldCheck,
  Shirt,
  Smartphone,
  Sparkles,
  TrendingUp,
  UserCheck,
  Wallet,
  Watch,
  Zap,
} from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/Card';
import { Badge } from '@/components/ui/Badge';
import { CATEGORIES } from '@/lib/constants';
import { useAuthStore } from '@/stores/authStore';
import { UserRole } from '@/types';

export const HomePage: React.FC = () => {
  const { isAuthenticated, user } = useAuthStore();
  const [activeTab, setActiveTab] = useState<'all' | 'lost' | 'found'>('all');

  const dashboardPath =
    user?.role === UserRole.SUPER_ADMIN
      ? '/admin'
      : user?.role === UserRole.SECURITY_OFFICER
      ? '/officer'
      : '/dashboard';

  const howItWorksCards = [
    {
      step: '01',
      title: 'Report Your Belonging',
      description:
        'Submit lost or found items in under two minutes with photos, state/district location, and confidential ownership clues.',
      icon: FileQuestion,
      cardClass: 'bg-[#512638] border-[#A77A67]/45 text-[#DCC5A3]',
      accentColor: '#E9C68A',
      link: '/dashboard/report-lost',
      actionText: 'File a Report',
    },
    {
      step: '02',
      title: 'Multimodal AI Matching',
      description:
        'Dual-encoder CLIP vision and semantic transformers cross-reference opposite reports using image, text, location, and time decay.',
      icon: Sparkles,
      cardClass: 'bg-[#343047] border-[#9C5263]/50 text-[#DCC5A3]',
      accentColor: '#F4C96B',
      link: '/dashboard/matches',
      actionText: 'Explore AI Engine',
    },
    {
      step: '03',
      title: 'Private Verification',
      description:
        'Confidential clues (serial numbers, hidden marks) are shielded. Claimants answer challenge questions reviewed by Security Officers.',
      icon: ShieldCheck,
      cardClass: 'bg-[#3D2526] border-[#A77A67]/60 text-[#DCC5A3]',
      accentColor: '#E9C68A',
      link: '/how-it-works',
      actionText: 'Security Standards',
    },
    {
      step: '04',
      title: 'Safe Handover & Reward',
      description:
        'Coordinate handovers at verified police stations and transit desks with dual-party PIN confirmation and escrow settlement.',
      icon: PackageCheck,
      cardClass: 'bg-[#29443B] border-[#E9C68A]/40 text-[#DCC5A3]',
      accentColor: '#C4E5CE',
      link: '/dashboard/claims',
      actionText: 'Verified Recovery',
    },
  ];

  const recentItems = [
    {
      id: '1',
      type: 'lost',
      title: 'Apple MacBook Pro M3 (Space Black)',
      category: 'Electronics',
      location: 'Begumpet Airport Terminal, Hyderabad',
      date: 'Lost 2 hours ago',
      reward: '₹5,000 Reward',
      matchScore: 96,
      cardBg: 'bg-[#351C2B] border-[#A77A67]/40',
      badgeVariant: 'gold' as const,
    },
    {
      id: '2',
      type: 'found',
      title: 'Montblanc Meisterstück Leather Wallet',
      category: 'Wallets & Money',
      location: 'Pandit Nehru Bus Station, Vijayawada',
      date: 'Found 4 hours ago',
      matchScore: 89,
      cardBg: 'bg-[#302333] border-[#9C5263]/40',
      badgeVariant: 'forest' as const,
    },
    {
      id: '3',
      type: 'lost',
      title: 'Rolex Oyster Perpetual Chronograph',
      category: 'Jewellery & Watches',
      location: 'Gachibowli Stadium VIP Gate, Rangareddy',
      date: 'Lost yesterday',
      reward: '₹15,000 Reward',
      matchScore: 92,
      cardBg: 'bg-[#3D2526] border-[#A77A67]/50',
      badgeVariant: 'gold' as const,
    },
    {
      id: '4',
      type: 'found',
      title: 'Brown Tumi Alpha Bravo Backpack',
      category: 'Bags & Luggage',
      location: 'Secunderabad Railway Station PF 1',
      date: 'Found today',
      matchScore: 94,
      cardBg: 'bg-[#29443B] border-[#4E8F77]/40',
      badgeVariant: 'forest' as const,
    },
  ];

  return (
    <div className="flex flex-col bg-[#24151D] text-[#DCC5A3] overflow-hidden">
      {/* ── CINEMATIC SPLIT HERO ─────────────────────────────────── */}
      <section className="relative min-h-[90vh] flex items-center border-b border-[#A77A67]/25 px-4 sm:px-6 lg:px-8 py-12 lg:py-20">
        {/* Ambient atmospheric glows */}
        <div className="absolute top-1/4 left-10 w-96 h-96 rounded-full bg-[#512638]/40 blur-[120px] pointer-events-none" />
        <div className="absolute bottom-10 right-10 w-[30rem] h-[30rem] rounded-full bg-[#E9C68A]/10 blur-[150px] pointer-events-none" />

        <div className="mx-auto max-w-7xl w-full grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-8 items-center relative z-10">
          {/* Left Editorial Panel */}
          <div className="lg:col-span-7 flex flex-col items-start text-left space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full bg-[#351C2B] px-4 py-1.5 text-xs font-semibold text-[#E9C68A] border border-[#A77A67]/40 shadow-sm">
              <span className="flex h-2 w-2 rounded-full bg-[#E9C68A] shadow-[0_0_8px_#E9C68A]" />
              Intelligent Lost & Found Network • Telangana & Andhra Pradesh
            </div>

            <h1 className="text-4xl sm:text-6xl lg:text-7xl font-serif font-black tracking-tight text-[#F4EAD8] leading-[1.06]">
              LOST SOMETHING? <br />
              <span className="text-[#E9C68A] italic font-normal">FIND YOUR WAY BACK.</span>
            </h1>

            <p className="max-w-xl text-base sm:text-lg text-[#B8A48B] leading-relaxed font-sans">
              Every lost belonging carries memories, value, and a story. FindNest pairs computer vision with deep semantic intelligence and a trusted recovery network to bring what matters back to you.
            </p>

            {/* CTAs */}
            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-4 pt-2 w-full sm:w-auto">
              <Link to="/dashboard/discover">
                <Button variant="primary" size="lg" className="w-full sm:w-auto shadow-xl" rightIcon={<ArrowRight className="w-4 h-4" />}>
                  Discover Items
                </Button>
              </Link>

              <Link to="/dashboard/report-lost">
                <Button variant="accent" size="lg" className="w-full sm:w-auto" leftIcon={<FileQuestion className="w-4 h-4" />}>
                  Report an Item
                </Button>
              </Link>
            </div>

            {/* Subtle AI Matching Telemetry Pill */}
            <div className="pt-6 w-full max-w-lg">
              <div className="p-4 rounded-2xl bg-[#351C2B]/80 border border-[#A77A67]/30 backdrop-blur-md flex items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 rounded-xl bg-[#512638] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A]">
                    <Sparkles className="w-5 h-5 animate-pulse" />
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-[#F4EAD8]">Multimodal AI Engine Active</p>
                    <p className="text-[11px] text-[#A77A67]">Cross-referencing 5,400+ regional records</p>
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-xs font-bold text-[#E9C68A]">40% Vision</span>
                  <p className="text-[10px] text-[#B8A48B]">30% Text • 30% Geo/Time</p>
                </div>
              </div>
            </div>
          </div>

          {/* Right Cinematic Hero Visual */}
          <div className="lg:col-span-5 relative">
            <div className="relative rounded-3xl overflow-hidden border border-[#A77A67]/40 shadow-[0_20px_60px_-15px_rgba(25,14,20,0.9)] group">
              <img
                src="/hero.jpg"
                alt="Cherished lost belongings illuminated by warm golden sunbeam in deep burgundy tones"
                className="w-full h-[520px] object-cover object-center transform group-hover:scale-105 transition-transform duration-700 ease-out"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-[#24151D] via-transparent to-black/20" />
              
              {/* Floating Floating Match Badge */}
              <div className="absolute bottom-6 left-6 right-6 p-4 rounded-2xl bg-[#351C2B]/90 border border-[#A77A67]/50 backdrop-blur-md shadow-xl flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-full bg-[#E9C68A] text-[#24151D] flex items-center justify-center font-bold text-sm">
                    98%
                  </div>
                  <div className="text-left">
                    <p className="text-xs font-serif font-bold text-[#F4EAD8]">Potential Match Identified</p>
                    <p className="text-[10px] text-[#B8A48B]">Leather Wallet & Keys • Hyderabad Airport</p>
                  </div>
                </div>
                <Link to="/dashboard/discover">
                  <span className="text-xs font-bold text-[#E9C68A] hover:underline flex items-center gap-1">
                    Review <ArrowRight className="w-3 h-3" />
                  </span>
                </Link>
              </div>
            </div>

            {/* Decorative Gold Border Pin */}
            <div className="absolute -top-3 -right-3 w-8 h-8 rounded-full bg-[#E9C68A] flex items-center justify-center text-[#24151D] shadow-lg">
              <Shield className="w-4 h-4 fill-current" />
            </div>
          </div>
        </div>
      </section>

      {/* ── HOW IT WORKS: 4 COLOURED CARDS ─────────────────────── */}
      <section className="py-24 px-4 sm:px-6 lg:px-8 bg-[#1F1118] border-b border-[#A77A67]/25 relative">
        <div className="mx-auto max-w-7xl text-left">
          <div className="flex flex-col md:flex-row md:items-end justify-between mb-16 gap-6">
            <div>
              <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-[#E9C68A] mb-3">
                <Sparkles className="w-3.5 h-3.5" />
                <span>Engineered for Rapid Reunification</span>
              </div>
              <h2 className="text-3xl sm:text-5xl font-serif font-black text-[#F4EAD8] tracking-tight">
                How FindNest Works
              </h2>
            </div>
            <p className="text-sm text-[#B8A48B] max-w-md leading-relaxed">
              From delayed reporting to encrypted verification questions, each step is designed for maximum privacy, accuracy, and mutual peace of mind.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {howItWorksCards.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.step}
                  className={`rounded-2xl p-7 border transition-all duration-300 hover:-translate-y-2 hover:shadow-2xl flex flex-col justify-between ${item.cardClass}`}
                >
                  <div>
                    <div className="flex items-center justify-between mb-6">
                      <span className="text-2xl font-serif font-bold text-[#E9C68A]/60">
                        {item.step}
                      </span>
                      <div className="w-12 h-12 rounded-xl bg-black/20 border border-white/10 flex items-center justify-center text-[#E9C68A]">
                        <Icon className="w-6 h-6" />
                      </div>
                    </div>
                    <h3 className="text-xl font-serif font-bold text-[#F4EAD8] mb-3 leading-snug">
                      {item.title}
                    </h3>
                    <p className="text-xs text-[#B8A48B] leading-relaxed mb-6">
                      {item.description}
                    </p>
                  </div>

                  <Link
                    to={item.link}
                    className="inline-flex items-center gap-2 text-xs font-semibold text-[#E9C68A] hover:text-[#F4EAD8] transition-colors pt-4 border-t border-white/10"
                  >
                    <span>{item.actionText}</span>
                    <ArrowRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ── AI MULTIMODAL MATCHING SHOWCASE ─────────────────────── */}
      <section className="py-24 px-4 sm:px-6 lg:px-8 bg-[#24151D] border-b border-[#A77A67]/25 relative">
        <div className="mx-auto max-w-7xl">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
            {/* Visual Match Breakdown Card */}
            <div className="lg:col-span-6 text-left space-y-6">
              <Badge variant="gold" size="sm">
                Proprietary AI Pipeline
              </Badge>
              <h2 className="text-3xl sm:text-5xl font-serif font-black text-[#F4EAD8] tracking-tight leading-tight">
                Similarity is not probability. <br />
                <span className="text-[#E9C68A]">Precision evidence is.</span>
              </h2>
              <p className="text-sm text-[#B8A48B] leading-relaxed">
                We combine deep vision embeddings with geographical Haversine distance and temporal decay. The AI computes match evidence across 4 distinct modalities rather than relying on brittle text keywords.
              </p>

              <div className="space-y-4 pt-2">
                {/* Modality 1: Image Similarity */}
                <div className="p-4 rounded-xl bg-[#351C2B] border border-[#A77A67]/35">
                  <div className="flex justify-between text-xs font-semibold mb-1.5">
                    <span className="text-[#F4EAD8]">1. CLIP Visual Feature Overlap (40%)</span>
                    <span className="text-[#E9C68A]">0.92 Similarity</span>
                  </div>
                  <div className="w-full bg-[#1F1118] h-2 rounded-full overflow-hidden">
                    <div className="bg-[#E9C68A] h-full rounded-full" style={{ width: '92%' }} />
                  </div>
                </div>

                {/* Modality 2: Semantic Text Similarity */}
                <div className="p-4 rounded-xl bg-[#302333] border border-[#9C5263]/35">
                  <div className="flex justify-between text-xs font-semibold mb-1.5">
                    <span className="text-[#F4EAD8]">2. Semantic Context & Brand/Color (30%)</span>
                    <span className="text-[#E9C68A]">0.88 Similarity</span>
                  </div>
                  <div className="w-full bg-[#1F1118] h-2 rounded-full overflow-hidden">
                    <div className="bg-[#9C5263] h-full rounded-full" style={{ width: '88%' }} />
                  </div>
                </div>

                {/* Modality 3: Proximity & District */}
                <div className="p-4 rounded-xl bg-[#29443B] border border-[#4E8F77]/35">
                  <div className="flex justify-between text-xs font-semibold mb-1.5">
                    <span className="text-[#F4EAD8]">3. Spatial Radius & District Proximity (15%)</span>
                    <span className="text-[#E9C68A]">Same District (&lt; 4 km)</span>
                  </div>
                  <div className="w-full bg-[#1F1118] h-2 rounded-full overflow-hidden">
                    <div className="bg-[#4E8F77] h-full rounded-full" style={{ width: '95%' }} />
                  </div>
                </div>

                {/* Modality 4: Temporal Decay */}
                <div className="p-4 rounded-xl bg-[#3D2526] border border-[#A77A67]/45">
                  <div className="flex justify-between text-xs font-semibold mb-1.5">
                    <span className="text-[#F4EAD8]">4. Event Timestamp Synchronization (15%)</span>
                    <span className="text-[#E9C68A]">Within 3 Hours</span>
                  </div>
                  <div className="w-full bg-[#1F1118] h-2 rounded-full overflow-hidden">
                    <div className="bg-[#A77A67] h-full rounded-full" style={{ width: '90%' }} />
                  </div>
                </div>
              </div>
            </div>

            {/* Interactive Preview Card */}
            <div className="lg:col-span-6">
              <div className="rounded-3xl bg-[#512638] border border-[#A77A67]/45 p-8 shadow-2xl text-left relative overflow-hidden">
                <div className="flex items-center justify-between pb-6 border-b border-[#A77A67]/30">
                  <div>
                    <span className="text-[11px] font-bold uppercase tracking-wider text-[#E9C68A]">
                      Live Match Pipeline
                    </span>
                    <h4 className="text-xl font-serif font-bold text-[#F4EAD8]">
                      Case #HYD-99841
                    </h4>
                  </div>
                  <div className="text-right">
                    <span className="text-2xl font-black text-[#E9C68A]">92.4%</span>
                    <p className="text-[10px] text-[#B8A48B]">Confidence Score</p>
                  </div>
                </div>

                <div className="py-6 grid grid-cols-2 gap-4">
                  <div className="p-4 rounded-2xl bg-[#351C2B] border border-[#A77A67]/30">
                    <span className="text-[10px] font-bold text-[#FF9B91] uppercase tracking-wider">Lost Report</span>
                    <p className="text-sm font-serif font-bold text-[#F4EAD8] mt-1">Black Tumi Briefcase</p>
                    <p className="text-[11px] text-[#B8A48B] mt-0.5">Rajiv Gandhi Intl Airport</p>
                  </div>
                  <div className="p-4 rounded-2xl bg-[#29443B] border border-[#4E8F77]/35">
                    <span className="text-[10px] font-bold text-[#C4E5CE] uppercase tracking-wider">Found Report</span>
                    <p className="text-sm font-serif font-bold text-[#F4EAD8] mt-1">Dark Leather Bag</p>
                    <p className="text-[11px] text-[#B8A48B] mt-0.5">Terminal 1 Departure Gate</p>
                  </div>
                </div>

                <div className="p-4 rounded-2xl bg-[#201019] border border-[#A77A67]/30 flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <ShieldCheck className="w-5 h-5 text-[#E9C68A]" />
                    <span className="text-xs text-[#DCC5A3]">Confidential serial number hidden from public view</span>
                  </div>
                  <Link to="/dashboard/matches">
                    <Button variant="primary" size="sm">
                      Inspect
                    </Button>
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── RECENT DISCOVERIES & RECOVERIES ─────────────────────── */}
      <section className="py-24 px-4 sm:px-6 lg:px-8 bg-[#1A0E15] border-b border-[#A77A67]/25">
        <div className="mx-auto max-w-7xl text-left">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between mb-12 gap-4">
            <div>
              <Badge variant="rosewood" size="sm" className="mb-2">
                Active Registry
              </Badge>
              <h2 className="text-3xl sm:text-5xl font-serif font-black text-[#F4EAD8] tracking-tight">
                Recent Network Activity
              </h2>
            </div>
            <Link to="/dashboard/discover">
              <Button variant="secondary" size="sm" rightIcon={<ArrowRight className="w-3.5 h-3.5" />}>
                View All Public Records
              </Button>
            </Link>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {recentItems.map((item) => (
              <div
                key={item.id}
                className={`rounded-2xl p-6 border transition-all duration-300 hover:-translate-y-1.5 shadow-xl flex flex-col justify-between ${item.cardBg}`}
              >
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <Badge variant={item.badgeVariant} size="sm">
                      {item.type.toUpperCase()}
                    </Badge>
                    <span className="text-[11px] text-[#A77A67]">{item.date}</span>
                  </div>
                  <h3 className="text-base font-serif font-bold text-[#F4EAD8] mb-2 leading-snug">
                    {item.title}
                  </h3>
                  <p className="text-xs text-[#B8A48B] flex items-center gap-1.5 mb-4">
                    <MapPin className="w-3.5 h-3.5 text-[#E9C68A] shrink-0" />
                    <span className="truncate">{item.location}</span>
                  </p>
                </div>

                <div className="pt-4 border-t border-white/10 flex items-center justify-between">
                  <span className="text-xs font-bold text-[#E9C68A]">
                    {item.reward || `Match: ${item.matchScore}%`}
                  </span>
                  <Link
                    to="/dashboard/discover"
                    className="text-xs text-[#F4EAD8] hover:text-[#E9C68A] font-medium flex items-center gap-1"
                  >
                    Details <ArrowRight className="w-3 h-3" />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── ITEM CATEGORIES GRID ─────────────────────────────────── */}
      <section className="py-24 px-4 sm:px-6 lg:px-8 bg-[#24151D] border-b border-[#A77A67]/25">
        <div className="mx-auto max-w-7xl text-left">
          <div className="text-center max-w-2xl mx-auto mb-16">
            <Badge variant="gold" size="sm" className="mb-3">
              Comprehensive Directory
            </Badge>
            <h2 className="text-3xl sm:text-5xl font-serif font-black text-[#F4EAD8] tracking-tight">
              Search by Category
            </h2>
            <p className="text-sm text-[#B8A48B] mt-3">
              Explore catalogued lost and found belongings indexed across Telangana and Andhra Pradesh.
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4">
            {CATEGORIES.map((cat, idx) => {
              // Alternate rich card surfaces
              const cardThemes = [
                'bg-[#512638] border-[#A77A67]/40 hover:border-[#E9C68A]',
                'bg-[#351C2B] border-[#A77A67]/35 hover:border-[#E9C68A]',
                'bg-[#302333] border-[#9C5263]/40 hover:border-[#E9C68A]',
                'bg-[#29443B] border-[#4E8F77]/40 hover:border-[#E9C68A]',
                'bg-[#3D2526] border-[#A77A67]/50 hover:border-[#E9C68A]',
              ];
              const theme = cardThemes[idx % cardThemes.length];

              return (
                <Link
                  key={cat.id}
                  to={`/dashboard/discover?category=${cat.id}`}
                  className={`rounded-2xl p-5 border transition-all duration-300 hover:-translate-y-1 shadow-lg text-center flex flex-col items-center justify-center group ${theme}`}
                >
                  <div className="w-12 h-12 rounded-xl bg-black/25 flex items-center justify-center text-[#E9C68A] group-hover:scale-110 transition-transform mb-3 border border-white/5">
                    <Package className="w-6 h-6" />
                  </div>
                  <span className="text-xs font-serif font-bold text-[#F4EAD8] group-hover:text-[#E9C68A] transition-colors">
                    {cat.name}
                  </span>
                </Link>
              );
            })}
          </div>
        </div>
      </section>

      {/* ── TRUST & SAFE HANDOVERS ──────────────────────────────── */}
      <section className="py-24 px-4 sm:px-6 lg:px-8 bg-[#1F1118] border-b border-[#A77A67]/25">
        <div className="mx-auto max-w-7xl text-left">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
            <div className="lg:col-span-5 space-y-6">
              <Badge variant="rosewood" size="sm">
                Human-Centered Security
              </Badge>
              <h2 className="text-3xl sm:text-5xl font-serif font-black text-[#F4EAD8] tracking-tight leading-tight">
                Safe Handovers. <br />
                <span className="text-[#E9C68A]">No stranger danger.</span>
              </h2>
              <p className="text-sm text-[#B8A48B] leading-relaxed">
                We never force users to meet in dark alleys. FindNest partners with local police commissionerates, campus security desks, and railway protection forces to provide verified safe handover points.
              </p>

              <div className="space-y-3 pt-2">
                <div className="flex items-start gap-3 p-3 rounded-xl bg-[#351C2B] border border-[#A77A67]/30">
                  <CheckCircle2 className="w-5 h-5 text-[#E9C68A] shrink-0 mt-0.5" />
                  <div>
                    <p className="text-xs font-bold text-[#F4EAD8]">Dual-Party Mutual Confirmation</p>
                    <p className="text-[11px] text-[#B8A48B]">Both owner and finder independently sign off before release.</p>
                  </div>
                </div>
                <div className="flex items-start gap-3 p-3 rounded-xl bg-[#351C2B] border border-[#A77A67]/30">
                  <CheckCircle2 className="w-5 h-5 text-[#E9C68A] shrink-0 mt-0.5" />
                  <div>
                    <p className="text-xs font-bold text-[#F4EAD8]">Monetary Reward Escrow</p>
                    <p className="text-[11px] text-[#B8A48B]">Reward funds are securely authorized and held until handover completes.</p>
                  </div>
                </div>
                <div className="flex items-start gap-3 p-3 rounded-xl bg-[#351C2B] border border-[#A77A67]/30">
                  <CheckCircle2 className="w-5 h-5 text-[#E9C68A] shrink-0 mt-0.5" />
                  <div>
                    <p className="text-xs font-bold text-[#F4EAD8]">Security Officer Oversight</p>
                    <p className="text-[11px] text-[#B8A48B]">Verified personnel mediate claims and arbitrate disputes.</p>
                  </div>
                </div>
              </div>
            </div>

            {/* Safe Spots Graphic Cards */}
            <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="p-6 rounded-2xl bg-[#512638] border border-[#A77A67]/45 shadow-xl">
                <div className="w-10 h-10 rounded-xl bg-[#24151D] text-[#E9C68A] flex items-center justify-center mb-4">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <h3 className="text-base font-serif font-bold text-[#F4EAD8] mb-1">
                  Cyberabad Police Desk
                </h3>
                <p className="text-xs text-[#B8A48B] mb-3">
                  Gachibowli Main Rd, Hyderabad
                </p>
                <Badge variant="gold" size="sm">Verified Safe Point</Badge>
              </div>

              <div className="p-6 rounded-2xl bg-[#351C2B] border border-[#A77A67]/35 shadow-xl">
                <div className="w-10 h-10 rounded-xl bg-[#24151D] text-[#E9C68A] flex items-center justify-center mb-4">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <h3 className="text-base font-serif font-bold text-[#F4EAD8] mb-1">
                  Vijayawada PNBS Security
                </h3>
                <p className="text-xs text-[#B8A48B] mb-3">
                  Pandit Nehru Bus Station, Krishna Dist
                </p>
                <Badge variant="gold" size="sm">Verified Safe Point</Badge>
              </div>

              <div className="p-6 rounded-2xl bg-[#29443B] border border-[#4E8F77]/40 shadow-xl">
                <div className="w-10 h-10 rounded-xl bg-[#24151D] text-[#E9C68A] flex items-center justify-center mb-4">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <h3 className="text-base font-serif font-bold text-[#F4EAD8] mb-1">
                  Secunderabad RPF Counter
                </h3>
                <p className="text-xs text-[#B8A48B] mb-3">
                  Platform 1, Secunderabad Station
                </p>
                <Badge variant="gold" size="sm">Verified Safe Point</Badge>
              </div>

              <div className="p-6 rounded-2xl bg-[#302333] border border-[#9C5263]/40 shadow-xl">
                <div className="w-10 h-10 rounded-xl bg-[#24151D] text-[#E9C68A] flex items-center justify-center mb-4">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <h3 className="text-base font-serif font-bold text-[#F4EAD8] mb-1">
                  Vizag City Commissionerate
                </h3>
                <p className="text-xs text-[#B8A48B] mb-3">
                  Jagadamba Junction, Visakhapatnam
                </p>
                <Badge variant="gold" size="sm">Verified Safe Point</Badge>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── STATS & COMMUNITY IMPACT ────────────────────────────── */}
      <section className="py-20 px-4 sm:px-6 lg:px-8 bg-[#24151D] border-b border-[#A77A67]/25">
        <div className="mx-auto max-w-7xl">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
            <div className="p-6 rounded-2xl bg-[#512638] border border-[#A77A67]/35 text-center shadow-lg">
              <p className="text-3xl sm:text-5xl font-serif font-black text-[#E9C68A]">94.8%</p>
              <p className="text-xs text-[#B8A48B] font-medium mt-2">AI Match Accuracy</p>
            </div>
            <div className="p-6 rounded-2xl bg-[#351C2B] border border-[#A77A67]/35 text-center shadow-lg">
              <p className="text-3xl sm:text-5xl font-serif font-black text-[#E9C68A]">&lt; 4 hrs</p>
              <p className="text-xs text-[#B8A48B] font-medium mt-2">Average First Match</p>
            </div>
            <div className="p-6 rounded-2xl bg-[#302333] border border-[#9C5263]/35 text-center shadow-lg">
              <p className="text-3xl sm:text-5xl font-serif font-black text-[#E9C68A]">100%</p>
              <p className="text-xs text-[#B8A48B] font-medium mt-2">Private Verification</p>
            </div>
            <div className="p-6 rounded-2xl bg-[#29443B] border border-[#4E8F77]/35 text-center shadow-lg">
              <p className="text-3xl sm:text-5xl font-serif font-black text-[#E9C68A]">59 Dists</p>
              <p className="text-xs text-[#B8A48B] font-medium mt-2">Active Coverage (TS & AP)</p>
            </div>
          </div>
        </div>
      </section>

      {/* ── FINAL CTA BANNER ─────────────────────────────────────── */}
      <section className="py-24 px-4 sm:px-6 lg:px-8 bg-gradient-to-b from-[#24151D] to-[#170C12] relative">
        <div className="mx-auto max-w-5xl rounded-3xl p-10 sm:p-16 bg-gradient-to-br from-[#512638] via-[#351C2B] to-[#24151D] border border-[#A77A67]/50 shadow-[0_25px_60px_-15px_rgba(25,14,20,0.9)] text-center relative overflow-hidden">
          <div className="absolute top-0 right-0 w-80 h-80 rounded-full bg-[#E9C68A]/15 blur-3xl pointer-events-none" />

          <span className="text-xs font-bold uppercase tracking-widest text-[#E9C68A] mb-3 block">
            Join the Network
          </span>
          <h2 className="text-3xl sm:text-5xl font-serif font-black text-[#F4EAD8] tracking-tight mb-6 max-w-2xl mx-auto">
            Bring what matters back to where it belongs.
          </h2>
          <p className="text-sm text-[#B8A48B] max-w-xl mx-auto mb-10 leading-relaxed">
            Whether you lost a laptop at Hyderabad Airport or found keys at Vijayawada Bus Station, FindNest connects people with verified certainty.
          </p>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            {isAuthenticated ? (
              <Link to={dashboardPath}>
                <Button variant="primary" size="lg" className="shadow-xl" rightIcon={<ArrowRight className="w-4 h-4" />}>
                  Go to Your Dashboard
                </Button>
              </Link>
            ) : (
              <Link to="/register">
                <Button variant="primary" size="lg" className="shadow-xl" rightIcon={<ArrowRight className="w-4 h-4" />}>
                  Create Free Account
                </Button>
              </Link>
            )}
            <Link to="/dashboard/discover">
              <Button variant="copper" size="lg">
                Browse Public Registry
              </Button>
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
};
