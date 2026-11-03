import React, { forwardRef } from 'react';
import { cn } from '@/lib/utils';

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  helperText?: string;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ className, label, error, helperText, leftIcon, rightIcon, id, ...props }, ref) => {
    const inputId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);

    return (
      <div className="w-full space-y-1.5 text-left">
        {label && (
          <label
            htmlFor={inputId}
            className="block text-xs font-medium tracking-wide text-[#DCC5A3]"
          >
            {label}
          </label>
        )}
        <div className="relative flex items-center">
          {leftIcon && (
            <div className="absolute left-3.5 flex items-center pointer-events-none text-[#A77A67]">
              {leftIcon}
            </div>
          )}
          <input
            ref={ref}
            id={inputId}
            className={cn(
              'w-full rounded-xl border bg-[#2A1522] px-3.5 py-2.5 text-sm text-[#F4EAD8] placeholder:text-[#765565] transition-all duration-200',
              'border-[#A77A67]/40 focus:border-[#E9C68A] focus:outline-none focus:ring-1 focus:ring-[#E9C68A] focus:bg-[#351C2B]',
              leftIcon && 'pl-10',
              rightIcon && 'pr-10',
              error && 'border-[#C44D41] focus:border-[#C44D41] focus:ring-[#C44D41]',
              className
            )}
            {...props}
          />
          {rightIcon && (
            <div className="absolute right-3.5 flex items-center text-[#A77A67]">
              {rightIcon}
            </div>
          )}
        </div>
        {error && <p className="text-xs text-[#FFA095] font-medium">{error}</p>}
        {!error && helperText && (
          <p className="text-xs text-[#B8A48B]">{helperText}</p>
        )}
      </div>
    );
  }
);

Input.displayName = 'Input';
