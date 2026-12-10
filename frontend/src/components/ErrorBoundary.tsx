import { Component, ReactNode } from "react";
import { Button, ErrorState } from "./ui";

export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidCatch(error: unknown) { console.error("UI error boundary caught:", error); }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="mx-auto max-w-md pt-24">
        <ErrorState message="This page hit an unexpected problem. Your data is safe." />
        <div className="flex justify-center"><Button onClick={() => location.assign("/")}>Back to dashboard</Button></div>
      </div>
    );
  }
}
