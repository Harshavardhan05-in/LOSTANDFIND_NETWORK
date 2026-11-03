import React, { Component, ErrorInfo, ReactNode } from 'react';
import { Button } from './Button';

interface Props {
  children?: ReactNode;
}

interface State {
  hasError: boolean;
  error?: Error;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('ErrorBoundary caught an error:', error, errorInfo);
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-[#FAF8F1] p-4">
          <div className="max-w-md w-full bg-white rounded-2xl p-8 border border-gray-100 shadow-xl text-center">
            <div className="w-12 h-12 bg-[#FF795E]/10 text-[#FF795E] rounded-xl flex items-center justify-center mx-auto mb-4 font-bold text-xl">
              !
            </div>
            <h2 className="text-xl font-bold text-[#252B27] mb-2">Something went wrong</h2>
            <p className="text-sm text-gray-500 mb-6">
              An unexpected application error occurred. We've logged this event for investigation.
            </p>
            <Button
              variant="primary"
              className="w-full"
              onClick={() => window.location.reload()}
            >
              Refresh Application
            </Button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
