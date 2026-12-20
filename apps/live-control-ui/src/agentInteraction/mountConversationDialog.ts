/** Return focus before React removes either the loading dialog or the archive. */
export function mountConversationDialog(dialog: HTMLDialogElement | null) {
  if (!dialog) return;
  if (!dialog.open) dialog.showModal();
  return () => dialog.close?.();
}
