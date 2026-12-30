import { useCallback, useLayoutEffect, useRef, useState } from "react";
import type { MimeType } from "../../contracts/generated/http";
import { ApiError } from "./api";

const noSpeech = "No speech detected. Try speaking closer to the microphone.";

// Only these literals can reach the device. Never pass chat, proposal fields or names to synthesis.
const phrases = {
  matchups: "Opened Matchups.",
  meta: "Opened Meta.",
  forge: "Opened Draft Forge.",
  kit: "Opened Kit Inspector.",
  tasks: "Role task draft ready for review.",
  plan: "Plan draft ready for review.",
  draft: "Draft preview ready for review. Confirm manually to apply.",
};

export function useAcknowledgments(enabled: boolean, context: string) {
  const current = useRef<SpeechSynthesisUtterance | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const [silent, setSilent] = useState(false);
  const stop = useCallback(() => {
    if (!current.current) return;
    current.current = null;
    setSpeaking(false);
    try { window.speechSynthesis.cancel(); } catch { /* Device became unavailable. */ }
  }, []);

  useLayoutEffect(() => {
    if (!enabled) return;
    const visibility = () => { if (document.hidden) stop(); };
    const leaveAgent = (event: Event) => {
      if (event.target instanceof Element && !event.target.closest("#kc-drawer")) stop();
    };
    window.addEventListener("blur", stop);
    window.addEventListener("pagehide", stop);
    document.addEventListener("click", leaveAgent, true);
    document.addEventListener("change", leaveAgent, true);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      stop();
      window.removeEventListener("blur", stop);
      window.removeEventListener("pagehide", stop);
      document.removeEventListener("click", leaveAgent, true);
      document.removeEventListener("change", leaveAgent, true);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, [enabled, context, stop]);

  function say(key: keyof typeof phrases) {
    if (!enabled || document.hidden || !document.hasFocus()) return;
    stop();
    try {
      const synth = window.speechSynthesis;
      const local = synth?.getVoices().filter(v => v.localService === true);
      const voice = local?.find(v => /^en(-|$)/i.test(v.lang)) ?? local?.[0];
      if (!voice || !window.SpeechSynthesisUtterance) return setSilent(true);
      const message = new SpeechSynthesisUtterance(phrases[key]);
      message.voice = voice;
      message.lang = voice.lang;
      const finish = (failed: boolean) => {
        if (current.current !== message) return;
        current.current = null;
        setSpeaking(false);
        setSilent(failed);
      };
      message.onend = () => finish(false);
      message.onerror = () => finish(true);
      current.current = message;
      setSilent(false);
      setSpeaking(true);
      synth.speak(message);
    } catch {
      stop();
      setSilent(true);
    }
  }
  return { speaking, silent: enabled && silent, say, stop };
}

type Recognition = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start(): void;
  stop(): void;
  abort(): void;
  onresult: (event: { results: ArrayLike<ArrayLike<{ transcript: string; confidence?: number }> & { isFinal?: boolean }> }) => void;
  onerror: (event: { error: string }) => void;
  onend: () => void;
};
const speech = window as Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
export const Speech = speech.SpeechRecognition ?? speech.webkitSpeechRecognition;
const formats = ["audio/webm;codecs=opus", "audio/mp4", "audio/webm", "audio/ogg;codecs=opus"];
export const format = typeof MediaRecorder !== "undefined" && typeof MediaRecorder.isTypeSupported === "function" && typeof navigator.mediaDevices?.getUserMedia === "function"
  ? formats.find(mime => MediaRecorder.isTypeSupported(mime)) : undefined;
// Keep the encoded recording plus JSON under the existing 2 MiB edge limit.
const recordingLimit = 1536 * 1024 - 3072;
const noAudio = "No audio captured. Check browser microphone permission and try again.";

function audioData(blob: Blob) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

// Sample the whole clip. Reject a single transient without treating pauses as end of speech.
function monitorSilence(stream: MediaStream) {
  let context: AudioContext | undefined;
  let timer: number | undefined;
  let sampled = false;
  let audibleFrames = 0;
  function close() {
    window.clearInterval(timer);
    void context?.close().catch(() => {});
    context = undefined;
  }
  try {
    context = new AudioContext();
    const analyser = context.createAnalyser();
    analyser.fftSize = 2048;
    context.createMediaStreamSource(stream).connect(analyser);
    const frame = new Float32Array(analyser.fftSize);
    timer = window.setInterval(() => {
      if (context?.state !== "running") return;
      try { analyser.getFloatTimeDomainData(frame); }
      catch { sampled = false; close(); return; }
      sampled = true;
      const power = frame.reduce((sum, sample) => sum + sample * sample, 0) / frame.length;
      if (Math.sqrt(power) >= 0.003) audibleFrames++;
    }, 40);
  } catch { close(); } // Duration still applies without Web Audio.
  return { close, silent: () => sampled && audibleFrames < 2 };
}

