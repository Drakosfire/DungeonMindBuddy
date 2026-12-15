import {cleanup, fireEvent, render, screen} from "@testing-library/react";
import {afterEach, expect, it} from "vitest";
import {PdfStatblockCandidate} from "./PdfStatblockCandidate";

afterEach(cleanup);
const locator = {source_revision_id:"srev:test",content_sha256:"a".repeat(64),page:5,left:0,top:0,right:1,bottom:1};

it("previews labeled fields with the source page", () => {
  render(<PdfStatblockCandidate locator={locator} text={"Bed Dragon Wyrmling\nMedium dragon, lawful evil\nArmor Class 1 6\nHit Points 75\nSTR DEX CON INT WIS CHA\n19 14 17 8 8 4"} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getByText("Page 5 · srev:test")).toBeInTheDocument();
  expect(screen.getByText("16")).toBeInTheDocument();
  expect(screen.getByText("75")).toBeInTheDocument();
});

it("asks for a narrower capture when multiple statblocks are present", () => {
  render(<PdfStatblockCandidate locator={locator} text={"Armor Class 16\nHit Points 75\nArmor Class 12\nHit Points 55"} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getByText(/Select a region containing a creature type/)).toBeInTheDocument();
  expect(screen.queryByText("16")).toBeNull();
});

it("reads the six printed scores without treating modifiers as scores", () => {
  const text = "Bed Dragon Wyrmling\nMedium dragon, lawful evil\nArmor Class 16\nHit Points 75\nSTR DEX CON INT WIS CHA\n19 (+4) 14 (+2) 17 (+3) 8 (-1) 8 (-1) 4 (-3)";
  render(<PdfStatblockCandidate locator={locator} text={text} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getAllByRole("definition").map(item => item.textContent)).toEqual(
    ["16", "75", "19", "14", "17", "8", "8", "4"],
  );
});

it("reads DeepSeek OCR 2 ability scores emitted as an HTML table", () => {
  const text = [
    "Bed Dragon Wyrmling",
    "Medium dragon, lawful evil",
    "Armor Class 16",
    "Hit Points 75 (10d8 + 30)",
    "<table><tr><td>STR</td><td>DEX</td><td>CON</td><td>INT</td><td>WIS</td><td>CHA</td></tr><tr><td>19(+4)</td><td>14(+2)</td><td>17(+3)</td><td>8(-1)</td><td>8(-1)</td><td>4(-3)</td></tr></table>",
  ].join("\n");
  render(<PdfStatblockCandidate locator={locator} text={text} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getByText("Page 5 · srev:test")).toBeInTheDocument();
  expect(screen.getAllByRole("definition").map(item => item.textContent)).toEqual(
    ["16", "75 (10d8 + 30)", "19", "14", "17", "8", "8", "4"],
  );
});

it("keeps pretty-printed HTML table cells within their ability-score rows", () => {
  const text = [
    "Bed Dragon Wyrmling",
    "Medium dragon, lawful evil",
    "Armor Class 16",
    "Hit Points 75",
    "<table><tr>",
    "<td>STR</td>", "<td>DEX</td>", "<td>CON</td>", "<td>INT</td>", "<td>WIS</td>", "<td>CHA</td>",
    "</tr><tr>",
    "<td>19</td>", "<td>14</td>", "<td>17</td>", "<td>8</td>", "<td>8</td>", "<td>4</td>",
    "</tr></table>",
  ].join("\n");
  render(<PdfStatblockCandidate locator={locator} text={text} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getAllByRole("definition").map(item => item.textContent)).toEqual(
    ["16", "75", "19", "14", "17", "8", "8", "4"],
  );
});

it("omits an incomplete ability row", () => {
  const text = "Bed Dragon Wyrmling\nMedium dragon, lawful evil\nArmor Class 16\nHit Points 75\nSTR DEX CON INT WIS CHA\n19 14 17 8 8";
  render(<PdfStatblockCandidate locator={locator} text={text} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getByText(/Select a region containing a creature type/)).toBeInTheDocument();
  expect(screen.queryByText("16")).toBeNull();
  expect(screen.queryByText("75")).toBeNull();
});

it("keeps printed rules sections separate without rewriting them", () => {
  const text = [
    "Bed Dragon Wyrmling", "Medium dragon, lawful evil", "Armor Class 16", "Hit Points 75", "STR DEX CON INT WIS CHA", "19 14 17 8 8 4", "Actions", "Bite. First line.",
    "  Second line.", "Lair Actions", "The floor shifts.", "Lair Actions (Cont.)",
    "The ceiling shifts.", "Regional Effects", "Fog gathers.",
  ].join("\n");
  render(<PdfStatblockCandidate locator={locator} text={text} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getByText("Actions · captured text").nextElementSibling?.textContent).toBe("Bite. First line.\n  Second line.");
  expect(screen.getByText("Lair Actions · captured text").nextElementSibling?.textContent).toBe("The floor shifts.");
  expect(screen.getByText("Lair Actions (Cont.) · captured text").nextElementSibling?.textContent).toBe("The ceiling shifts.");
  expect(screen.getByText("Regional Effects · captured text").nextElementSibling?.textContent).toBe("Fog gathers.");
});

