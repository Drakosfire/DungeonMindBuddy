import { fireEvent, screen } from "@testing-library/react";

export function chooseAdventure(id: string, trigger = screen.getByLabelText("Load Adventure")) {
  fireEvent.click(trigger);
  const dialog = screen.getByRole("dialog", { name: "Saved adventures" });
  const row = Array.from(dialog.querySelectorAll<HTMLButtonElement>("button[data-document-id]"))
    .find(button => button.dataset.documentId === id);
  if (!row) throw new Error(`No saved adventure with ID ${id}`);
  fireEvent.click(row);
}
