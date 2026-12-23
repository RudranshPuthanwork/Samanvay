import { Component, type ErrorInfo, type ReactNode } from "react";

interface BoundaryProps {
  children: ReactNode;
  /** What to show instead. Gets the cause and a way to try again. */
  fallback: (cause: string, retry: () => void) => ReactNode;
}

/** Keeps a drawing fault in one place. The mission itself runs elsewhere and carries on. */
class ErrorBoundary extends Component<BoundaryProps, { message: string | null }> {
  override state = { message: null };

  static getDerivedStateFromError(error: Error) {
    return { message: error.message };
  }

  override componentDidCatch(error: Error, info: ErrorInfo) {
    console.error(error, info.componentStack);
  }

  override render() {
    if (this.state.message === null) return this.props.children;
    return this.props.fallback(this.state.message, () => this.setState({ message: null }));
  }
}

/** One panel. When it fails, the rest of the console stays. */
export function Panel({ name, children }: { name: string; children: ReactNode }) {
  return (
    <ErrorBoundary
      fallback={(cause, retry) => (
        <div role="alert" className="p-3 text-xs text-safety">
          The {name} stopped drawing. Cause: {cause}{" "}
          <button type="button" className="button" onClick={retry}>
            Try again
          </button>
        </div>
      )}
    >
      {children}
    </ErrorBoundary>
  );
}

/** The whole console, as the last line of defence. */
export function Page({ children }: { children: ReactNode }) {
  return (
    <ErrorBoundary
      fallback={(cause) => (
        <main className="p-6 text-sm text-ink" role="alert">
          <h1 className="text-xl font-semibold">The console stopped drawing</h1>
          <p className="mt-2 text-ink-2">Reload to carry on. Cause: {cause}</p>
          <button type="button" className="button mt-4" onClick={() => window.location.reload()}>
            Reload
          </button>
        </main>
      )}
    >
      {children}
    </ErrorBoundary>
  );
}
