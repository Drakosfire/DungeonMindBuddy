import { expect, it, vi } from "vitest";
import { createGraphObjectSearch } from "./graphObjectSearch";

it("indexes only once across typing, clearing and reopening, with stable alias ranks", () => {
  const rows = ["West Mill", "Millstone", "A / Mill", "Old Mill", "Mill"];
  const fields = vi.fn((text: string) => ({ names: text.split(" / "), text }));
  const search = createGraphObjectSearch(rows, fields, true);
  expect(search(" ")).toBe(rows);
  expect(fields).not.toHaveBeenCalled();
  expect(search(" mill ")).toEqual(["A / Mill", "Mill", "Millstone", "West Mill", "Old Mill"]);
  expect(search("")).toBe(rows);
  expect(search("MILLs")).toEqual(["Millstone"]);
  expect(fields).toHaveBeenCalledTimes(rows.length);
});

it("leaves canvas IDs and types searchable without promoting them above exact names", () => {
  const search = createGraphObjectSearch(["Old Mill", "Millstone", "Mill"], name => ({
    text: name + " place entity:mill", names: [name],
  }));
  expect(search("mill")).toEqual(["Mill", "Old Mill", "Millstone"]);
  expect(search("entity:mill")).toHaveLength(3);
  expect(search("place")).toHaveLength(3);
});

it("only searches hidden IDs when the picker includes them", () => {
  const rows = ["Old Mill", "House"];
  const search = (picker: boolean) => createGraphObjectSearch(rows, text => ({
    text, names: [text], exactId: picker && text === "House" ? "Mill" : undefined,
  }), true);
  expect(search(false)("mill")).toEqual(["Old Mill"]);
  expect(search(true)("mill")).toEqual(["House", "Old Mill"]);
});

it.each([false, true])("preserves catalog order across narrowing, edits and clearing (prefixes %s)", rank => {
  const rows = ["Old Mill", "Mi / West Mill", "Millstone", "Hill", "House", "Mill"];
  const fields = (text: string) => ({
    text, names: text.split(" / "), exactId: text === "House" ? "id:mill" : undefined,
  });
  const search = createGraphObjectSearch(rows, fields, rank);
  for (const query of ["mi", " MIL ", "mill", "id:mill", "id:mill-x", "id:mill-xy", "ill", "hill", "", "old", "mi"]) {
    expect(search(query)).toEqual(createGraphObjectSearch(rows, fields, rank)(query));
  }
});
