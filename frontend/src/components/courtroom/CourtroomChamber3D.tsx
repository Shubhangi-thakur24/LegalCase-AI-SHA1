import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowLeft, ArrowRight, ArrowUp, Gavel, Mic, MicOff, Pause, Play, Radio, Square, Volume2 } from "lucide-react";
import { Chamber, type ChamberShot } from "./chamber";
import { tokenStorage } from "@/services/tokenStorage";
import { cn } from "@/utils/cn";

const SHOTS: Array<{ id: ChamberShot; label: string }> = [
  { id: "establish", label: "Chamber" },
  { id: "advocate", label: "At the bar" },
  { id: "bench", label: "The Bench" },
  { id: "reverse", label: "From the dais" },
  { id: "side", label: "Oblique" },
  { id: "plan", label: "Plan" },
];

export interface CourtroomChamber3DProps {
  caseId: string;
  sessionId: string;
  side: "petitioner" | "respondent";
  activeSpeaker?: string | null;
  liveEnabled?: boolean;
  muted?: boolean;
  roundNumber?: number;
  maxRounds?: number;
  roundTitle?: string;
  remainingSeconds?: number;
  totalRoundSeconds?: number;
  speakingOverlay?: { label: string; text: string } | null;
  onLiveTurnCompleted?: (userText: string, agentText: string) => void;
  onSendLiveTextReady?: (sendFn: ((text: string) => boolean) | null) => void;
  onAgentActivity?: (agentId: string, state: "working" | "complete") => void;
  onLiveInputStarted?: () => void;
}

type SpeechRecognitionResult = { 0: { transcript: string }; isFinal: boolean };
type SpeechRecognitionEvent = { resultIndex: number; results: ArrayLike<SpeechRecognitionResult> };
type SpeechRecognitionInstance = {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: SpeechRecognitionEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
};
type SpeechRecognitionConstructor = new () => SpeechRecognitionInstance;

function mapSpeakerToChamber(speaker?: string | null): string | null {
  if (!speaker) return null;
  if (speaker === "opposing_counsel") return "opposing";
  return speaker;
}

