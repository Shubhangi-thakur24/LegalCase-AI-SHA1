import { useEffect, useRef, useState } from "react";
import { Camera, Check, RotateCcw, X } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { AnimatedWorkingIcon } from "@/components/ui/States";
import { getCameraSupport, stopCameraStream } from "@/utils/cameraSupport";

function cameraFailureMessage(error: unknown): string {
  if (error instanceof DOMException && error.name === "NotAllowedError") {
    return "Camera permission was denied. Allow camera access in your browser settings or choose a file instead.";
  }
  if (error instanceof DOMException && error.name === "NotFoundError") {
    return "No camera was found on this device. Choose a file instead.";
  }
  if (error instanceof DOMException && error.name === "NotReadableError") {
    return "The camera is unavailable or in use by another application. Close it there and try again.";
  }
  return "The camera could not be started. Check browser permissions or choose a file instead.";
}

export function CaseCameraCapture({
  disabled = false,
  onConfirm,
  onFallback,
}: {
  disabled?: boolean;
  onConfirm: (file: File) => void;
  onFallback?: () => void;
}) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const requestId = useRef(0);
  const [streamActive, setStreamActive] = useState(false);
  const [starting, setStarting] = useState(false);
  const [candidate, setCandidate] = useState<File | null>(null);
  const [candidateUrl, setCandidateUrl] = useState("");
  const [error, setError] = useState("");
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    if (!streamActive || !videoRef.current || !streamRef.current) return;
    videoRef.current.srcObject = streamRef.current;
    void videoRef.current.play().catch(() => setError("The live preview could not start. Close the camera and try again."));
  }, [streamActive]);

  useEffect(() => {
    if (!candidate) {
      setCandidateUrl("");
      return;
    }
    const url = URL.createObjectURL(candidate);
    setCandidateUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [candidate]);

  const stopCamera = () => {
    requestId.current += 1;
    stopCameraStream(streamRef.current);
    streamRef.current = null;
    setStreamActive(false);
    setStarting(false);
  };

  useEffect(() => () => {
    requestId.current += 1;
    stopCameraStream(streamRef.current);
    streamRef.current = null;
  }, []);

  const startCamera = async () => {
    setError("");
    setUnavailable(false);
    const support = getCameraSupport(
      window.isSecureContext,
      typeof navigator.mediaDevices?.getUserMedia === "function"
    );
    if (support !== "supported") {
      setUnavailable(true);
      setError(
        support === "insecure"
          ? "Live camera access requires a secure browser context. Use an HTTPS page or choose a file."
          : "This browser does not support live camera access. Choose an image file instead."
      );
      return;
    }
    const currentRequest = ++requestId.current;
    setStarting(true);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: "environment" } },
        audio: false,
      });
      if (currentRequest !== requestId.current) {
        stopCameraStream(stream);
        return;
      }
      streamRef.current = stream;
      setStreamActive(true);
      setCandidate(null);
    } catch (cause) {
      if (currentRequest === requestId.current) setError(cameraFailureMessage(cause));
    } finally {
      if (currentRequest === requestId.current) setStarting(false);
    }
  };

  const capture = () => {
    const video = videoRef.current;
    if (!video?.videoWidth || !video.videoHeight) {
      setError("The live camera is not ready yet. Wait for the preview and try again.");
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d", { alpha: false });
    if (!context) {
      setError("This browser could not capture the preview. Choose an image file instead.");
      return;
    }
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => {
      if (!blob) {
        setError("The image preview could not be created. Try again.");
        return;
      }
      setCandidate(new File([blob], `camera-capture-${Date.now()}.png`, { type: "image/png" }));
      setError("");
    }, "image/png");
  };

  const cancel = () => {
    setCandidate(null);
    setError("");
    stopCamera();
  };

  const confirm = () => {
    if (!candidate) return;
    const file = candidate;
    setCandidate(null);
    stopCamera();
    onConfirm(file);
  };

  return (
    <div className="space-y-3">
      {!streamActive && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          disabled={disabled || starting}
          loading={starting}
          onClick={() => void startCamera()}
          leadingIcon={<Camera className="h-4 w-4" aria-hidden />}
        >
          {starting ? "Starting camera…" : "Capture with camera"}
        </Button>
      )}

      {starting && (
        <div className="flex items-center gap-2 text-[12px] text-muted py-1" role="status">
          <AnimatedWorkingIcon variant="service" size="xs" />
          <span>Accessing device optics & camera sensor…</span>
        </div>
      )}

      {streamActive && (
        <div className="space-y-3 border border-line bg-paper p-3">
          <video
            ref={videoRef}
            hidden={Boolean(candidate)}
            playsInline
            muted
            aria-label="Live camera preview"
            className="max-h-[55vh] w-full bg-ink object-contain"
          />
          {candidate && candidateUrl && (
            <img src={candidateUrl} alt="Preview of captured document image" className="max-h-[55vh] w-full bg-ink object-contain" />
          )}
          {candidate ? (
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="secondary" size="sm" disabled={disabled} onClick={() => setCandidate(null)} leadingIcon={<RotateCcw className="h-3.5 w-3.5" aria-hidden />}>
                Retake
              </Button>
              <Button type="button" size="sm" disabled={disabled} onClick={confirm} leadingIcon={<Check className="h-3.5 w-3.5" aria-hidden />}>
                Confirm capture
              </Button>
              <Button type="button" variant="ghost" size="sm" disabled={disabled} onClick={cancel} leadingIcon={<X className="h-3.5 w-3.5" aria-hidden />}>
                Discard and close
              </Button>
            </div>
          ) : (
            <div className="flex flex-wrap gap-2">
              <Button type="button" size="sm" disabled={disabled} onClick={capture} leadingIcon={<Camera className="h-3.5 w-3.5" aria-hidden />}>
                Capture image
              </Button>
              <Button type="button" variant="ghost" size="sm" onClick={cancel} leadingIcon={<X className="h-3.5 w-3.5" aria-hidden />}>
                Close camera
              </Button>
            </div>
          )}
          <p className="text-[11px] text-muted">Nothing is uploaded or added to the form until you confirm the preview.</p>
        </div>
      )}

      {error && (
        <div role="status" className="space-y-2 text-[11.5px] leading-relaxed text-warning">
          <p>{error}</p>
          {unavailable && onFallback && (
            <Button type="button" variant="secondary" size="sm" disabled={disabled} onClick={onFallback}>
              Use device image picker
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
