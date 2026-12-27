// Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
// SPDX-License-Identifier: AGPL-3.0-only
import { Component, type ErrorInfo, type ReactNode } from "react";

type Props = {
  label?: string;
  resetKey?: string;
  children: ReactNode;
};

type State = {
  failed: boolean;
};

export class ErrorBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo): void {
    // Keep stack traces and internal error details out of the rendered UI.
  }

  componentDidUpdate(previous: Props, previousState: State): void {
    // Recover on navigation without remounting healthy views during a note handoff.
    if (previousState.failed && previous.resetKey !== this.props.resetKey) {
      this.handleRetry();
    }
  }

  private readonly handleRetry = () => {
    this.setState({ failed: false });
  };

  render() {
    if (!this.state.failed) {
      return this.props.children;
    }
    const label = this.props.label || "this view";
    return (
      <section className="panel" role="alert" aria-live="assertive">
        <h2>Could not render {label}</h2>
        <p>
          A display or network error interrupted this section. Your confirmed server state is safe;
          retry this section or reload the page.
        </p>
        <div className="action-row">
          <button type="button" className="button button-primary" onClick={this.handleRetry}>
            Retry section
          </button>
          <button
            type="button"
            className="button button-secondary"
            onClick={() => window.location.reload()}
          >
            Reload page
          </button>
        </div>
      </section>
    );
  }
}
