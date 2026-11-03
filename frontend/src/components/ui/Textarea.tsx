import React from 'react';
import { cn } from '@/lib/utils';

export interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  error?: string;
  helperText?: string;
}

export const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ className, label, error, helperText, id, rows = 4, ...props }, ref) => {
    const textareaId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);

    return (
      <div className="w-full space-y-1.5 text-left">
        {label && (
          <label
            htmlFor={textareaId}
            className="block text-xs font-medium tracking-wide text-[#DCC5A3]"
          >
            {label}
          </label>
        )}
        <textarea
          ref={ref}
          id={textareaId}
          rows={rows}
          className={cn(
            'w-full rounded-xl border bg-[#2A1522] px-3.5 py-2.5 text-sm text-[#F4EAD8] placeholder:text-[#765565] transition-all duration-200',
            'border-[#A77A67]/40 focus:border-[#E9C68A] focus:outline-none focus:ring-1 focus:ring-[#E9C68A] focus:bg-[#351C2B]',
            error && 'border-[#C44D41] focus:border-[#C44D41] focus:ring-[#C44D41]',
            className
          )}
          {...props}
        />
        {error && <p className="text-xs text-[#FFA095] font-medium">{error}</p>}
        {!error && helperText && <p className="text-xs text-[#B8A48B]">{helperText}</p>}
      </div>
    );
  }
);
Textarea.displayName = 'Textarea';
