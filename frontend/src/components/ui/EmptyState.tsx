import React from 'react';
import { LucideIcon, Search } from 'lucide-react';
import { Button } from './Button';

export interface EmptyStateProps {
  icon?: LucideIcon;
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon: Icon = Search,
  title,
  description,
  actionLabel,
  onAction,
}) => {
  return (
    <div className="flex flex-col items-center justify-center p-10 text-center rounded-2xl bg-[#351C2B] border border-[#A77A67]/35 shadow-[0_12px_32px_rgba(25,14,20,0.5)] my-6">
      <div className="flex items-center justify-center w-16 h-16 rounded-2xl bg-[#512638] border border-[#A77A67]/40 text-[#E9C68A] shadow-md mb-4">
        <Icon className="w-8 h-8" />
      </div>
      <h3 className="text-lg font-serif font-bold text-[#F4EAD8] mb-1.5">{title}</h3>
      <p className="text-xs text-[#B8A48B] max-w-sm mb-6 leading-relaxed">{description}</p>
      {actionLabel && onAction && (
        <Button variant="primary" size="sm" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </div>
  );
};
