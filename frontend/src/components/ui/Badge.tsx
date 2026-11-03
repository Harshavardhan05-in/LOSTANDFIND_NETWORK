import React from 'react';
import { cn } from '@/lib/utils';

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'default' | 'success' | 'warning' | 'danger' | 'accent' | 'gold' | 'rosewood' | 'forest' | 'outline';
  size?: 'sm' | 'md';
}

export const Badge: React.FC<BadgeProps> = ({
  className,
  variant = 'default',
  size = 'md',
  children,
  ...props
}) => {
  const variants = {
    default: 'bg-[#351C2B] text-[#DCC5A3] border border-[#A77A67]/30',
    gold: 'bg-[#E9C68A]/15 text-[#E9C68A] border border-[#E9C68A]/40 font-semibold shadow-[0_0_12px_rgba(233,198,138,0.12)]',
    accent: 'bg-[#E9C68A]/15 text-[#E9C68A] border border-[#E9C68A]/40 font-semibold shadow-[0_0_12px_rgba(233,198,138,0.12)]',
    rosewood: 'bg-[#9C5263]/25 text-[#F4EAD8] border border-[#9C5263]/50 font-medium',
    success: 'bg-[#29443B]/80 text-[#C4E5CE] border border-[#4E8F77]/50 font-semibold',
    forest: 'bg-[#29443B]/80 text-[#C4E5CE] border border-[#4E8F77]/50 font-semibold',
    warning: 'bg-[#E9C68A]/20 text-[#F2D5A3] border border-[#E9C68A]/40 font-semibold',
    danger: 'bg-[#C44D41]/25 text-[#FFA095] border border-[#C44D41]/50 font-semibold',
    outline: 'border border-[#A77A67]/50 text-[#DCC5A3] bg-transparent',
  };

  const sizes = {
    sm: 'text-[10px] px-2.5 py-0.5 rounded-full uppercase tracking-wider',
    md: 'text-xs px-3 py-1 rounded-full font-medium',
  };

  return (
    <span
      className={cn(
        'inline-flex items-center justify-center transition-colors select-none backdrop-blur-xs',
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </span>
  );
};
