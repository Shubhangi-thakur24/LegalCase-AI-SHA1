export function getCameraSupport(isSecureContext: boolean, hasGetUserMedia: boolean): "supported" | "insecure" | "unavailable" {
  if (!isSecureContext) return "insecure";
  return hasGetUserMedia ? "supported" : "unavailable";
}

export function stopCameraStream(stream: Pick<MediaStream, "getTracks"> | null): void {
  stream?.getTracks().forEach((track) => track.stop());
}
