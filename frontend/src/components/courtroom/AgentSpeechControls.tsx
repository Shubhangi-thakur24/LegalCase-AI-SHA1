import { useEffect, useRef, useState } from "react";
import { Pause, Play, Square, Volume2 } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { courtroomApi } from "@/api/courtroom";

const ROLE_VOICE_PROFILE: Record<"lawyer" | "judge" | "witness" | "evaluator", { pitch: number; rate: number; voiceOffset: number }> = {
  judge: { pitch: 0.85, rate: 0.92, voiceOffset: 0 },
  lawyer: { pitch: 1.0, rate: 1.06, voiceOffset: 1 },
  witness: { pitch: 1.14, rate: 0.98, voiceOffset: 2 },
  evaluator: { pitch: 0.96, rate: 0.95, voiceOffset: 3 },
};

export function SpeechPreferences({ auto, muted, onAutoChange, onMuteChange }: { auto: boolean; muted: boolean; onAutoChange: (value: boolean) => void; onMuteChange: (value: boolean) => void }) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-ivory/10 px-4 py-3 text-xs text-ivory/75">
      <label className="flex items-center gap-2"><input type="checkbox" checked={auto} onChange={(event) => onAutoChange(event.target.checked)} />Auto speak new agent replies</label>
      <label className="flex items-center gap-2"><input type="checkbox" checked={muted} onChange={(event) => onMuteChange(event.target.checked)} />Mute speech</label>
      <span className="text-ivory/55">Distinct voice profiles active per courtroom role.</span>
    </div>
  );
}

export function AgentSpeechControls({ id, text, caseId, sessionId, voiceRole, autoSpeak = false, muted = false }: { id: string; text: string; caseId: string; sessionId: string; voiceRole: "lawyer" | "judge" | "witness" | "evaluator"; autoSpeak?: boolean; muted?: boolean }) {
  const [status, setStatus] = useState<"ready" | "speaking" | "paused">("ready");
  const [error, setError] = useState("");
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const urlRef = useRef<string | null>(null);
  const play = async () => {
    if (muted) { setError("Speech is muted. Turn off mute to play this reply."); return; }
    stop(); setError("");
    try {
      const result = await courtroomApi.synthesizeSpeech(caseId, sessionId, voiceRole, text);
      const bytes = Uint8Array.from(atob(result.audioBase64), (character) => character.charCodeAt(0));
      const url = URL.createObjectURL(new Blob([bytes], { type: result.mimeType }));
      urlRef.current = url;
      const player = new Audio(url); audioRef.current = player;
      player.onended = () => { setStatus("ready"); if (urlRef.current === url) { URL.revokeObjectURL(url); urlRef.current = null; } };
      player.onerror = () => { setStatus("ready"); setError("Audio playback failed. Read the reply as text or try again."); };
      await player.play(); setStatus("speaking");
    } catch {
      if ("speechSynthesis" in window) {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        const profile = ROLE_VOICE_PROFILE[voiceRole];
        const voices = window.speechSynthesis.getVoices().filter((v) => v.lang.startsWith("en") || v.lang.startsWith("hi"));
        if (voices.length > 0) {
          utter.voice = voices[profile.voiceOffset % voices.length];
        }
        utter.pitch = profile.pitch;
        utter.rate = profile.rate;
        utter.onend = () => setStatus("ready");
        utter.onerror = () => setStatus("ready");
        window.speechSynthesis.speak(utter);
        setStatus("speaking");
      } else {
        setError("Speech playback is unavailable in this browser.");
      }
    }
  };
  const stop = () => { audioRef.current?.pause(); audioRef.current = null; if (urlRef.current) URL.revokeObjectURL(urlRef.current); urlRef.current = null; if ("speechSynthesis" in window) window.speechSynthesis.cancel(); setStatus("ready"); };
  const pause = () => { audioRef.current?.pause(); setStatus("paused"); };
  const resume = () => { void audioRef.current?.play().then(() => setStatus("speaking")).catch(() => setError("Playback could not resume. Read the reply as text.")); };
  useEffect(() => { if (autoSpeak && !muted) void play(); return () => { if (autoSpeak) stop(); }; }, [id]);
  useEffect(() => () => { audioRef.current?.pause(); if (urlRef.current) URL.revokeObjectURL(urlRef.current); }, []);
  return (
    <div className="mt-3 flex flex-wrap items-center gap-2" aria-label={`${id} speech playback`}>
      <Button type="button" size="sm" variant="ghost" className="!text-ink" onClick={() => void play()} leadingIcon={<Play className="h-3.5 w-3.5" aria-hidden />}>{status === "ready" ? "Play reply" : "Replay"}</Button>
      {status === "speaking" && <Button type="button" size="sm" variant="ghost" className="!text-ink" onClick={pause} leadingIcon={<Pause className="h-3.5 w-3.5" aria-hidden />}>Pause</Button>}
      {status === "paused" && <Button type="button" size="sm" variant="ghost" className="!text-ink" onClick={resume} leadingIcon={<Volume2 className="h-3.5 w-3.5" aria-hidden />}>Resume</Button>}
      {status !== "ready" && <Button type="button" size="sm" variant="ghost" className="!text-ink" onClick={stop} leadingIcon={<Square className="h-3.5 w-3.5" aria-hidden />}>Stop</Button>}
      {status === "ready" && <span className="text-[10px] text-muted">Audio ready</span>}
      {error && <span role="status" className="text-[10px] text-warning">{error}</span>}
    </div>
  );
}
