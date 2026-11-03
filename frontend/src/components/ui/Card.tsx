import React from 'react';
import { cn } from '@/lib/utils';

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?:
    | 'default'
    | 'burgundy'
    | 'wine'
    | 'plum'
    | 'forest'
    | 'lavender'
    | 'copper'
    | 'elevated'
    | 'interactive';
}

export const Card = React.forwardRef<HTMLDivElement, CardProps>(
  ({ className, variant = 'default', children, ...props }, ref) => {
    const variants = {
      default:
        'bg-[#512638] border border-[#A77A67]/35 shadow-[0_12px_32px_rgba(25,14,20,0.5)] text-[#DCC5A3]',
      burgundy:
        'bg-[#512638] border border-[#A77A67]/35 shadow-[0_12px_32px_rgba(25,14,20,0.5)] text-[#DCC5A3]',
      wine:
        'bg-[#351C2B] border border-[#A77A67]/30 shadow-[0_12px_32px_rgba(25,14,20,0.4)] text-[#DCC5A3]',
      plum:
        'bg-[#302333] border border-[#9C5263]/35 shadow-[0_12px_32px_rgba(25,14,20,0.45)] text-[#DCC5A3]',
      forest:
        'bg-[#29443B] border border-[#E9C68A]/35 shadow-[0_12px_32px_rgba(25,14,20,0.45)] text-[#DCC5A3]',
      lavender:
        'bg-[#343047] border border-[#9C5263]/40 shadow-[0_12px_32px_rgba(25,14,20,0.45)] text-[#DCC5A3]',
      copper:
        'bg-[#3D2526] border border-[#A77A67]/55 shadow-[0_12px_32px_rgba(25,14,20,0.45)] text-[#DCC5A3]',
      elevated:
        'bg-[#512638] border border-[#A77A67]/45 shadow-[0_20px_45px_rgba(25,14,20,0.7)] text-[#DCC5A3]',
      interactive:
        'bg-[#512638] border border-[#A77A67]/35 shadow-[0_12px_32px_rgba(25,14,20,0.5)] hover:border-[#E9C68A]/60 hover:shadow-[0_20px_40px_rgba(25,14,20,0.7),0_0_20px_rgba(233,198,138,0.15)] hover:-translate-y-1 transition-all duration-300 cursor-pointer text-[#DCC5A3]',
    };

    return (
      <div
        ref={ref}
        className={cn('rounded-2xl overflow-hidden backdrop-blur-xs', variants[variant], className)}
        {...props}
      >
        {children}
      </div>
    );
  }
);
Card.displayName = 'Card';

export const CardHeader = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    className={cn('flex flex-col space-y-1.5 p-6 pb-3', className)}
    {...props}
  />
));
CardHeader.displayName = 'CardHeader';

export const CardTitle = React.forwardRef<
  HTMLHeadingElement,
  React.HTMLAttributes<HTMLHeadingElement>
>(({ className, ...props }, ref) => (
  <h3
    ref={ref}
    className={cn(
      'text-lg font-serif font-bold leading-snug tracking-tight text-[#F4EAD8]',
      className
    )}
    {...props}
  />
));
CardTitle.displayName = 'CardTitle';

export const CardDescription = React.forwardRef<
  HTMLParagraphElement,
  React.HTMLAttributes<HTMLParagraphElement>
>(({ className, ...props }, ref) => (
  <p
    ref={ref}
    className={cn('text-xs text-[#B8A48B] leading-relaxed', className)}
    {...props}
  />
));
CardDescription.displayName = 'CardDescription';

export const CardContent = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div ref={ref} className={cn('p-6 pt-0', className)} {...props} />
));
CardContent.displayName = 'CardContent';

export const CardFooter = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    className={cn('flex items-center p-6 pt-0 border-t border-[#A77A67]/20 mt-4', className)}
    {...props}
  />
));
CardFooter.displayName = 'CardFooter';
