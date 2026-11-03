import React from 'react';
import { Spinner } from './Spinner';

export const LoadingScreen: React.FC<{ message?: string }> = ({
  message = 'Loading FindNest...',
}) => {
  return (
    <div className="fixed inset-0 z-50 flex flex-col items-center justify-center bg-[#FAF8F1]">
      <div className="flex items-center justify-center w-16 h-16 rounded-2xl bg-[#174D3C] text-[#C8F169] mb-4 shadow-lg animate-pulse">
        <span className="text-2xl font-black tracking-tight">FN</span>
      </div>
      <Spinner size="lg" className="text-[#174D3C] mb-3" />
      <p className="text-sm font-medium text-[#252B27]">{message}</p>
    </div>
  );
};
