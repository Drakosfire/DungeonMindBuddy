const URL_NAMESPACE_UUID = "6ba7b811-9dad-11d1-80b4-00c04fd430c8";

function uuidBytes(value: string): Uint8Array {
  return Uint8Array.from(value.replaceAll("-", "").match(/.{2}/g) ?? [], (pair) => Number.parseInt(pair, 16));
}

export async function worldTurnIdempotencyKey(worldId: string, turnId: string, kind: "turn" | "new" = "turn"): Promise<string | null> {
  try {
    const namespace = uuidBytes(URL_NAMESPACE_UUID);
    if (namespace.length !== 16) return null;
    const name = new TextEncoder().encode(`dmb-agent-${kind}:${worldId}:${turnId}`);
    const input = new Uint8Array(namespace.length + name.length);
    input.set(namespace);
    input.set(name, namespace.length);
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-1", input));
    digest[6] = (digest[6]! & 0x0f) | 0x50;
    digest[8] = (digest[8]! & 0x3f) | 0x80;
    const hex = Array.from(digest.slice(0, 16), (byte) => byte.toString(16).padStart(2, "0")).join("");
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  } catch {
    return null;
  }
}
