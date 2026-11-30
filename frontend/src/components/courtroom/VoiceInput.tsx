import { useEffect, useRef, useState } from "react";
import { Mic, MicOff, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { courtroomApi } from "@/api/courtroom";
import { describeError } from "@/api/client";

type Language = "en" | "hi" | "mixed" | "unknown";
type Detection = "script_heuristic" | "provider" | "unknown";

function identify(text: string, locale: string | null) {
  const hasHindi = /[\u0900-\u097f]/.test(text);
  const hasLatin = /[A-Za-z]/.test(text);
  if (hasHindi && hasLatin) return { language: "mixed" as Language, method: "script_heuristic" as Detection };
  if (hasHindi) return { language: "hi" as Language, method: "script_heuristic" as Detection };
  if (locale && /^(hi|hin)/i.test(locale)) return { language: "hi" as Language, method: "provider" as Detection };
  if (locale && /^(en|eng)/i.test(locale) && hasLatin) return { language: "en" as Language, method: "provider" as Detection };
  return { language: "unknown" as Language, method: "unknown" as Detection };
}

export function VoiceInput({ caseId, sessionId, disabled, onTranscript }: {
  caseId: string;
  sessionId: string;
  disabled: boolean;
  onTranscript: (text: string, metadata: { language: Language; locale: string | null; languageMethod: Detection }) => void;
}) {
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const chunks = useRef<Blob[]>([]);
  const timeout = useRef<number | null>(null);
  const [state, setState] = useState<"idle" | "recording" | "processing" | "error">("idle");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const release = () => {
    if (timeout.current !== null) window.clearTimeout(timeout.current);
    timeout.current = null;
    stream.current?.getTracks().forEach((track) => track.stop());
    stream.current = null;
    recorder.current = null;
  };
  useEffect(() => () => { if (recorder.current?.state === "recording") recorder.current.stop(); release(); }, []);

  const transcribe = async (audio: Blob) => {
    setState("processing"); setMessage("Transcribing…"); setError("");
    try {
      const result = await courtroomApi.transcribeAudio(caseId, sessionId, audio);
      const transcript = result.transcript.trim();
      if (!transcript) throw new Error("No speech was recognized. Retry or type your argument.");
      const locale = result.languageCode ?? null;
      const detected = identify(transcript, locale);
      onTranscript(transcript, { language: detected.language, languageMethod: detected.method, locale });
      setMessage(`Transcript ready for review · ${detected.language}`); setState("idle");
    } catch (reason) {
      const failure = describeError(reason, "your recording");
      setError(failure.detail || failure.title); setState("error");
    }
  };

  const start = async () => {
    if (disabled || state === "recording" || state === "processing") return;
    setError(""); setMessage("");
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setState("error"); setError("Audio recording is unavailable in this browser. Type your argument instead."); return;
    }
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.current = media; chunks.current = [];
      const mimeType = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg"].find((candidate) => MediaRecorder.isTypeSupported(candidate));
      const active = new MediaRecorder(media, mimeType ? { mimeType } : undefined);
      recorder.current = active;
      active.ondataavailable = (event) => { if (event.data.size) chunks.current.push(event.data); };
      active.onerror = () => { release(); setState("error"); setError("Recording failed. Retry or type your argument."); };
      active.onstop = () => {
        const audio = new Blob(chunks.current, { type: active.mimeType || "audio/webm" });
        chunks.current = []; release();
        if (audio.size) void transcribe(audio);
        else { setState("error"); setError("The recording was empty. Retry or type your argument."); }
      };
      active.start(); setState("recording"); setMessage("Listening… speak now. Stop when finished.");
      timeout.current = window.setTimeout(() => { if (active.state === "recording") active.stop(); }, 25_000);
    } catch (reason) {
      release(); setState("error");
      setError(reason instanceof DOMException && reason.name === "NotAllowedError"
        ? "Microphone permission was denied. Allow access in browser settings, or type your argument."
        : "The microphone could not start. Check browser permissions or type your argument.");
    }
  };

  const stop = () => { if (recorder.current?.state === "recording") recorder.current.stop(); };

  return (
    <div className="mb-3 rounded border border-line bg-ivory/60 p-3" aria-label="voice input">
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" variant="secondary" disabled={disabled || state === "recording" || state === "processing"} onClick={() => void start()} leadingIcon={<Mic className="h-3.5 w-3.5" aria-hidden />}>Start voice input</Button>
        {state === "recording" && <Button type="button" size="sm" variant="ghost" onClick={stop} leadingIcon={<MicOff className="h-3.5 w-3.5" aria-hidden />}>Stop recording</Button>}
        {state === "error" && <Button type="button" size="sm" variant="ghost" disabled={disabled} onClick={() => void start()} leadingIcon={<RotateCcw className="h-3.5 w-3.5" aria-hidden />}>Retry</Button>}
      </div>
      <p className="mt-2 text-[11px] text-muted" aria-live="polite">{message || "The transcript appears in the editable argument field."}</p>
      {error && <p role="alert" className="mt-2 text-[11px] text-red-700">{error}</p>}
      <p className="mt-1 text-[10px] leading-relaxed text-muted">Your recording is sent to the server for transcription and is not retained by this app. Hindi and English (including mixed speech) are detected from the transcript script. Review the transcript before submitting.</p>
    </div>
  );
}
