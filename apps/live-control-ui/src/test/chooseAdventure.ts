import { fireEvent, screen, waitFor } from "@testing-library/react";

export async function chooseAdventure(id: string, trigger = screen.getByLabelText("Load Adventure")) {
  fireEvent.click(trigger);
  const dialog = screen.getByRole("dialog", { name: "Saved adventures" });
  const matchingRow = () => Array.from(dialog.querySelectorAll<HTMLButtonElement>("button[data-document-id]"))
    .find(button => button.dataset.documentId === id);
  const row = matchingRow() ?? await waitFor(() => {
    const match = matchingRow();
    if (!match) throw new Error(`No saved adventure with ID ${id}`);
    return match;
  });
  fireEvent.click(row);
}
