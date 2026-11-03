import React from 'react';
import { cn } from '@/lib/utils';

export interface SkeletonProps extends React.HTMLAttributes<HTMLDivElement> {
  shape?: 'line' | 'circle' | 'card';
}

export const Skeleton: React.FC<SkeletonProps> = ({
  shape = 'line',
  className,
  ...props
}) => {
  const shapes = {
    line: 'h-4 w-full rounded-md',
    circle: 'h-10 w-10 rounded-full',
    card: 'h-48 w-full rounded-2xl border border-[#A77A67]/20',
  };

  return (
    <div
      className={cn(
        'animate-pulse bg-[#351C2B]/80',
        shapes[shape],
        className
      )}
      {...props}
    />
  );
};