export function CourtroomChamber3D({
  caseId,
  sessionId,
  side,
  activeSpeaker,
  liveEnabled = true,
  muted = false,
  roundNumber = 1,
  maxRounds = 3,
  roundTitle = "Opening Submissions",
  remainingSeconds,
  totalRoundSeconds = 180,
  speakingOverlay,
  onLiveTurnCompleted,
  onSendLiveTextReady,
  onAgentActivity,
  onLiveInputStarted,
}: CourtroomChamber3DProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const chamberRef = useRef<Chamber | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const cameraRef = useRef<HTMLVideoElement | null>(null);
  const cameraStreamRef = useRef<MediaStream | null>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const shouldListenRef = useRef(false);
  const waitingForUserRef = useRef(false);
  const microphoneGrantedRef = useRef(false);

  const [shot, setShot] = useState<ChamberShot>("establish");
  const [liveStatus, setLiveStatus] = useState<"idle" | "connecting" | "connected" | "error">("idle");
  const [micActive, setMicActive] = useState(false);
  const [liveTranscript, setLiveTranscript] = useState<string>("");
  const [liveSpeaker, setLiveSpeaker] = useState<string>("judge");
  const [liveError, setLiveError] = useState<string | null>(null);
  const [hearingPaused, setHearingPaused] = useState(false);
  const [hearingState, setHearingState] = useState<string>("COURT_OPENING");
  const [objectionOpen, setObjectionOpen] = useState(false);

  const sendSocketControl = (payload: Record<string, unknown>) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
      return true;
    }
    return false;
  };

  // Initialize 3D Chamber
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const chamber = new Chamber(canvas, { side });
    chamberRef.current = chamber;

    const onResize = () => chamber.resize();
    window.addEventListener("resize", onResize);

    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.key === "w" || e.key === "W" || e.key === "ArrowUp") chamber.setInput({ forward: true });
      if (e.key === "s" || e.key === "S" || e.key === "ArrowDown") chamber.setInput({ back: true });
      if (e.key === "a" || e.key === "A" || e.key === "ArrowLeft") chamber.setInput({ left: true });
      if (e.key === "d" || e.key === "D" || e.key === "ArrowRight") chamber.setInput({ right: true });
    };
    const onKeyUp = (e: KeyboardEvent) => {
      if (e.key === "w" || e.key === "W" || e.key === "ArrowUp") chamber.setInput({ forward: false });
      if (e.key === "s" || e.key === "S" || e.key === "ArrowDown") chamber.setInput({ back: false });
      if (e.key === "a" || e.key === "A" || e.key === "ArrowLeft") chamber.setInput({ left: false });
      if (e.key === "d" || e.key === "D" || e.key === "ArrowRight") chamber.setInput({ right: false });
    };

    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);

    return () => {
      window.removeEventListener("resize", onResize);
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      chamber.dispose();
      chamberRef.current = null;
    };
  }, [side]);

  useEffect(() => {
    chamberRef.current?.setSpeaker(mapSpeakerToChamber(activeSpeaker));
  }, [activeSpeaker]);

  const stopLiveVoice = () => {
    shouldListenRef.current = false;
    waitingForUserRef.current = false;
    microphoneGrantedRef.current = false;
    recognitionRef.current?.stop();
    recognitionRef.current = null;
    cameraStreamRef.current?.getTracks().forEach((track) => track.stop());
    cameraStreamRef.current = null;
    if (cameraRef.current) cameraRef.current.srcObject = null;
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setMicActive(false);
    setLiveStatus("idle");
    onSendLiveTextReady?.(null);
  };

  useEffect(() => {
    return () => {
      stopLiveVoice();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId]);

  const beginListening = useCallback(() => {
    if (!shouldListenRef.current || recognitionRef.current) return;
    const speechWindow = window as Window & {
      SpeechRecognition?: SpeechRecognitionConstructor;
      webkitSpeechRecognition?: SpeechRecognitionConstructor;
    };
    const Recognition = speechWindow.SpeechRecognition || speechWindow.webkitSpeechRecognition;
    if (!Recognition) {
      setLiveError("Live speech recognition is unavailable in this browser. Use the text box below to respond.");
      return;
    }
    const recognition = new Recognition();
    recognition.continuous = true;
    recognition.interimResults = false;
    recognition.lang = "en-IN";
    recognition.onresult = (event) => {
      const transcript = Array.from({ length: event.results.length - event.resultIndex }, (_, index) => event.results[event.resultIndex + index])
        .filter((result) => result.isFinal)
        .map((result) => result[0].transcript.trim())
        .filter(Boolean)
        .join(" ");
      if (!transcript || wsRef.current?.readyState !== WebSocket.OPEN) return;
      shouldListenRef.current = false;
      setMicActive(false);
      setLiveTranscript(transcript);
      wsRef.current.send(JSON.stringify({ type: "text", text: transcript }));
    };
    recognition.onerror = (event) => {
      if (event.error !== "no-speech" && event.error !== "aborted") setLiveError("Microphone listening stopped. You can continue by typing your response.");
    };
    recognition.onend = () => {
      recognitionRef.current = null;
      if (shouldListenRef.current) window.setTimeout(beginListening, 250);
      else setMicActive(false);
    };
    recognitionRef.current = recognition;
    try {
      recognition.start();
      setMicActive(true);
    } catch {
      recognitionRef.current = null;
      setLiveError("Microphone listening could not start. Use the text box below to respond.");
    }
  }, []);

  useEffect(() => {
    if (!liveEnabled) return;
    void startLiveVoice();
    void navigator.mediaDevices?.getUserMedia({ video: { width: 640, height: 480 }, audio: true })
      .then((stream) => {
        cameraStreamRef.current = stream;
        microphoneGrantedRef.current = true;
        if (cameraRef.current) cameraRef.current.srcObject = stream;
        if (waitingForUserRef.current) {
          shouldListenRef.current = true;
          beginListening();
        }
      })
      .catch(() => setLiveError("Camera or microphone access is off. Enable it to use live voice and the face preview; typing remains available."));
    return () => stopLiveVoice();
    // The socket and camera belong to this hearing session.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [liveEnabled, sessionId]);

  const playPcm24k = (b64: string) => {
    try {
      const binary = atob(b64);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
      const int16 = new Int16Array(bytes.buffer);
      const float32 = new Float32Array(int16.length);
      for (let i = 0; i < int16.length; i++) float32[i] = int16[i] / 32768;

      const ctx = new AudioContext({ sampleRate: 24000 });
      const buf = ctx.createBuffer(1, float32.length, 24000);
      buf.copyToChannel(float32, 0);
      const src = ctx.createBufferSource();
      src.buffer = buf;
      src.connect(ctx.destination);
      src.start();
      src.onended = () => void ctx.close();
    } catch {
      // ignore malformed audio chunk
    }
  };

  const startLiveVoice = async () => {
    if (!liveEnabled || liveStatus === "connecting" || liveStatus === "connected") return;
    setLiveError(null);
    setLiveStatus("connecting");

    const token = tokenStorage.get();
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const path = `/api/v1/cases/${encodeURIComponent(caseId)}/courtroom/sessions/${encodeURIComponent(sessionId)}/live${token ? `?token=${encodeURIComponent(token)}` : ""}`;
    const primaryUrl = `${proto}//${window.location.host}${path}`;
    const isLocalHost = window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1";
    const fallbackUrl = isLocalHost && window.location.port !== "8000" ? `ws://127.0.0.1:8000${path}` : undefined;

    const connectSocket = (wsUrl: string, retryUrl?: string) => {
      let opened = false;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        opened = true;
        setLiveStatus("connected");
        onSendLiveTextReady?.((text: string) => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "text", text }));
            return true;
          }
          return false;
        });
      };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "audio" && msg.data) {
          chamberRef.current?.setSpeaker("judge");
          playPcm24k(msg.data);
        } else if (msg.type === "output_transcription" && msg.text) {
          chamberRef.current?.setSpeaker(mapSpeakerToChamber(msg.speaker) || "judge");
          setLiveSpeaker(msg.speaker || "judge");
          setLiveTranscript((prev) => `${prev}${msg.text}`);
        } else if (msg.type === "input_transcription" && msg.text) {
          onLiveInputStarted?.();
          window.speechSynthesis?.cancel();
          waitingForUserRef.current = false;
          shouldListenRef.current = false;
          recognitionRef.current?.stop();
          chamberRef.current?.setSpeaker("advocate");
        } else if (msg.type === "agent_status" && msg.agent_id && onAgentActivity) {
          onAgentActivity(msg.agent_id, msg.state === "working" ? "working" : "complete");
        } else if (msg.type === "input_ready") {
          waitingForUserRef.current = true;
          if (microphoneGrantedRef.current && (!window.speechSynthesis || !window.speechSynthesis.speaking)) {
            shouldListenRef.current = true;
            beginListening();
          }
        } else if (msg.type === "turn_complete") {
          const speakerId = mapSpeakerToChamber(msg.speaker);
          chamberRef.current?.setSpeaker(speakerId);
          if (msg.agent_text && !msg.audio_played && !muted && "speechSynthesis" in window) {
            const utter = new SpeechSynthesisUtterance(msg.agent_text);
            const vp = msg.voice_profile || {};
            const voices = window.speechSynthesis.getVoices().filter((v) => v.lang.startsWith("en") || v.lang.startsWith("hi"));
            const offset = msg.speaker === "opposing_counsel" ? 1 : msg.speaker === "witness" ? 2 : msg.speaker === "evaluator" ? 3 : 0;
            if (voices.length > 0) utter.voice = voices[offset % voices.length];
            utter.pitch = typeof vp.pitch === "number" ? vp.pitch : 1.0;
            utter.rate = typeof vp.rate === "number" ? vp.rate : 0.96;
            const resumeListening = () => window.setTimeout(() => {
              if (waitingForUserRef.current && microphoneGrantedRef.current && !window.speechSynthesis.speaking) {
                shouldListenRef.current = true;
                beginListening();
              }
            }, 300);
            utter.onend = resumeListening;
            utter.onerror = resumeListening;
            window.speechSynthesis.speak(utter);
          }
          setLiveTranscript("");
          onLiveTurnCompleted?.(msg.user_text || "", msg.agent_text || "");
        } else if (msg.type === "environment_state" && msg.environment?.active_speaker) {
          chamberRef.current?.setSpeaker(mapSpeakerToChamber(msg.environment.active_speaker));
          if (msg.environment.hearing_state) setHearingState(String(msg.environment.hearing_state));
        } else if (msg.type === "hearing.paused") {
          setHearingPaused(true);
        } else if (msg.type === "hearing.resumed") {
          setHearingPaused(false);
        } else if (msg.type === "turn_interrupted") {
          window.speechSynthesis?.cancel();
          setLiveTranscript("Turn interrupted. Ready for your submission.");
        } else if (msg.type === "objection.ruled" && msg.objection) {
          setLiveTranscript(`Objection (${msg.objection.ground}): ${msg.objection.ruling}`);
        } else if (msg.type === "error") {
          setLiveError(msg.message || "Live voice session error.");
        }
      } catch {
        // ignore non-json message
      }
    };

      ws.onerror = () => {
        if (!opened && retryUrl) {
          connectSocket(retryUrl);
          return;
        }
        setLiveError("Unable to connect to live courtroom voice socket.");
        setLiveStatus("error");
      };

      ws.onclose = () => {
        if (!opened && retryUrl) return;
        setMicActive(false);
        setLiveStatus((prev) => (prev === "error" ? "error" : "idle"));
        onSendLiveTextReady?.(null);
      };
    };

    connectSocket(primaryUrl, fallbackUrl);
  };

  const toggleMic = async () => {
    if (micActive) {
      shouldListenRef.current = false;
      recognitionRef.current?.stop();
      setMicActive(false);
      return;
    }

    if (liveStatus !== "connected") {
      await startLiveVoice();
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      microphoneGrantedRef.current = true;
      stream.getTracks().forEach((track) => track.stop());
      shouldListenRef.current = true;
      waitingForUserRef.current = true;
      beginListening();
    } catch {
      setLiveError("Microphone permission denied or unavailable. You can still type submissions below.");
    }
  };

  const selectShot = (id: ChamberShot) => {
    setShot(id);
    chamberRef.current?.setShot(id);
  };

  return (
    <div className="border-b border-ivory/10 bg-courtroom-deep">
      {/* 3D Chamber Viewport */}
      <div className="relative h-[280px] sm:h-[340px] w-full overflow-hidden">
        <canvas ref={canvasRef} className="block h-full w-full" aria-label="3D Courtroom Chamber" />

        {/* Top-left: Round Tag + Camera Angles */}
        <div className="absolute left-3 top-3 flex flex-col gap-2">
          <div className="inline-flex items-center gap-2.5 self-start rounded-[3px] border border-brass/40 bg-ink/85 px-2.5 py-1.5 backdrop-blur-sm">
            <span className="font-serif text-base font-bold leading-none text-brass-light">
              {String(roundNumber).padStart(2, "0")}
            </span>
            <div className="leading-tight">
              <div className="text-[9px] font-semibold uppercase tracking-[0.14em] text-ivory/60">
                Round {roundNumber} of {maxRounds}
              </div>
              <div className="text-[11px] font-medium text-ivory">{roundTitle}</div>
            </div>
          </div>
          <div className="flex flex-wrap gap-1.5">
          {SHOTS.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => selectShot(s.id)}
              className={cn(
                "rounded-[3px] border px-2.5 py-1 text-[11px] font-medium transition-colors",
                shot === s.id
                  ? "border-brass-light bg-walnut-deep/90 text-ivory"
                  : "border-ivory/20 bg-ink/70 text-ivory/80 hover:border-ivory/40 hover:text-ivory"
              )}
            >
              {s.label}
            </button>
          ))}
          </div>
        </div>

        {/* Top-right: Countdown Clock + Gemini Live Voice Controls */}
        <div className="absolute right-3 top-3 flex flex-col items-end gap-2">
          {typeof remainingSeconds === "number" && (
            <div className="rounded-[3px] border border-ivory/20 bg-ink/85 px-3 py-1.5 text-right backdrop-blur-sm">
              <div
                className={cn(
                  "font-mono text-sm font-bold tabular-nums leading-none",
                  remainingSeconds <= 30 && remainingSeconds > 0
                    ? "text-warning"
                    : remainingSeconds === 0
                    ? "text-danger"
                    : "text-ivory"
                )}
              >
                {String(Math.floor(remainingSeconds / 60)).padStart(2, "0")}:
                {String(remainingSeconds % 60).padStart(2, "0")}
              </div>
              <div className="mt-1 h-1 w-24 overflow-hidden rounded-full bg-ivory/15">
                <div
                  className={cn(
                    "h-full transition-all duration-500",
                    remainingSeconds <= 30 ? "bg-warning" : "bg-brass-light"
                  )}
                  style={{ width: `${Math.max(0, Math.min(100, (remainingSeconds / Math.max(1, totalRoundSeconds)) * 100))}%` }}
                />
              </div>
            </div>
          )}
        {liveEnabled && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => (liveStatus === "connected" ? stopLiveVoice() : void startLiveVoice())}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-[3px] border px-2.5 py-1 text-[11px] font-semibold transition-colors",
                liveStatus === "connected"
                  ? "border-success/60 bg-success/20 text-ivory"
                  : "border-brass/50 bg-ink/80 text-brass-light hover:border-brass-light"
              )}
            >
              <Radio className="h-3.5 w-3.5" aria-hidden />
              {liveStatus === "connected"
                ? "Live Voice Connected"
                : liveStatus === "connecting"
                ? "Connecting…"
                : "Connect Live Voice"}
            </button>
            <button
              type="button"
              onClick={() => {
                if (shouldListenRef.current) {
                  shouldListenRef.current = false;
                  recognitionRef.current?.stop();
                  setMicActive(false);
                } else {
                  void toggleMic();
                }
              }}
              aria-label={micActive ? "Mute live microphone" : "Speak in live courtroom"}
              className={cn(
                "inline-flex items-center gap-1 rounded-[3px] border px-2.5 py-1 text-[11px] font-semibold transition-colors",
                micActive
                  ? "border-danger/60 bg-danger/25 text-ivory"
                  : "border-ivory/20 bg-ink/80 text-ivory/85 hover:border-ivory/40"
              )}
            >
              {micActive ? <MicOff className="h-3.5 w-3.5" aria-hidden /> : <Mic className="h-3.5 w-3.5" aria-hidden />}
              {micActive ? "Mic On" : "Mic"}
            </button>
            {liveStatus === "connected" && (
              <>
                <button
                  type="button"
                  onClick={() => {
                    window.speechSynthesis?.cancel();
                    sendSocketControl({ type: "interrupt" });
                  }}
                  title="Interrupt current speaker and stop audio"
                  className="inline-flex items-center gap-1 rounded-[3px] border border-ivory/20 bg-ink/80 px-2 py-1 text-[11px] font-semibold text-ivory/85 hover:border-brass-light"
                >
                  <Square className="h-3 w-3" aria-hidden />
                  Stop
                </button>
                <button
                  type="button"
                  onClick={() => sendSocketControl({ type: hearingPaused ? "resume" : "pause" })}
                  title={hearingPaused ? "Resume hearing" : "Pause hearing"}
                  className="inline-flex items-center gap-1 rounded-[3px] border border-ivory/20 bg-ink/80 px-2 py-1 text-[11px] font-semibold text-ivory/85 hover:border-brass-light"
                >
                  {hearingPaused ? <Play className="h-3 w-3" aria-hidden /> : <Pause className="h-3 w-3" aria-hidden />}
                  {hearingPaused ? "Resume" : "Pause"}
                </button>
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setObjectionOpen((v) => !v)}
                    className="inline-flex items-center gap-1 rounded-[3px] border border-warning/50 bg-warning/20 px-2 py-1 text-[11px] font-semibold text-ivory hover:bg-warning/30"
                  >
                    <Gavel className="h-3 w-3" aria-hidden />
                    Object
                  </button>
                  {objectionOpen && (
                    <div className="absolute right-0 top-full z-30 mt-1 w-48 rounded border border-brass/40 bg-ink/95 p-1 shadow-xl">
                      {["Relevance (BSA s.4)", "Hearsay (BSA s.55)", "Leading Question (BSA s.146)", "Lack of Foundation (BSA s.63)", "Procedural Objection"].map((ground) => (
                        <button
                          key={ground}
                          type="button"
                          onClick={() => {
                            window.speechSynthesis?.cancel();
                            sendSocketControl({ type: "objection", ground, text: `Objection, My Lord: ${ground}.` });
                            setObjectionOpen(false);
                          }}
                          className="block w-full rounded px-2.5 py-1.5 text-left text-[11px] text-ivory hover:bg-walnut-deep"
                        >
                          {ground}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        )}
        <span className="rounded bg-ink/75 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wider text-brass-light">
          {hearingPaused ? "PAUSED" : hearingState.replace(/_/g, " ")}
        </span>
        </div>

        <div className="absolute right-3 top-[104px] h-[68px] w-[92px] overflow-hidden rounded border border-ivory/30 bg-ink/80 shadow-lg sm:top-[72px] sm:h-[82px] sm:w-[116px]">
          <video ref={cameraRef} autoPlay muted playsInline className="h-full w-full object-cover" aria-label="Your live camera preview" />
          <span className="absolute bottom-1 left-1 rounded bg-ink/80 px-1 py-0.5 text-[8px] text-ivory">YOU</span>
        </div>

        {/* Bottom-left: WASD / Movement Pad */}
        <div className="absolute bottom-3 left-3 flex items-center gap-2 rounded-[3px] border border-ivory/15 bg-ink/70 px-2 py-1.5 text-[10.5px] text-ivory/75">
          <span className="hidden sm:inline">Move: WASD / Drag</span>
          <div className="flex items-center gap-1">
            {(
              [
                ["left", ArrowLeft, "Move left"],
                ["forward", ArrowUp, "Move forward"],
                ["back", ArrowDown, "Move back"],
                ["right", ArrowRight, "Move right"],
              ] as const
            ).map(([dir, Icon, label]) => (
              <button
                key={dir}
                type="button"
                aria-label={label}
                onPointerDown={() => chamberRef.current?.setInput({ [dir]: true })}
                onPointerUp={() => chamberRef.current?.setInput({ [dir]: false })}
                onPointerLeave={() => chamberRef.current?.setInput({ [dir]: false })}
                className="rounded border border-ivory/15 bg-ivory/5 p-1 text-ivory/80 hover:bg-ivory/15"
              >
                <Icon className="h-3 w-3" aria-hidden />
              </button>
            ))}
          </div>
        </div>

        {/* Live Voice or Active Bench Speaking Caption */}
        {(liveTranscript || speakingOverlay) && (
          <div className="absolute bottom-3 right-3 max-w-md rounded-[3px] border border-brass/40 bg-ink/90 px-3 py-2 text-xs text-ivory shadow-sm">
            <div className="mb-0.5 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-brass-light">
              <Volume2 className="h-3 w-3" aria-hidden />
              {liveTranscript ? ({ judge: "Nyaya · Bench", opposing_counsel: "Vakil · Opposing Counsel", witness: "Sakshi · Witness", legal_research: "Khoj · Legal Research" }[liveSpeaker] || "Courtroom Agent") : speakingOverlay?.label}
            </div>
            <p className="line-clamp-3 font-serif leading-snug">
              {liveTranscript || speakingOverlay?.text}
            </p>
          </div>
        )}
      </div>

      {liveError && (
        <div className="border-t border-danger/40 bg-danger/20 px-4 py-1.5 text-xs text-ivory">
          {liveError}
        </div>
      )}
    </div>
  );
}
