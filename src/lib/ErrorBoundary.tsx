import { Component, type ErrorInfo, type ReactNode } from "react";

/** Keeps a drawing fault from blanking the screen. The mission runs on the server either way. */
export class ErrorBoundary extends Component<{ children: ReactNode }, { message: string | null }> {
  override state = { message: null };

  static getDerivedStateFromError(error: Error) {
    return { message: error.message };
  }

  override componentDidCatch(error: Error, info: ErrorInfo) {
    console.error(error, info.componentStack);
  }

  override render() {
    if (this.state.message === null) return this.props.children;
    return (
      <main className="p-6 text-sm text-ink" role="alert">
        <h1 className="text-xl font-semibold">The console stopped drawing</h1>
        <p className="mt-2 text-ink-2">
          The mission is still running on the server. Reload to reconnect. Cause: {this.state.message}
        </p>
        <button type="button" className="button mt-4" onClick={() => window.location.reload()}>
          Reload
        </button>
      </main>
    );
  }
}
