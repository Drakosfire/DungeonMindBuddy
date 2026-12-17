// Receipt-backed controls are only usable with the R6 read boundary.
// Enrollment remains the server-protected R5 decision on each page.
export function compactBuild() {
  return import.meta.env.VITE_BUILD_AUTHORING === "1" && import.meta.env.VITE_BUILD_RECEIPTS === "1";
}
