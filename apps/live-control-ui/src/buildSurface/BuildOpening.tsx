export function BuildOpening({ testId }: { testId?: string }) {
  return <main className="app-status" data-testid={testId} role="status"><p>Opening page…</p></main>;
}
