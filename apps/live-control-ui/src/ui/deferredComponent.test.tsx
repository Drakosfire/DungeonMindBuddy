import { act, fireEvent, render, screen } from "@testing-library/react";
import { useState, type ComponentType } from "react";
import { describe, expect, it, vi } from "vitest";
import { deferredComponent } from "./deferredComponent";

function Counter({ label }: { label: string }) {
  const [count, setCount] = useState(0);
  return <button onClick={() => setCount(value => value + 1)}>{label} {count}</button>;
}

describe("deferred renderer ownership", () => {
  it("lets a pending fallback close without mounting late content", async () => {
    const child = vi.fn(Counter);
    let finish!: () => void;
    const Deferred = deferredComponent(() => new Promise<{ default: typeof Counter }>(resolve => {
      finish = () => resolve({ default: child });
    }), "history", {
      reloadAfterLoadFailure: false,
      wrapFallback: (content, props) => <section>{content}<button onClick={() => view.unmount()}>{props.label}</button></section>,
    });
    const view = render(<Deferred label="Close history" />);
    expect(screen.getByRole("status")).toHaveTextContent("Loading history");
    expect(screen.getByRole("button", { name: "Close history" })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "Close history" }));
    await act(async () => finish());
    expect(child).not.toHaveBeenCalled();
    render(<Deferred label="History" />);
    expect(screen.getByRole("button", { name: "History 0" })).toBeVisible();
  });

  it("reuses a preloaded module on repeated visits without showing the fallback", async () => {
    const load = vi.fn(async () => ({ default: Counter }));
    const Deferred = deferredComponent(load, "tool");
    Deferred.preload();
    Deferred.preload();
    const first = render(<Deferred label="first" />);
    await screen.findByRole("button", { name: "first 0" });
    first.unmount();
    render(<Deferred label="return" />);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "return 0" })).toBeInTheDocument();
    expect(load).toHaveBeenCalledTimes(1);
  });

  it("loads only when mounted, preserves props and child state through parent rerenders", async () => {
    const load = vi.fn(async () => ({ default: Counter }));
    const Deferred = deferredComponent(load, "tool");
    expect(load).not.toHaveBeenCalled();
    const view = render(<Deferred label="first" />);
    fireEvent.click(await screen.findByRole("button", { name: "first 0" }));
    view.rerender(<Deferred label="updated" />);
    expect(screen.getByRole("button", { name: "updated 1" })).toBeInTheDocument();
    expect(load).toHaveBeenCalledTimes(1);
  });

  it("keeps surrounding draft owners mounted while code is pending", async () => {
    let resolve!: (value: { default: ComponentType<{ label: string }> }) => void;
    const Deferred = deferredComponent(() => new Promise(done => { resolve = done; }), "Plan");
    function Host() {
      const [draft, setDraft] = useState("");
      return <><input aria-label="Draft" value={draft} onChange={event => setDraft(event.target.value)} /><Deferred label="ready" /></>;
    }
    render(<Host />);
    expect(screen.getByRole("status")).toHaveTextContent("Loading Plan…");
    fireEvent.change(screen.getByLabelText("Draft"), { target: { value: "Retained" } });
    resolve({ default: Counter });
    await screen.findByRole("button", { name: "ready 0" });
    expect(screen.getByLabelText("Draft")).toHaveValue("Retained");
  });

  it("offers a page reload for primary route load failures and keeps the local retry", async () => {
    const errorLog = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      const load = vi.fn<() => Promise<{ default: typeof Counter }>>()
        .mockRejectedValueOnce(new TypeError("Failed to fetch dynamically imported module"))
        .mockResolvedValueOnce({ default: Counter });
      const Deferred = deferredComponent(load, "Build", {
        reloadAfterLoadFailure: true,
        fallbackActions: props => <button>Close {props.label}</button>,
        wrapFallback: content => <aside>{content}</aside>,
      });
      render(<Deferred label="recovered" />);
      expect(screen.getByRole("button", { name: "Close recovered" })).toBeVisible();
      const reload = await screen.findByRole("button", { name: "Reload page" });
      expect(reload).toBeVisible();
      expect(screen.getByRole("complementary")).toContainElement(reload);
      expect(screen.getByRole("button", { name: "Close recovered" })).toBeVisible();
      expect(load).toHaveBeenCalledTimes(1);
      fireEvent.click(screen.getByRole("button", { name: "Retry Build" }));
      await screen.findByRole("button", { name: "recovered 0" });
      expect(screen.queryByRole("button", { name: "Reload page" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Close recovered" })).toBeNull();
      expect(load).toHaveBeenCalledTimes(2);
    } finally { errorLog.mockRestore(); }
  });

  it("does not offer a page reload for errors rendering an already loaded route", async () => {
    const errorLog = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      const Deferred = deferredComponent(async () => ({ default: () => {
        throw new Error("Render failed");
      } }), "Build", { reloadAfterLoadFailure: true });
      render(<Deferred />);
      await screen.findByRole("button", { name: "Retry Build" });
      expect(screen.queryByRole("button", { name: "Reload page" })).not.toBeInTheDocument();
    } finally { errorLog.mockRestore(); }
  });

  it("retries a failed child load without replacing its surrounding owner", async () => {
    const errorLog = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      const load = vi.fn<() => Promise<{ default: typeof Counter }>>()
        .mockRejectedValueOnce(new Error("Unavailable chunk"))
        .mockResolvedValueOnce({ default: Counter });
      const Deferred = deferredComponent(load, "Play");
      function Host() {
        const [draft, setDraft] = useState("");
        return <><input aria-label="Draft" value={draft} onChange={event => setDraft(event.target.value)} /><Deferred label="recovered" /></>;
      }
      render(<Host />);
      const retry = await screen.findByRole("button", { name: "Retry Play" });
      expect(screen.queryByRole("button", { name: "Reload page" })).not.toBeInTheDocument();
      fireEvent.change(screen.getByLabelText("Draft"), { target: { value: "Keep pending work" } });
      fireEvent.click(retry);
      await screen.findByRole("button", { name: "recovered 0" });
      expect(screen.getByLabelText("Draft")).toHaveValue("Keep pending work");
      expect(load).toHaveBeenCalledTimes(2);
    } finally { errorLog.mockRestore(); }
  });
});
