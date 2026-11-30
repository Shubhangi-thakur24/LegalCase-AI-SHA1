import { useMemo } from "react";

export function useAvatarSrc(avatarUrl?: string | null): string | undefined {
  return useMemo(() => {
    if (!avatarUrl) return undefined;
    if (
      avatarUrl.startsWith("http://") ||
      avatarUrl.startsWith("https://") ||
      avatarUrl.startsWith("data:") ||
      avatarUrl.startsWith("/")
    ) {
      return avatarUrl;
    }
    return undefined;
  }, [avatarUrl]);
}

export default useAvatarSrc;
