import { useEffect, useRef, useState } from "react";
import { Download, Square, Video } from "lucide-react";
import { cn } from "@/utils/cn";

export interface CourtroomMediaBarProps {
  roundNumber: number;
  maxRounds?: number;
  stageName?: string;
  className?: string;
}

export function CourtroomMediaBar({
  roundNumber,
  maxRounds = 3,
  stageName = "Submissions",
  className,
}: CourtroomMediaBarProps) {
  const [recording, setRecording] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [recordedBlobUrl, setRecordedBlobUrl] = useState<string | null>(null);
  const [recordedMime, setRecordedMime] = useState<string>("video/webm");
  const [recordError, setRecordError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);

  // Timer loop
  useEffect(() => {
    if (recording) {
      timerRef.current = window.setInterval(() => {
        setElapsedSeconds((s) => s + 1);
      }, 1000);
    } else {
      if (timerRef.current) clearInterval(timerRef.current);
    }
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, [recording]);

  const formatTimer = (totalSec: number) => {
    const mins = Math.floor(totalSec / 60);
    const secs = totalSec % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  };

  const startRecording = async () => {
    setRecordError(null);
    try {
      chunksRef.current = [];
      let stream: MediaStream | null = null;
      let mime = "video/webm";

      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { width: 1280, height: 720 },
          audio: true,
        });
      } catch {
        // Fallback to audio only if webcam is not permitted
        stream = await navigator.mediaDevices.getUserMedia({
          audio: true,
        });
        mime = "audio/webm";
      }

      streamRef.current = stream;
      setRecordedMime(mime);

      const recorder = new MediaRecorder(stream, {
        mimeType: MediaRecorder.isTypeSupported(mime) ? mime : undefined,
      });

      recorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          chunksRef.current.push(event.data);
        }
      };

      recorder.onstop = () => {
        const fullBlob = new Blob(chunksRef.current, { type: mime });
        const url = URL.createObjectURL(fullBlob);
        setRecordedBlobUrl(url);
      };

      recorder.start(1000);
      mediaRecorderRef.current = recorder;
      setRecording(true);
      setElapsedSeconds(0);
    } catch (err: any) {
      setRecordError("Camera / microphone permission was not granted.");
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    setRecording(false);
  };

  const downloadRecording = () => {
    if (!recordedBlobUrl) return;
    const a = document.createElement("a");
    a.href = recordedBlobUrl;
    a.download = `courtroom-hearing-round-${roundNumber}-${Date.now()}.${recordedMime.includes("audio") ? "webm" : "mp4"}`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
  };

  const stageFocus =
    roundNumber === 1
      ? "Focus: Opening Statement & Formulation of Issues"
      : roundNumber === 2
      ? "Focus: Evidentiary Analysis & Statutory Scrutiny"
      : "Focus: Rebuttal & Final Prayer for Relief";

  return (
    <div
      className={cn(
        "flex flex-wrap items-center justify-between gap-3 border-b border-ivory/10 bg-navy/90 px-4 py-2 text-ivory sm:px-6",
        className
      )}
    >
      {/* Round & focus badge */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-brass animate-pulse" />
          <span className="text-xs font-semibold text-brass tracking-wider uppercase">
            Round {roundNumber} of {maxRounds} · {stageName}
          </span>
        </div>
        <span className="hidden text-xs text-ivory/60 md:inline">|</span>
        <span className="hidden text-xs italic text-ivory/70 md:inline">
          {stageFocus}
        </span>
      </div>

      {/* Recording & timer tools */}
      <div className="flex items-center gap-3">
        {recording && (
          <div className="flex items-center gap-1.5 rounded bg-red-950/80 px-2 py-0.5 border border-red-500/40 text-[11px] font-mono text-red-300">
            <span className="h-2 w-2 rounded-full bg-red-500 animate-ping" />
            <span>REC {formatTimer(elapsedSeconds)}</span>
          </div>
        )}

        {!recording ? (
          <button
            type="button"
            onClick={() => void startRecording()}
            className="inline-flex items-center gap-1 rounded border border-ivory/20 bg-ivory/10 px-2.5 py-1 text-xs font-medium text-ivory transition hover:border-brass hover:bg-ivory/20"
            title="Record courtroom sitting audio/video to disk"
          >
            <Video className="h-3 w-3 text-brass" />
            <span>Record Hearing</span>
          </button>
        ) : (
          <button
            type="button"
            onClick={stopRecording}
            className="inline-flex items-center gap-1 rounded border border-red-500/50 bg-red-900/60 px-2.5 py-1 text-xs font-medium text-red-200 transition hover:bg-red-800/80"
          >
            <Square className="h-3 w-3 fill-current" />
            <span>Stop Recording</span>
          </button>
        )}

        {recordedBlobUrl && !recording && (
          <button
            type="button"
            onClick={downloadRecording}
            className="inline-flex items-center gap-1 rounded border border-brass/50 bg-brass/20 px-2.5 py-1 text-xs font-medium text-brass-light transition hover:bg-brass/30"
            title="Download saved hearing recording"
          >
            <Download className="h-3 w-3" />
            <span>Download Record</span>
          </button>
        )}

        {recordError && (
          <span className="text-[10px] text-red-400">{recordError}</span>
        )}
      </div>
    </div>
  );
}
