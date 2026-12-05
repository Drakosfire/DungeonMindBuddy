import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";

import { PeekClaim, PeekRegionProvider, PeekRegionSlot } from "./PeekRegionProvider";

function StatefulObject() {
  const [count, setCount] = useState(0);
  return <button onClick={() => setCount((value) => value + 1)}>Object state {count}</button>;
}

function Harness() {
  const [world, setWorld] = useState(true);
  const [reference, setReference] = useState(false);
  const [projection, setProjection] = useState(false);
  return (
    <PeekRegionProvider>
      <button onClick={() => setReference((value) => !value)}>Toggle reference</button>
      <button onClick={() => setProjection((value) => !value)}>Toggle projection</button>
      <PeekRegionSlot />
      <PeekClaim kind="world-object" active={world} label="World object" onDismiss={() => setWorld(false)}>
        <StatefulObject />
        <button type="button" onClick={() => setWorld(false)}>Close object</button>
      </PeekClaim>
      <PeekClaim kind="document-reference" active={reference} label="Document reference" onDismiss={() => setReference(false)}>
        <p>Reference content</p>
      </PeekClaim>
      <PeekClaim
        kind="projection"
        active={projection}
        label="Diagnostics"
        onDismiss={() => setProjection(false)}
      >
        <p>Projection content</p>
      </PeekClaim>
    </PeekRegionProvider>
  );
}

describe("PeekRegionProvider", () => {
  it("shows one highest-priority claim while retaining lower-priority mounted state", async () => {
    const user = userEvent.setup();
    render(<Harness />);

    const slot = screen.getByTestId("app-peek-region");
    await user.click(screen.getByRole("button", { name: "Object state 0" }));
    expect(slot).toHaveAttribute("data-active-peek", "world-object");

    await user.click(screen.getByRole("button", { name: "Toggle projection" }));
    expect(slot).toHaveAttribute("data-active-peek", "projection");
    expect(screen.getByText("Projection content")).toBeVisible();
    expect(screen.getByRole("button", { name: "Object state 1", hidden: true })).not.toBeVisible();

    await user.click(screen.getByRole("button", { name: "Toggle reference" }));
    expect(slot).toHaveAttribute("data-active-peek", "document-reference");
    expect(screen.getByText("Reference content")).toBeVisible();
    expect(screen.getByText("Projection content")).not.toBeVisible();

    await user.click(screen.getByRole("button", { name: "Toggle reference" }));
    expect(slot).toHaveAttribute("data-active-peek", "projection");
    await user.click(screen.getByRole("button", { name: "Toggle projection" }));
    expect(slot).toHaveAttribute("data-active-peek", "world-object");
    expect(screen.getByRole("button", { name: "Object state 1" })).toBeVisible();

    expect(slot).not.toHaveTextContent("← Back");
    await user.click(screen.getByRole("button", { name: "Close object" }));
    expect(slot).toHaveAttribute("hidden");
  });

  it("keeps ← Back for document references while world-object claims stay Back-free", async () => {
    const user = userEvent.setup();
    render(<Harness />);

    const slot = screen.getByTestId("app-peek-region");
    expect(slot).toHaveAttribute("data-active-peek", "world-object");
    expect(slot).not.toHaveTextContent("← Back");

    await user.click(screen.getByRole("button", { name: "Toggle reference" }));
    expect(slot).toHaveAttribute("data-active-peek", "document-reference");
    expect(screen.getByRole("button", { name: "← Back" })).toBeVisible();
    expect(slot).toHaveTextContent("Document reference");
  });

  it("collapses the physical slot when no claim is active", () => {
    render(
      <PeekRegionProvider>
        <PeekRegionSlot />
      </PeekRegionProvider>,
    );
    expect(screen.getByTestId("app-peek-region")).toHaveAttribute("hidden");
  });
});
