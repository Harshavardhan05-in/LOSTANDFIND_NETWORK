import React from 'react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Link } from 'react-router-dom';
import { 
  ShieldCheck, 
  Sparkles, 
  Users, 
  Award, 
  MapPin, 
  ArrowRight, 
  HeartHandshake, 
  Cpu, 
  Scale, 
  Globe2 
} from 'lucide-react';

export const AboutPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-[#24151D] text-[#DCC5A3] py-16 px-4 sm:px-6 lg:px-8">
      <div className="max-w-6xl mx-auto space-y-20">
        
        {/* Editorial Hero */}
        <div className="text-center max-w-3xl mx-auto space-y-5">
          <Badge variant="gold" className="px-4 py-1.5 text-xs uppercase tracking-widest font-semibold border border-[#E9C68A]/40">
            Our Purpose & Vision
          </Badge>
          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-serif font-black text-[#F4EAD8] tracking-tight leading-tight">
            Restoring what matters most, through technology and human trust.
          </h1>
          <p className="text-base sm:text-lg text-[#DCC5A3]/80 leading-relaxed font-sans">
            Every day across metro stations, university campuses, airports, and vibrant bazaars, thousands of precious belongings are misplaced. FindNest was born to replace helplessness with an automated, compassionate recovery infrastructure.
          </p>
        </div>

        {/* Impact Numbers */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 sm:gap-6">
          <div className="rounded-2xl bg-[#512638] border border-[#A77A67]/40 p-6 text-center shadow-xl">
            <p className="text-3xl sm:text-4xl font-serif font-bold text-[#E9C68A] mb-1">94.8%</p>
            <p className="text-xs uppercase tracking-wider text-[#F4EAD8] font-semibold">Matched Recovery Rate</p>
            <p className="text-[11px] text-[#DCC5A3]/60 mt-1">High-confidence candidates</p>
          </div>
          <div className="rounded-2xl bg-[#351C2B] border border-[#A77A67]/40 p-6 text-center shadow-xl">
            <p className="text-3xl sm:text-4xl font-serif font-bold text-[#E9C68A] mb-1">&lt; 3.5 hrs</p>
            <p className="text-xs uppercase tracking-wider text-[#F4EAD8] font-semibold">Median Notification</p>
            <p className="text-[11px] text-[#DCC5A3]/60 mt-1">From finder upload</p>
          </div>
          <div className="rounded-2xl bg-[#302333] border border-[#9C5263]/50 p-6 text-center shadow-xl">
            <p className="text-3xl sm:text-4xl font-serif font-bold text-[#E9C68A] mb-1">26</p>
            <p className="text-xs uppercase tracking-wider text-[#F4EAD8] font-semibold">Active Districts</p>
            <p className="text-[11px] text-[#DCC5A3]/60 mt-1">Telangana & Andhra Pradesh</p>
          </div>
          <div className="rounded-2xl bg-[#29443B] border border-[#E9C68A]/40 p-6 text-center shadow-xl">
            <p className="text-3xl sm:text-4xl font-serif font-bold text-[#E9C68A] mb-1">100%</p>
            <p className="text-xs uppercase tracking-wider text-[#F4EAD8] font-semibold">Officer Custody</p>
            <p className="text-[11px] text-[#DCC5A3]/60 mt-1">Safe Handover desks</p>
          </div>
        </div>

        {/* Narrative Section: Split Visual & Text */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-12 items-center">
          <div className="space-y-6">
            <Badge variant="rosewood" className="text-xs">The Problem We Solved</Badge>
            <h2 className="text-3xl sm:text-4xl font-serif font-bold text-[#F4EAD8] leading-snug">
              Why traditional lost & found desks fail in the modern city
            </h2>
            <p className="text-sm text-[#DCC5A3]/90 leading-relaxed">
              When an item is lost, time is the enemy. Information remains fragmented across Facebook posts, police station registers, university reception counters, and auto-rickshaw stands. Owners rarely know which physical office to visit, while honest finders lack a safe, private way to surrender items without risking accusations.
            </p>
            <p className="text-sm text-[#DCC5A3]/90 leading-relaxed">
              FindNest unites these isolated silos into a single intelligent fabric. By combining computer vision with privacy-preserving ownership challenges, we protect the finder's anonymity, prove genuine ownership, and orchestrate verified handovers in broad daylight.
            </p>
            <div className="flex items-center gap-4 pt-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-[#E9C68A]">
                <ShieldCheck className="w-4 h-4" /> Zero Public PII Leakage
              </div>
              <div className="flex items-center gap-2 text-xs font-semibold text-[#E9C68A]">
                <Scale className="w-4 h-4" /> Cryptographic Proof of Claim
              </div>
            </div>
          </div>

          <div className="relative rounded-3xl bg-[#512638] border-2 border-[#A77A67]/50 p-8 sm:p-10 shadow-2xl space-y-6">
            <h3 className="text-2xl font-serif font-bold text-[#F4EAD8]">Our Guiding Commitments</h3>
            
            <div className="space-y-4">
              <div className="flex gap-4 items-start">
                <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A] shrink-0">
                  <HeartHandshake className="w-5 h-5" />
                </div>
                <div>
                  <h4 className="font-serif font-bold text-[#F4EAD8] text-base">Human Dignity & Empathy</h4>
                  <p className="text-xs text-[#DCC5A3]/70 leading-relaxed mt-1">
                    Misplacing an item creates anxiety. Our interfaces are crafted with clarity, reassurance, and transparency at every step.
                  </p>
                </div>
              </div>

              <div className="flex gap-4 items-start">
                <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A] shrink-0">
                  <Cpu className="w-5 h-5" />
                </div>
                <div>
                  <h4 className="font-serif font-bold text-[#F4EAD8] text-base">Ethical Artificial Intelligence</h4>
                  <p className="text-xs text-[#DCC5A3]/70 leading-relaxed mt-1">
                    AI exists to augment human discovery, not replace accountability. Every match presents explainable confidence indicators.
                  </p>
                </div>
              </div>

              <div className="flex gap-4 items-start">
                <div className="w-10 h-10 rounded-xl bg-[#24151D] border border-[#A77A67]/40 flex items-center justify-center text-[#E9C68A] shrink-0">
                  <Globe2 className="w-5 h-5" />
                </div>
                <div>
                  <h4 className="font-serif font-bold text-[#F4EAD8] text-base">Regional Depth, National Scale</h4>
                  <p className="text-xs text-[#DCC5A3]/70 leading-relaxed mt-1">
                    Starting with deep integration across Hyderabad, Warangal, Visakhapatnam, and Vijayawada, built for seamless India-wide federation.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* 4 Core Pillars (Coloured Cards) */}
        <div>
          <div className="text-center max-w-2xl mx-auto mb-12 space-y-3">
            <Badge variant="gold">Architectural Pillars</Badge>
            <h2 className="text-3xl sm:text-4xl font-serif font-bold text-[#F4EAD8]">
              Engineered for absolute integrity
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            <div className="rounded-2xl bg-[#512638] border border-[#A77A67]/50 p-6 shadow-xl space-y-3">
              <div className="w-10 h-10 rounded-xl bg-[#24151D] text-[#E9C68A] flex items-center justify-center">
                <Sparkles className="w-5 h-5" />
              </div>
              <h3 className="font-serif font-bold text-[#F4EAD8] text-lg">CLIP Vision AI</h3>
              <p className="text-xs text-[#DCC5A3]/80 leading-relaxed">
                Fine-grained visual feature extraction analyzes textures, stickers, wear patterns, and color gradients.
              </p>
            </div>

            <div className="rounded-2xl bg-[#302333] border border-[#9C5263]/50 p-6 shadow-xl space-y-3">
              <div className="w-10 h-10 rounded-xl bg-[#24151D] text-[#E9C68A] flex items-center justify-center">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <h3 className="font-serif font-bold text-[#F4EAD8] text-lg">Officer Review</h3>
              <p className="text-xs text-[#DCC5A3]/80 leading-relaxed">
                Accredited security officers at transit hubs verify claimant credentials before authorizing custody release.
              </p>
            </div>

            <div className="rounded-2xl bg-[#351C2B] border border-[#A77A67]/50 p-6 shadow-xl space-y-3">
              <div className="w-10 h-10 rounded-xl bg-[#24151D] text-[#E9C68A] flex items-center justify-center">
                <MapPin className="w-5 h-5" />
              </div>
              <h3 className="font-serif font-bold text-[#F4EAD8] text-lg">Safe Spot Network</h3>
              <p className="text-xs text-[#DCC5A3]/80 leading-relaxed">
                Over 120 pre-vetted physical handover locations equipped with CCTV coverage and verified personnel.
              </p>
            </div>

            <div className="rounded-2xl bg-[#29443B] border border-[#E9C68A]/40 p-6 shadow-xl space-y-3">
              <div className="w-10 h-10 rounded-xl bg-[#24151D] text-[#E9C68A] flex items-center justify-center">
                <Award className="w-5 h-5" />
              </div>
              <h3 className="font-serif font-bold text-[#F4EAD8] text-lg">Escrow Rewards</h3>
              <p className="text-xs text-[#DCC5A3]/80 leading-relaxed">
                Optional owner bounties held in cryptographic escrow, released upon dual QR-code confirmation.
              </p>
            </div>
          </div>
        </div>

        {/* CTA */}
        <div className="text-center bg-[#512638] border-2 border-[#E9C68A]/40 rounded-3xl p-10 sm:p-14 space-y-6 shadow-2xl">
          <h2 className="text-3xl sm:text-4xl font-serif font-bold text-[#F4EAD8]">
            Be part of the recovery movement
          </h2>
          <p className="text-sm sm:text-base text-[#DCC5A3]/90 max-w-xl mx-auto font-sans">
            Whether you are an individual commuter, a security officer, or a university campus administrator, FindNest empowers your community.
          </p>
          <div className="flex flex-wrap items-center justify-center gap-4 pt-2">
            <Link to="/register">
              <Button variant="primary" size="lg" className="font-bold flex items-center gap-2 px-8">
                <span>Create an Account</span>
                <ArrowRight className="w-4 h-4" />
              </Button>
            </Link>
            <Link to="/contact">
              <Button variant="outline" size="lg" className="border-[#E9C68A]/50 text-[#F4EAD8] hover:bg-[#E9C68A]/10">
                Contact Leadership
              </Button>
            </Link>
          </div>
        </div>

      </div>
    </div>
  );
};