it("keeps PDF.js split digits inside their printed score cells", () => {
  const text = "Bed Dragon Wyrmling\nMedium dragon, lawful evil\nArmor Class 16\nHit Points 75\nSTR DEX CON INT WIS CHA\n1 9(+4) 1 4(+2) 1 7(+3) 8(-1 ) 8(-1 ) 4(-3)";
  render(<PdfStatblockCandidate locator={locator} text={text} />);
  fireEvent.click(screen.getByRole("button", { name: "Preview statblock fields" }));
  expect(screen.getAllByRole("definition").map(item => item.textContent)).toEqual(
    ["16", "75", "19", "14", "17", "8", "8", "4"],
  );
});

it("shows the printed HP and dice formula together even when they disagree", () => {
  render(<PdfStatblockCandidate locator={locator} text={"Grotesque Tree\nHuge plant, unaligned\nArmor Class 11\nHit Points 18 (2d10+6)\nSTR DEX CON INT WIS CHA\n17 9 15 7 10 10"} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getByText("18 (2d10+6)")).toBeInTheDocument();
});

it("rejoins split PDF digits within the HP formula", () => {
  render(<PdfStatblockCandidate locator={locator} text={"Bed Dragon Wyrmling\nMedium dragon, lawful evil\nArmor Class 16\nHit Points 75 (1 0d8 + 30)\nSTR DEX CON INT WIS CHA\n19 14 17 8 8 4"} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getByText("75 (10d8 + 30)")).toBeInTheDocument();
});

it("does not combine isolated armor and hit-point entries into one statblock", () => {
  render(<PdfStatblockCandidate locator={locator} text={"Workshop notes\nArmor Class 11\nHit Points 39\nThe text describes an unrelated object."} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getByText(/Select a region containing a creature type/)).toBeInTheDocument();
  expect(screen.queryByText("11")).toBeNull();
  expect(screen.queryByText("39")).toBeNull();
});

it("does not combine fields when the capture contains multiple creature headings", () => {
  const text = [
    "Grotesque Tree", "Huge plant, unaligned", "A second creature appears below.",
    "Meatling", "Medium aberration, chaotic evil", "Armor Class 11", "Hit Points 39",
    "STR DEX CON INT WIS CHA", "17 9 15 7 10 10",
  ].join("\n");
  render(<PdfStatblockCandidate locator={locator} text={text} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.getByText(/Select a region containing a creature type/)).toBeInTheDocument();
  expect(screen.queryByText("11")).toBeNull();
  expect(screen.queryByText("39")).toBeNull();
});

it("does not offer a statblock preview for a captured name table", () => {
  render(<PdfStatblockCandidate locator={locator} text={`Male Villager Names
1d12 Name Notes
1 Ryan Burke
2 Adam Campbell
3 Logan Hunt`} />);
  expect(screen.queryByRole("button", {name:"Preview statblock fields"})).toBeNull();
  expect(screen.queryByRole("region", {name:"Extracted statblock fields"})).toBeNull();
});

it("recognizes a single OCR substitution in size when the mechanics agree", () => {
  const text = "Example tree\nHuqe plant, unaligned\nArmor Class 11\nHit Points 39\nSTR DEX CON INT WIS CHA\n17 9 15 7 10 10";
  const preview = (value: string) => <PdfStatblockCandidate requireComplete locator={locator} text={value} />;
  const view = render(preview(text));
  const button = () => screen.queryByRole("button", {name:"Preview statblock fields"});
  expect(button()).toBeInTheDocument();
  view.rerender(preview(text + "\nSmell the flowers, then move away."));
  expect(button()).toBeInTheDocument();
  view.rerender(preview(text.replace("Hit Points 39\n", "")));
  expect(button()).toBeNull();
});

it("does not discard escaped source text when checking a score row", () => {
  const text = "Moss Giant\nLarge giant, neutral\nArmor Class 14\nHit Points 59\nSTR DEX CON INT WIS CHA\n17 9 15 7 10 10 &lt;uncertain&gt;";
  render(<PdfStatblockCandidate locator={locator} text={text} />);
  fireEvent.click(screen.getByRole("button", {name:"Preview statblock fields"}));
  expect(screen.queryAllByRole("definition")).toHaveLength(0);
  expect(screen.getByText(/Select a region containing/)).toBeInTheDocument();
});

it("does not borrow unrelated numbers across a large blank gap", () => {
  const text = "Moss Giant\nLarge giant, neutral\nArmor Class 14\nHit Points 59\nSTR DEX CON INT WIS CHA\n\n\n\n\n\n17 9 15 7 10 10";
  render(<PdfStatblockCandidate requireComplete locator={locator} text={text} />);
  expect(screen.queryByRole("button", {name:"Preview statblock fields"})).toBeNull();
});
