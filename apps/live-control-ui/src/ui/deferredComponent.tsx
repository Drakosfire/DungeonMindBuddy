import { Component, Suspense, createElement, lazy, useState, type ComponentProps, type ComponentType, type ReactNode } from "react";

export class ComponentLoadBoundary extends Component<{ label: string; retry: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    if (this.state.failed) return <section role="alert">
      <p>Could not load {this.props.label}.</p>
      <button type="button" onClick={this.props.retry}>Retry {this.props.label}</button>
    </section>;
    return this.props.children;
  }
}

/** Declare at module scope. Only an explicit failed-load retry replaces the child type. */
export function deferredComponent<T extends ComponentType<any>>(
  load: () => Promise<{ default: T }>, label: string,
): ComponentType<ComponentProps<T>> & { preload: () => void } {
  function createAttempt() {
    let pending: Promise<{ default: T }> | undefined;
    let resolved: T | undefined;
    const request = () => pending ??= (async () => {
      const module = await load();
      resolved = module.default;
      return module;
    })().catch(error => {
      if (current === attempt) current = createAttempt();
      throw error;
    });
    const attempt = {
      Child: lazy(request),
      preload: () => { void request().catch(() => undefined); },
      resolved: () => resolved,
    };
    return attempt;
  }
  let current = createAttempt();
  const selectChild = (key: number) => ({
    key,
    active: current,
    Child: current.resolved() ?? current.Child,
  });
  function DeferredComponent(props: ComponentProps<T>) {
    const [{ key, active, Child }, setChild] = useState(() => selectChild(0));
    return <ComponentLoadBoundary key={key} label={label} retry={() => {
      if (current === active) current = createAttempt();
      setChild(selectChild(key + 1));
    }}>
      <Suspense fallback={<p role="status">Loading {label}…</p>}>
        {createElement(Child as ComponentType<ComponentProps<T>>, props)}
      </Suspense>
    </ComponentLoadBoundary>;
  }
  return Object.assign(DeferredComponent, { preload: () => current.preload() });
}
