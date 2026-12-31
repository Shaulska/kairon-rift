import { useCallback, useLayoutEffect, useRef, useState } from "react";
import type { MimeType } from "../../contracts/generated/http";
import { ApiError } from "./api";

const noSpeech = "No speech detected. Try speaking closer to the microphone.";

// Only these literals can reach the device. Never pass chat, proposal fields or names to synthesis.
const phrases = {
  matchups: { en: "Opened Matchups.", ru: "\u041c\u0430\u0442\u0447\u0430\u043f\u044b \u043e\u0442\u043a\u0440\u044b\u0442\u044b." },
  meta: { en: "Opened Meta.", ru: "\u041c\u0435\u0442\u0430 \u043e\u0442\u043a\u0440\u044b\u0442\u0430." },
  forge: { en: "Opened Draft Forge.", ru: "\u041a\u0443\u0437\u043d\u0438\u0446\u0430 \u043e\u0442\u043a\u0440\u044b\u0442\u0430." },
  research: { en: "Opened Research.", ru: "\u041b\u0430\u0431\u043e\u0440\u0430\u0442\u043e\u0440\u0438\u044f \u043e\u0442\u043a\u0440\u044b\u0442\u0430." },
  scouting: { en: "Opened Scouting.", ru: "\u0421\u043a\u0430\u0443\u0442\u0438\u043d\u0433 \u043e\u0442\u043a\u0440\u044b\u0442." },
  signals: { en: "Opened Scrims.", ru: "\u0421\u043a\u0440\u0438\u043c\u044b \u043e\u0442\u043a\u0440\u044b\u0442\u044b." },
  playbook: { en: "Opened Playbook.", ru: "\u041f\u043b\u0435\u0439\u0431\u0443\u043a \u043e\u0442\u043a\u0440\u044b\u0442." },
  clash: { en: "Opened Clash.", ru: "\u041a\u043b\u0430\u0448 \u043e\u0442\u043a\u0440\u044b\u0442." },
  kit: { en: "Opened Kit Inspector.", ru: "\u0423\u043c\u0435\u043d\u0438\u044f \u043e\u0442\u043a\u0440\u044b\u0442\u044b." },
  tasks: { en: "Role task draft ready for review.", ru: "\u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u0437\u0430\u0434\u0430\u0447\u0438 \u043f\u043e \u0440\u043e\u043b\u044f\u043c." },
  plan: { en: "Plan draft ready for review.", ru: "\u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u0447\u0435\u0440\u043d\u043e\u0432\u0438\u043a \u043f\u043b\u0430\u043d\u0430." },
  draft: { en: "Draft preview ready for review. Confirm manually to apply.", ru: "\u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u0434\u0440\u0430\u0444\u0442. \u041d\u0443\u0436\u043d\u043e \u0440\u0443\u0447\u043d\u043e\u0435 \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0435\u043d\u0438\u0435." },
};

export function turnLanguage(text: string) {
  if (/[\u0456\u0457\u0454\u0491]/i.test(text)) return;
  if (/[\u0430-\u044f\u0451]/i.test(text)) return "ru";
  if (/[a-z]/i.test(text) && !/[^\p{ASCII}\p{P}\p{Z}]/u.test(text)) return "en";
}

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

  function say(key: keyof typeof phrases, question: string) {
    if (!enabled || document.hidden || !document.hasFocus()) return;
    stop();
    try {
      const synth = window.speechSynthesis;
      const local = synth?.getVoices().filter(v => v.localService === true);
      const language = turnLanguage(question);
      const voice = local?.find(v => v.lang.toLowerCase().split(/[-_]/)[0] === language);
      if (!language || !voice || !window.SpeechSynthesisUtterance) return setSilent(true);
      const message = new SpeechSynthesisUtterance(phrases[key][language]);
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
                         fail: (error: string) => void, upload?: (data: string, mime: MimeType) => Promise<string>,
                         locale?: string) {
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
        recognition.lang = locale || navigator.language || "en-US";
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