// Each capture owns its recorder, permission request and frozen callbacks.
export function useVoice(open: boolean, accept: (text: string, confident: boolean) => void,
                         fail: (error: string) => void, upload?: (data: string, mime: MimeType) => Promise<string>) {
  const [elapsed, setElapsed] = useState<number | null>(null);
  const [pending, setPending] = useState(false);
  const capture = useRef<{ stop(): void; cancel(): void } | null>(null);
  function discard() {
    capture.current?.cancel();
    capture.current = null;
    setElapsed(null);
    setPending(false);
  }
  useLayoutEffect(() => {
    if (open) return discard;
  }, [open]);

  async function toggle() {
    if (capture.current) return capture.current.stop();
    let stream: MediaStream | undefined;
    let meter: ReturnType<typeof monitorSilence> | undefined;
    let timer: number;
    let timeout: number;
    let cancelled = false;
    let stop = () => {};
    let abort = () => {};
    function release() {
      meter?.close();
      window.clearInterval(timer);
      window.clearTimeout(timeout);
      stream?.getTracks().forEach(track => track.stop());
      stream = undefined;
    }
    function finish(error?: string) {
      release();
      if (cancelled) return;
      cancelled = true;
      capture.current = null;
      setElapsed(null);
      setPending(false);
      if (error) fail(error);
    }
    function start() {
      const started = performance.now();
      setPending(false);
      setElapsed(0);
      timer = window.setInterval(() => setElapsed(Math.floor((performance.now() - started) / 1000)), 500);
      timeout = window.setTimeout(stop, 60000);
    }
    capture.current = {
      stop: () => stop(),
      cancel: () => {
        cancelled = true;
        try { abort(); } finally { release(); }
      },
    };
    if (!upload || !format) {
      if (!Speech) return finish("Dictation unavailable. Type your question instead.");
      try {
        const recognition = new Speech();
        recognition.lang = navigator.language || "en-US";
        recognition.interimResults = false;
        recognition.continuous = false;
        stop = () => {
          release();
          setElapsed(null);
          setPending(true);
          recognition.stop();
        };
        abort = () => recognition.abort();
        recognition.onresult = event => {
          if (cancelled) return;
          const results = Array.from(event.results);
          const text = results.map(row => row[0]?.transcript).join(" ").trim();
          if (!text) return finish(noSpeech);
          finish();
          accept(text, results.every(row => row.isFinal === true && (row[0]?.confidence ?? 0) >= 0.9));
        };
        recognition.onend = () => finish(noSpeech);
        recognition.onerror = ({ error }) => {
          if (error === "not-allowed" || error === "service-not-allowed") {
            finish("Microphone or browser dictation permission blocked. Allow mic access in browser settings or type.");
          } else if (error === "no-speech") {
            finish(noSpeech);
          } else {
            finish("Browser dictation unavailable. Use Gemini/OpenAI voice or type.");
          }
        };
        recognition.start();
        if (!cancelled) start();
      } catch { finish("Browser dictation unavailable. Type your question instead."); }
      return;
    }
    setPending(true);
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (cancelled) return release();
      const recorder = new MediaRecorder(stream, { mimeType: format, audioBitsPerSecond: 64000 });
      meter = monitorSilence(stream);
      const chunks: Blob[] = [];
      const started = performance.now();
      let stopped: number | undefined;
      let bytes = 0;
      stop = abort = () => {
        if (stopped !== undefined || recorder.state !== "recording") return;
        stopped = performance.now();
        try { recorder.requestData(); } catch { /* stop still emits the final chunk. */ }
        recorder.stop();
      };
      recorder.ondataavailable = event => {
        bytes += event.data.size;
        if (bytes > recordingLimit && stopped === undefined) stop();
        else if (bytes <= recordingLimit) chunks.push(event.data);
      };
      recorder.onerror = () => finish("Recording failed. Try browser dictation or type.");
      recorder.onstop = async () => {
        release();
        if (cancelled) return;
        if ((stopped ?? performance.now()) - started < 400 || meter?.silent()) return finish(noSpeech);
        if (bytes < 128) return finish(noAudio);
        if (bytes > recordingLimit) return finish("Record a shorter, audible instruction.");
        setElapsed(null);
        setPending(true);
        try {
          const effectiveMime = recorder.mimeType || format;
          const data = await audioData(new Blob(chunks, { type: effectiveMime }));
          if (cancelled) return;
          if (!data || data.length < 16 || data.length % 4 || !/^[A-Za-z0-9+/]+={0,2}$/.test(data)) return finish(noAudio);
          const transcript = await upload(data, effectiveMime.split(";")[0] as MimeType);
          if (cancelled) return;
          if (!transcript.trim()) return finish(noSpeech);
          finish();
          // The provider contract returns text without a recognition confidence.
          accept(transcript, false);
        } catch (error) {
          finish(error instanceof ApiError ? error.message : "Transcription failed. Retry or type.");
        }
      };
      recorder.start(500);
      start();
    } catch { finish("Microphone unavailable. Check access or type your instruction."); }
  }
  return { toggle, discard, elapsed, pending };
}
