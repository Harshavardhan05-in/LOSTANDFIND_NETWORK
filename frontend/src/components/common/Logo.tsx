import React from 'react';
import { Link } from 'react-router-dom';
import { cn } from '@/lib/utils';

export interface LogoProps {
  variant?: 'full' | 'icon' | 'text';
  size?: 'sm' | 'md' | 'lg';
  className?: string;
  to?: string;
}

export const Logo: React.FC<LogoProps> = ({
  variant = 'full',
  size = 'md',
  className,
  to = '/',
}) => {
  const iconSizes = {
    sm: 'w-7 h-7 text-xs',
    md: 'w-9 h-9 text-sm',
    lg: 'w-12 h-12 text-lg',
  };

  const textSizes = {
    sm: 'text-lg',
    md: 'text-xl',
    lg: 'text-2xl',
  };

  const content = (
    <div className={cn('inline-flex items-center gap-2.5 select-none', className)}>
      {variant !== 'text' && (
        <div
          className={cn(
            'flex items-center justify-center rounded-xl bg-gradient-to-br from-[#512638] to-[#24151D] text-[#E9C68A] border border-[#A77A67]/40 font-black shadow-md transition-transform hover:scale-105',
            iconSizes[size]
          )}
        >
          {/* Custom geometric nest + locator beacon logo */}
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="w-5/6 h-5/6 p-0.5"
          >
            <path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" stroke="#A77A67" />
            <circle cx="12" cy="13" r="3.2" stroke="#E9C68A" fill="#512638" />
            <path d="m14.5 15.5 2.5 2.5" stroke="#E9C68A" />
            <path d="M9 13h.01M15 13h.01" stroke="#E9C68A" />
          </svg>
        </div>
      )}
      {variant !== 'icon' && (
        <div className="flex flex-col leading-none">
          <span className={cn('font-serif font-bold tracking-tight text-[#F4EAD8]', textSizes[size])}>
            Find<span className="text-[#E9C68A]">Nest</span>
          </span>
          <span className="text-[9px] font-sans tracking-[0.25em] font-medium text-[#A77A67] uppercase mt-0.5">
            Recovery Network
          </span>
        </div>
      )}
    </div>
  );

  if (to) {
    return (
      <Link to={to} className="transition-opacity hover:opacity-90 inline-flex">
        {content}
      </Link>
    );
  }

  return content;
};
