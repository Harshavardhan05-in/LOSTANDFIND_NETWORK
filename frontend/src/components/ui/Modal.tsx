import React from 'react';
import * as DialogPrimitive from '@radix-ui/react-dialog';
import { X } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface ModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title?: string;
  description?: string;
  children: React.ReactNode;
  className?: string;
}

export const Modal: React.FC<ModalProps> = ({
  open,
  onOpenChange,
  title,
  description,
  children,
  className,
}) => {
  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-[#12080D]/70 backdrop-blur-md transition-opacity duration-200" />
        <DialogPrimitive.Content
          className={cn(
            'fixed left-1/2 top-1/2 z-50 w-full max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-2xl bg-[#351C2B] border border-[#A77A67]/45 p-6 sm:p-8 shadow-[0_25px_60px_-15px_rgba(20,10,16,0.85)] focus:outline-none text-[#DCC5A3]',
            className
          )}
        >
          <div className="flex items-center justify-between pb-4 border-b border-[#A77A67]/20">
            <div>
              {title && (
                <DialogPrimitive.Title className="text-xl font-serif font-bold text-[#F4EAD8]">
                  {title}
                </DialogPrimitive.Title>
              )}
              {description && (
                <DialogPrimitive.Description className="text-xs text-[#B8A48B] mt-1 leading-relaxed">
                  {description}
                </DialogPrimitive.Description>
              )}
            </div>
            <DialogPrimitive.Close className="rounded-xl p-2 text-[#A77A67] hover:bg-[#512638] hover:text-[#E9C68A] transition-colors">
              <X className="w-5 h-5" />
            </DialogPrimitive.Close>
          </div>
          <div className="mt-4">{children}</div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
};
