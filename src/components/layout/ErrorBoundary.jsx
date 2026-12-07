import { Component } from 'react';
import ErrorState from '@/components/ui/ErrorState';

/**
 * Top-level React ErrorBoundary rendering a safe ErrorState fallback
 * without exposing raw component stack traces to end users.
 */
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error) {
    if (import.meta.env.DEV) {
      console.error('Unhandled UI rendering error:', error);
    }
  }

  handleReset = () => {
    this.setState({ hasError: false });
    window.location.reload();
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-dvh items-center justify-center bg-[var(--color-background)] p-6">
          <div className="w-full max-w-md">
            <ErrorState
              title="Unable to render this view"
              description="An unexpected interface error occurred. Reload the page to continue."
              onRetry={this.handleReset}
              retryLabel="Reload application"
            />
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
