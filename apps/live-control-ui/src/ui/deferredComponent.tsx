import { Component, Suspense, createElement, lazy, useState, type ComponentProps, type ComponentType, type ReactNode } from "react";

class DeferredLoadError extends Error {}

export class ComponentLoadBoundary extends Component<{
  label: string;
  retry: () => void;
  reloadAfterLoadFailure?: boolean;
  fallbackActions?: ReactNode;
  wrapFallback?: (content: ReactNode) => ReactNode;
  children: ReactNode;
}, { failed: boolean; loadFailure: boolean }> {
  state = { failed: false, loadFailure: false };
  static getDerivedStateFromError(error: unknown) {
    return { failed: true, loadFailure: error instanceof DeferredLoadError };
  }
  render() {
    if (!this.state.failed) return this.props.children;
    const failure = <section role="alert">
      {this.props.fallbackActions}
      <p>Could not load {this.props.label}.</p>
      <button type="button" onClick={this.props.retry}>Retry {this.props.label}</button>
      {this.props.reloadAfterLoadFailure && this.state.loadFailure && <>
        <p>If Buddy was updated, reload this page to get the current version.</p>
        <button type="button" onClick={() => window.location.reload()}>Reload page</button>
      </>}
    </section>;
    return this.props.wrapFallback ? this.props.wrapFallback(failure) : failure;
  }
}

/** Declare at module scope. Only an explicit failed-load retry replaces the child type. */
export function deferredComponent<T extends ComponentType<any>>(
  load: () => Promise<{ default: T }>, label: string, options?: {
    reloadAfterLoadFailure: boolean;
    loadingFallback?: (props: ComponentProps<T>) => ReactNode;
    wrapFallback?: (content: ReactNode, props: ComponentProps<T>) => ReactNode;
    fallbackActions?: (props: ComponentProps<T>) => ReactNode;
  },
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
      if (!options?.reloadAfterLoadFailure) throw error;
      throw new DeferredLoadError(error instanceof Error ? error.message : String(error), { cause: error });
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
    const actions = options?.fallbackActions?.(props);
    const wrap = options?.wrapFallback;
    const wrapFallback = wrap && ((content: ReactNode) => wrap(content, props));
    const loading = <>{actions}{options?.loadingFallback?.(props) ?? <p role="status">Loading {label}…</p>}</>;
    return <ComponentLoadBoundary wrapFallback={wrapFallback} key={key} fallbackActions={actions} label={label} reloadAfterLoadFailure={options?.reloadAfterLoadFailure} retry={() => {
      if (current === active) current = createAttempt();
      setChild(selectChild(key + 1));
    }}>
      <Suspense fallback={wrapFallback ? wrapFallback(loading) : loading}>
        {createElement(Child as ComponentType<ComponentProps<T>>, props)}
      </Suspense>
    </ComponentLoadBoundary>;
  }
  return Object.assign(DeferredComponent, { preload: () => current.preload() });
}
