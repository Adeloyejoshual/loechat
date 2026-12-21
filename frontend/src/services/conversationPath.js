const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

export function conversationIdFromPath(pathname) {
  const segments = String(pathname || "/").split("/").filter(Boolean);
  if (segments.length !== 1 || !UUID_PATTERN.test(segments[0])) return null;
  return segments[0];
}

export function conversationPath(conversationId = null) {
  return conversationId && UUID_PATTERN.test(conversationId)
    ? `/${conversationId}`
    : "/";
}
