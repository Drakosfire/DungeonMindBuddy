/** Disjoint from the legacy pending and retained namespaces. */
export function requestBackupPrefix(worldId: string): string {
  return `dmb:world-request-backup:v1:${encodeURIComponent(worldId)}:`;
}

export function requestBackupKey(worldId: string, turnId: string): string {
  return `${requestBackupPrefix(worldId)}${turnId}`;
}
