import React, { forwardRef } from 'react';
import { cn } from '@/lib/utils';
import { Spinner } from './Spinner';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'accent' | 'secondary' | 'outline' | 'copper' | 'danger' | 'ghost';
  size?: 'sm' | 'md' | 'lg';
  isLoading?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = 'primary',
      size = 'md',
      isLoading = false,
      leftIcon,
      rightIcon,
      children,
      disabled,
      ...props
    },
    ref
  ) => {
    const baseStyles =
      'inline-flex items-center justify-center font-medium rounded-xl transition-all duration-200 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-[#24151D] disabled:opacity-50 disabled:cursor-not-allowed select-none cursor-pointer active:scale-[0.98]';

    const variants = {
      primary:
        'bg-[#E9C68A] text-[#24151D] font-bold hover:bg-[#F2D5A3] focus:ring-[#E9C68A] shadow-md hover:shadow-gold-glow',
      accent:
        'bg-[#9C5263] text-[#FAF8F1] font-semibold hover:bg-[#AF5C70] border border-[#A77A67]/40 focus:ring-[#9C5263] shadow-sm',
      secondary:
        'bg-[#351C2B] text-[#DCC5A3] border border-[#A77A67]/40 hover:bg-[#512638] hover:text-[#F4EAD8] focus:ring-[#A77A67]',
      outline:
        'border-2 border-[#E9C68A] text-[#E9C68A] hover:bg-[#E9C68A]/10 focus:ring-[#E9C68A]',
      copper:
        'border border-[#A77A67] text-[#DCC5A3] hover:bg-[#A77A67]/20 hover:border-[#DCC5A3] focus:ring-[#A77A67]',
      danger:
        'bg-[#C44D41] text-white hover:bg-[#D55A4E] focus:ring-[#C44D41] shadow-sm',
      ghost:
        'text-[#DCC5A3] hover:bg-white/5 hover:text-[#E9C68A] focus:ring-[#A77A67]',
    };

    const sizes = {
      sm: 'text-xs px-3.5 py-1.5 gap-1.5',
      md: 'text-sm px-5 py-2.5 gap-2',
      lg: 'text-base px-7 py-3.5 gap-2.5 font-semibold',
    };

    return (
      <button
        ref={ref}
        disabled={disabled || isLoading}
        className={cn(baseStyles, variants[variant], sizes[size], className)}
        {...props}
      >
        {isLoading ? (
          <Spinner size={size === 'sm' ? 'sm' : 'md'} className="text-current" />
        ) : (
          <>
            {leftIcon && <span className="shrink-0">{leftIcon}</span>}
            {children}
            {rightIcon && <span className="shrink-0">{rightIcon}</span>}
          </>
        )}
      </button>
    );
  }
);

Button.displayName = 'Button';
