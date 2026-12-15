import { afterEach, expect, it } from "vitest";
import { forgetHomeBuildPage, homeDestination, readHomeContinuation, rememberHomeContinuation } from "./homeContinuation";

afterEach(() => localStorage.clear());

it("remembers the exact Adventure separately for each signed-in account", () => {
  const href = homeDestination("/adventure?world=elderwyld&mode=run&run=run-a&card=scene%3Agate", "elderwyld");
  expect(href).toBe("/adventure?world=elderwyld&mode=run&run=run-a&card=scene%3Agate");
  rememberHomeContinuation("owner-a", "Elderwyld", href!);
  expect(readHomeContinuation("owner-a")).toEqual({ worldId: "elderwyld", worldName: "Elderwyld", href });
  expect(readHomeContinuation("owner-b")).toBeNull();
});

it("keeps exact Build documents and ignores Home, review links and foreign destinations", () => {
  expect(homeDestination("/build?world=elderwyld&documentId=page-a#preview", "elderwyld"))
    .toBe("/build?world=elderwyld&documentId=page-a");
  expect(homeDestination("/", "elderwyld")).toBeNull();
  expect(homeDestination("/adventure?mode=run&run=run-a&review=1", "elderwyld")).toBeNull();
  expect(homeDestination("/build?world=another-world", "elderwyld")).toBeNull();
  expect(homeDestination("//example.com/build", "elderwyld")).toBeNull();
});

it.each([
  "/combat?world=elderwyld&encounter=encounter-a",
  "/ingest?world=elderwyld&extractionRunId=review-a&sourceArtifactId=source-a",
  "/statblock?world=elderwyld&draft=creature-a&revision=rev-a",
])("keeps the workspace target in %s", location => {
  expect(homeDestination(location, "elderwyld")).toBe(location);
});

it("removes only the deleted Build Page from the matching account and World", () => {
  const href = "/build?world=w&documentId=a&pdf=book";
  rememberHomeContinuation("owner", "Willow", href);
  forgetHomeBuildPage("other", "w", "a");
  forgetHomeBuildPage("owner", "other", "a");
  forgetHomeBuildPage("owner", "w", "b");
  expect(readHomeContinuation("owner")?.href).toBe(href);
  forgetHomeBuildPage("owner", "w", "a");
  expect(readHomeContinuation("owner")).toEqual({worldName:"Willow", worldId:"w", href:"/build?world=w&pdf=book"});
  const adventure = "/adventure?world=w&documentId=a";
  rememberHomeContinuation("owner", "Willow", adventure);
  forgetHomeBuildPage("owner", "w", "a");
  expect(readHomeContinuation("owner")?.href).toBe(adventure);
});
