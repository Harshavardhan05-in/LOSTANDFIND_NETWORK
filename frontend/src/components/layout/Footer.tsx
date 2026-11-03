import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck, MapPin, Mail, Sparkles } from 'lucide-react';
import { Logo } from '@/components/common/Logo';

export const Footer: React.FC = () => {
  return (
    <footer className="border-t border-[#A77A67]/25 bg-[#1A0E15] py-14 px-4 sm:px-6 lg:px-8 text-[#DCC5A3]">
      <div className="mx-auto max-w-7xl">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-10 mb-12 text-left">
          {/* Brand info */}
          <div className="space-y-4">
            <Logo size="md" />
            <p className="text-xs text-[#B8A48B] max-w-xs leading-relaxed">
              FindNest is an intelligent Lost & Found Recovery Network serving Telangana,
              Andhra Pradesh, and expanding across India. Connecting people with multimodal AI verification and verified handovers.
            </p>
            <div className="inline-flex items-center gap-2 rounded-full bg-[#512638] px-3 py-1 border border-[#A77A67]/30 text-[11px] text-[#E9C68A]">
              <ShieldCheck className="w-3.5 h-3.5 text-[#E9C68A]" />
              <span>Police & Transit verified safe spots</span>
            </div>
          </div>

          {/* Quick Links */}
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-[#E9C68A] mb-4">
              Explore Network
            </h4>
            <ul className="space-y-2.5 text-xs text-[#B8A48B]">
              <li>
                <Link to="/dashboard/discover" className="hover:text-[#E9C68A] transition-colors">
                  Discover Belongings
                </Link>
              </li>
              <li>
                <Link to="/dashboard/report-lost" className="hover:text-[#E9C68A] transition-colors">
                  Report Lost Belonging
                </Link>
              </li>
              <li>
                <Link to="/dashboard/report-found" className="hover:text-[#E9C68A] transition-colors">
                  Report Found Belonging
                </Link>
              </li>
              <li>
                <Link to="/how-it-works" className="hover:text-[#E9C68A] transition-colors">
                  How AI Matching Works
                </Link>
              </li>
            </ul>
          </div>

          {/* Platform & Trust */}
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-[#E9C68A] mb-4">
              Trust & Legal
            </h4>
            <ul className="space-y-2.5 text-xs text-[#B8A48B]">
              <li>
                <Link to="/about" className="hover:text-[#E9C68A] transition-colors">
                  About FindNest
                </Link>
              </li>
              <li>
                <Link to="/contact" className="hover:text-[#E9C68A] transition-colors">
                  Help Center & Support
                </Link>
              </li>
              <li>
                <Link to="/contact" className="hover:text-[#E9C68A] transition-colors">
                  Security Officer Onboarding
                </Link>
              </li>
              <li>
                <Link to="/contact" className="hover:text-[#E9C68A] transition-colors">
                  Privacy & Confidential Clues
                </Link>
              </li>
            </ul>
          </div>

          {/* Regional Reach */}
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-[#E9C68A] mb-4">
              Statewide Coverage
            </h4>
            <p className="text-xs text-[#B8A48B] leading-relaxed mb-3">
              Actively monitoring transit hubs, airports, campuses, and police stations across all 33 districts of Telangana and 26 districts of Andhra Pradesh.
            </p>
            <div className="flex items-center gap-2 text-xs text-[#F4EAD8]">
              <MapPin className="w-4 h-4 text-[#E9C68A] shrink-0" />
              <span>Hyderabad • Vijayawada • Visakhapatnam</span>
            </div>
          </div>
        </div>

        {/* Bottom bar */}
        <div className="border-t border-[#A77A67]/20 pt-6 flex flex-col sm:flex-row items-center justify-between text-[11px] text-[#A77A67]">
          <p>© {new Date().getFullYear()} FindNest Recovery Network. All rights reserved.</p>
          <div className="flex items-center gap-4 mt-3 sm:mt-0">
            <span className="inline-flex items-center gap-1.5 text-[#E9C68A]">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Multimodal AI Vision & Proximity</span>
            </span>
          </div>
        </div>
      </div>
    </footer>
  );
};
