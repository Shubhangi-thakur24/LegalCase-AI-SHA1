export function nextNewsIndex(current: number, count: number, direction = 1): number {
  return count ? (current + direction + count) % count : 0;
}

export function safeNewsImageUrl(value?: string | null): string | null {
  try {
    const url = new URL(value || "");
    return url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}
