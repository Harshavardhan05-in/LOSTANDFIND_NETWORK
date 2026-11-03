import React from 'react';
import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/Button';
import { Compass, Home, Search } from 'lucide-react';
import { Logo } from '@/components/common/Logo';

export const NotFoundPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-[#24151D] text-[#DCC5A3] flex flex-col items-center justify-center p-6 text-center">
      <div className="max-w-md w-full rounded-3xl bg-[#351C2B] border-2 border-[#A77A67]/40 p-8 sm:p-10 shadow-2xl shadow-black/60 space-y-6">
        <Logo size="lg" className="justify-center mb-2" />
        
        <div className="w-20 h-20 rounded-3xl bg-[#512638] border-2 border-[#E9C68A]/50 text-[#E9C68A] flex items-center justify-center mx-auto shadow-inner">
          <Compass className="w-10 h-10 animate-spin-slow" />
        </div>

        <div className="space-y-2">
          <span className="text-5xl font-serif font-black text-[#E9C68A] tracking-wider block">404</span>
          <h1 className="text-2xl font-serif font-bold text-[#F4EAD8]">Wandered Off Path?</h1>
          <p className="text-xs text-[#DCC5A3]/80 leading-relaxed max-w-xs mx-auto">
            The page or report you are seeking has either been recovered, archived, or does not exist in our registry.
          </p>
        </div>

        <div className="pt-2 flex flex-col sm:flex-row gap-3">
          <Link to="/" className="flex-1">
            <Button variant="primary" className="w-full flex items-center justify-center gap-2">
              <Home className="w-4 h-4" />
              <span>Return Home</span>
            </Button>
          </Link>
          <Link to="/discover" className="flex-1">
            <Button variant="outline" className="w-full border-[#A77A67]/50 text-[#F4EAD8] hover:bg-[#512638] flex items-center justify-center gap-2">
              <Search className="w-4 h-4" />
              <span>Discover</span>
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
};