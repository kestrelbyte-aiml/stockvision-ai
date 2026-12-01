import { Component, type ErrorInfo, type ReactNode } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  errorMessage: string;
}

export class ErrorBoundary extends Component<
  ErrorBoundaryProps,
  ErrorBoundaryState
> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, errorMessage: "" };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      errorMessage: error.message || "Unexpected rendering error.",
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error("STOCKVISION UI ErrorBoundary:", error, info);
  }

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-canvas text-slate-100 flex items-center justify-center p-6">
          <div className="max-w-md w-full rounded-2xl bg-panel border border-accentRose/40 p-6 space-y-4 text-center">
            <AlertTriangle className="h-8 w-8 text-accentRose mx-auto" />
            <h1 className="text-lg font-semibold text-white">
              Terminal View Interrupted
            </h1>
            <p className="text-xs text-slate-400">{this.state.errorMessage}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="inline-flex items-center gap-2 rounded-lg bg-accentBlue hover:bg-blue-600 px-4 py-2 text-xs font-medium text-white"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Reload STOCKVISION AI
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
