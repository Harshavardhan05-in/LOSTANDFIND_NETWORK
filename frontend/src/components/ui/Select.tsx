import React from 'react';
import { cn } from '@/lib/utils';

export interface SelectOption {
  value: string;
  label: string;
}

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  error?: string;
  options: SelectOption[];
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  ({ className, label, error, options, id, ...props }, ref) => {
    const selectId = id || (label ? label.toLowerCase().replace(/\s+/g, '-') : undefined);

    return (
      <div className="w-full space-y-1.5 text-left">
        {label && (
          <label
            htmlFor={selectId}
            className="block text-xs font-medium tracking-wide text-[#DCC5A3]"
          >
            {label}
          </label>
        )}
        <select
          ref={ref}
          id={selectId}
          className={cn(
            'w-full rounded-xl border bg-[#2A1522] px-3.5 py-2.5 text-sm text-[#F4EAD8] transition-all duration-200',
            'border-[#A77A67]/40 focus:border-[#E9C68A] focus:outline-none focus:ring-1 focus:ring-[#E9C68A]',
            error && 'border-[#C44D41] focus:border-[#C44D41] focus:ring-[#C44D41]',
            className
          )}
          {...props}
        >
          {options.map((option) => (
            <option key={option.value} value={option.value} className="bg-[#24151D] text-[#F4EAD8]">
              {option.label}
            </option>
          ))}
        </select>
        {error && <p className="text-xs text-[#FFA095] font-medium">{error}</p>}
      </div>
    );
  }
);
Select.displayName = 'Select';
