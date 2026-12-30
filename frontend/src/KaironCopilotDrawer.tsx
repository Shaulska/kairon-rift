import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type {
  CopilotChatRequest, CopilotChatResponse, CopilotProvider, CopilotStatusResponse, MimeType,
} from "../../contracts/generated/http";
import { ApiError, copilotApi, copilotStorage, currentClashPool, requireCurrentContext } from "./api";
import { CopilotActionCards } from "./CopilotActionCards";
import { Brand } from "./Design";
import { Icon } from "./Icons";
import { KaironIcon } from "./components/icons";
import type { CopilotProps } from "./KaironCopilotOrb";
import { readStorage, writeStorage } from "./storage";
import { normalizeLolTranscript } from "./lolPhoneticNormalizer";
import { viewTitle, useWorkspaceShell, type Receipt, type Subject } from "./WorkspaceShellContext";

type Provider = CopilotProvider["provider"];
type Settings = {
  owner: string;
  mode: CopilotChatResponse["mode_used"] | "auto";
  provider: Provider;
  model: string;
  custom: boolean;
  key: string;
};
type Props = CopilotProps & {
  open: boolean;
  close: () => void;
  status: CopilotStatusResponse | null;
  setStatus: (status: CopilotStatusResponse) => void;
  setActivity: (state: string) => void;
};
const workflows = [
  ["Build 5-min Tactical Brief", "tactical_brief", "plan-edit"],
  ["Draft Options & Next Step", "draft_plan", "draft-pick"],
  ["Generate Role Tasks", "role_tasks", "coach-decision"],
  ["Top Pro Meta & Scouting", "auto", "contour-intel"],
] as const;
type Turn = {
  id: number; question: string; answer: CopilotChatResponse; subject: string; scope: string;
  generation: number; receipt?: Receipt; shown?: { scope: string; generation: number };
};
const labels: Record<Provider, string> = {
  gemini: "Google Gemini", anthropic: "Anthropic (Claude)", openai: "OpenAI (GPT)",
};
const consoleLinks: Record<Provider, string> = {
  gemini: "https://aistudio.google.com/api-keys",
  anthropic: "https://platform.claude.com/keys/api-keys",
  openai: "https://platform.openai.com/api-keys",
};
const demoNotice = "Server Demo AI is for public or fictional examples. Keep private rosters and scrims out of chat and voice.";
const noSpeech = "No speech detected. Try speaking closer to the microphone.";

function loadSettings(owner: string): Settings {
  const defaults: Settings = { owner, mode: "auto", provider: "gemini", model: "", custom: false, key: "" };
  try {
    const stored = JSON.parse(readStorage("sessionStorage", copilotStorage) ?? "null");
    if (stored?.owner !== owner) return defaults;
    if (typeof stored.provider !== "string" || !Object.hasOwn(labels, stored.provider)) {
      return defaults;
    }
    if (["auto", "byok", "demo", "deterministic"].includes(stored.mode)
        && typeof stored.key === "string" && typeof stored.model === "string") {
      return { owner, provider: stored.provider, mode: stored.mode, key: stored.key,
        model: stored.model, custom: stored.custom === true };
    }
  } catch { /* An unreadable tab preference is safe to discard. */ }
  return defaults;
}

type Recognition = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  start(): void;
  stop(): void;
  abort(): void;
  onresult: (event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
  onerror: (event: { error: string }) => void;
  onend: () => void;
};
const speech = window as Window & {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
const Speech = speech.SpeechRecognition ?? speech.webkitSpeechRecognition;
const formats = ["audio/webm;codecs=opus", "audio/mp4", "audio/webm", "audio/ogg;codecs=opus"];
const format = typeof MediaRecorder !== "undefined" && typeof navigator.mediaDevices?.getUserMedia === "function"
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

// Use the loudest sampled frame so that a pause does not erase a short instruction.
function monitorSilence(stream: MediaStream) {
  let context: AudioContext | undefined;
  let timer: number | undefined;
  let sampled = false;
  let audible = false;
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
      if (Math.sqrt(power) >= 0.003) {
        audible = true;
        close();
      }
    }, 40);
  } catch { close(); } // Duration still applies without Web Audio.
  return { close, silent: () => sampled && !audible };
}

function useVoice(open: boolean, accept: (text: string) => void, fail: (error: string) => void,
                  upload?: (data: string, mime: MimeType) => Promise<string>) {
  const [elapsed, setElapsed] = useState<number | null>(null);
  const [pending, setPending] = useState(false);
  const capture = useRef<{ stop(): void; cancel(): void } | null>(null);
  useEffect(() => {
    if (!open) return;
    return () => {
      capture.current?.cancel();
      capture.current = null;
      setElapsed(null);
      setPending(false);
    };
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
      cancel: () => { cancelled = true; release(); abort(); },
    };
    fail("");
    if (!upload || !format) {
      if (!Speech) return finish("Dictation unavailable. Type your question instead.");
      try {
        const recognition = new Speech();
        recognition.lang = navigator.language || "en-US";
        recognition.interimResults = false;
        recognition.continuous = false;
        stop = () => recognition.stop();
        abort = () => recognition.abort();
        recognition.onresult = event => {
          if (!cancelled) accept(Array.from(event.results, row => row[0].transcript).join(" "));
          finish();
        };
        recognition.onend = () => finish();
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
        if (recorder.state !== "recording") return;
        stopped = performance.now();
        try { recorder.requestData(); } catch { /* stop still emits the final chunk. */ }
        recorder.stop();
      };
      recorder.ondataavailable = event => {
        bytes += event.data.size;
        if (bytes > recordingLimit) stop();
        else chunks.push(event.data);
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
          if (!cancelled) accept(transcript);
          finish();
        } catch (error) {
          finish(error instanceof ApiError ? error.message : "Transcription failed. Retry or type.");
        }
      };
      recorder.start(500);
      start();
    } catch { finish("Microphone unavailable. Check access or type your instruction."); }
  }
  return { toggle, elapsed, pending };
}

function SettingsIcon() {
  return <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
    <path strokeLinejoin="round" d="M10 2h4l.6 2.6 2.1 1.2 2.6-.7 2 3.5-1.9 1.9v3l1.9 1.9-2 3.5-2.6-.7-2.1 1.2L14 22h-4l-.6-2.6-2.1-1.2-2.6.7-2-3.5 1.9-1.9v-3L2.7 8.6l2-3.5 2.6.7 2.1-1.2Z" />
    <circle cx="12" cy="12" r="3.5" />
  </svg>;
}

export function KaironCopilotDrawer({ auth, open, close, state, host, view, onError, status, setStatus, setActivity,
  forgeAsk, consumeForgeAsk }: Props) {
  const owner = JSON.stringify([auth.auth_mode, auth.principal?.actor_id, auth.principal?.team_id]);
  const [options, setOptions] = useState(() => loadSettings(owner));
  const [settings, showSettings] = useState(false);
  const sequence = useRef(0);
  const { display } = useWorkspaceShell();
  const generation = useRef(0);
  const voiceGeneration = useRef(0);
  const [thread, setThread] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");
  const [staleContext, setStaleContext] = useState(false);
  const setupAction = useRef<HTMLButtonElement>(null);
  const [limited, setLimited] = useState(false);
  const [browserVoice, setBrowserVoice] = useState(false);
  const [copied, setCopied] = useState(-1);
  const editor = useRef<HTMLTextAreaElement>(null);
  const stream = useRef<HTMLDivElement>(null);
  const panel = useRef<HTMLElement>(null);
  const task = useRef<AbortController | null>(null);
  const pendingQuestion = useRef("");

  const api = copilotApi(auth);
  const { provider, model, key } = options;
  useEffect(() => {
    // Rewrite old tab settings without obsolete fields or credentials from a removed provider.
    writeStorage("sessionStorage", copilotStorage, JSON.stringify(options));
  }, [options]);
  const mode = options.mode === "auto" || (options.mode === "demo" && !status?.demo_enabled)
    ? status?.demo_enabled ? "demo" : "deterministic" : options.mode;
  const byok = mode === "byok";
  const selected = byok ? provider : mode === "demo" ? status?.demo_provider : null;
  const providerInfo = status?.supported_providers.find(item => item.provider === selected);
  const custom = options.custom || Boolean(model && !providerInfo?.suggested_models.includes(model));
  const modelId = custom ? model.trim() : model || providerInfo?.default_model;
  const safeModel = modelId && !/^(sk-|AIza|Bearer)/i.test(modelId) && !(key && modelId.includes(key));
  const secure = location.protocol === "https:";
  const ready = Boolean(selected && (byok ? key && secure && safeModel : status?.demo_remaining_today));
  const needsSetup = byok && !ready;
  const config = byok ? { provider, model: modelId } : {};
  const credential = byok ? key : "";
  const demoVoice = status?.demo_enabled && (mode === "demo" || status.demo_remaining_today > 0)
    && status.supported_providers.find(item => item.provider === status.demo_provider && item.supports_stt);
  const directVoice = byok && providerInfo?.supports_stt;
  const voiceProvider = mode === "deterministic" ? null : directVoice ? providerInfo : demoVoice;
  const useProviderVoice = Boolean(!browserVoice && ready && voiceProvider && format);
  const canDictate = Boolean(Speech && (browserVoice || !voiceProvider));
  const workspace_id = state?.workspace_id;
  const context_id = state?.context_ref.immutable_context_id;
  const label = byok ? "BYOK · " + (safeModel ? modelId : labels[provider]) : mode === "demo"
    ? `Server Demo AI · ${status?.demo_model} · ${status?.demo_remaining_today}/${status?.demo_daily_limit}`
    : "Deterministic · Offline";

  function update(change: Partial<Settings>) {
    setBrowserVoice(false);
    setLimited(false);
    setOptions({ ...options, ...change });
    setNote("");
  }

  function feedback(error: unknown) {
    if (error instanceof ApiError && error.status === 401) return onError(error);
    setStaleContext(error instanceof ApiError && error.status === 409 && error.code === "STALE_CONTEXT");
    setLimited(error instanceof ApiError && error.status === 429);
    setNote(error instanceof ApiError ? error.message : "No response. Retry or choose offline mode.");
  }

  async function refreshSeries() {
    pendingQuestion.current = "";
    setBusy("Refreshing series…");
    try {
      await host.refreshWorkspace();
      setStaleContext(false);
      setNote("");
    } catch {
      setNote("Could not refresh the series. Retry when connected.");
    } finally {
      setBusy("");
      requestAnimationFrame(() => editor.current?.focus());
    }
  }

  function refresh() {
    const signal = task.current?.signal;
    if (signal) void api.status(signal).then(setStatus).catch(() => {});
  }

  async function transcribe(audio_base64: string, mime_type: MimeType) {
    const controller = new AbortController();
    task.current = controller;
    try {
      const clip = { audio_base64, mime_type, workspace_id };
      const result = directVoice
        ? await api.transcribe({ ...clip, mode: "byok", provider, model: modelId }, key, controller.signal)
        : await api.transcribe({ ...clip, mode: "demo" }, "", controller.signal);
      return result.transcript;
    } catch (error) {
      if (!controller.signal.aborted) {
        feedback(error);
        if (error instanceof ApiError && error.status === 400 && error.code === "STT_UNAVAILABLE") {
          setBrowserVoice(true);
        }
      }
      throw error;
    } finally {
      if (!controller.signal.aborted) refresh();
      task.current = null;
    }
  }

  const subject: Subject = display?.view === view ? display.subject : {};
  const branch = subject.forge_context;
  const token = JSON.stringify([owner, auth.principal?.role, auth.grants, workspace_id, context_id, view, mode, provider, modelId, subject,
    display?.evaluation, display?.filter, display?.sort, display?.search, host.blockedReason]);
  useLayoutEffect(() => { generation.current++; }, [token]);
  const scope = JSON.stringify([token, view === "clash" ? currentClashPool() : null]);
  const active = useRef(scope);
  useLayoutEffect(() => { active.current = scope; }, [scope]);
  const voice = useVoice(open, text => {
    if (voiceGeneration.current !== generation.current) {
      setNote("View changed during dictation. Record again for this view.");
      return;
    }
    const ids = branch ? [...(branch.ally_slots ?? []), ...(branch.enemy_slots ?? [])].map(s => s.champion_id)
      : state?.draft.actions.map(action => action.champion_id);
    const value = [draft, normalizeLolTranscript(text.trim(), ids)].filter(Boolean).join(" ");
    setDraft(value);
    if (value.length > 2000) setNote("Shorten the instruction to 2,000 characters.");
    requestAnimationFrame(() => editor.current?.focus());
  }, setNote, useProviderVoice ? transcribe : undefined);
  const recording = voice.elapsed !== null;
  const pending = Boolean(busy || voice.pending);
  const blocked = pending || recording;
  const prompts = [
    state ? view === "forge" ? "Compare our remaining Fearless options" : "Summarize our Game " + state.series.game_no + " draft options"
      : "Which champions have a meta sample?",
    state && view !== "research" ? "Explain cooldowns and patch changes for our draft" : "When should we prepare for Baron?",
    "Prepare early, mid and late game talking points",
  ];

  useEffect(() => {
    setActivity(!open ? "idle" : recording ? "listening" : pending ? "thinking" : "idle");
  }, [open, pending, recording, setActivity]);
  useEffect(() => {
    if (!open) return;
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !event.isComposing && !document.querySelector("dialog[open]")) { event.stopPropagation(); close(); }
    };
    document.addEventListener("keydown", escape, true);
    return () => document.removeEventListener("keydown", escape, true);
  }, [open, close]);
  useEffect(() => {
    if (open) (editor.current ?? panel.current)?.focus({ preventScroll: true });
    else setBusy("");
    return () => { task.current?.abort(); task.current = null; };
  }, [open, settings]);
  useEffect(() => {
    const log = stream.current;
    if (!log) return;
    const turns = log.querySelectorAll(".kc-turn");
    const last = turns[turns.length - 1];
    if (busy) log.scrollTop = log.scrollHeight;
    else if (last) {
      const focus = last.querySelector('[data-kind="navigate_ui"] [role="status"]') ? last.querySelector("article")! : last;
      log.scrollTop += focus.getBoundingClientRect().top - log.getBoundingClientRect().top - 8;
    }
  }, [thread, busy, settings]);

  useEffect(() => {
    if (!open || !forgeAsk) return;
    if (settings) { showSettings(false); return; }
    if (blocked) return;
    consumeForgeAsk();
    if (view !== "forge" || !branch || JSON.stringify(branch) !== JSON.stringify(forgeAsk)) {
      setNote("Forge changed. Send the visible lineup again.");
      return;
    }
    void run("Explain this hypothetical Forge lineup’s synergies, counterplay and conditional cooldown windows. Check opposing lane samples.", "auto");
  }, [open, view, forgeAsk, settings, blocked]);

  async function run(question?: string, requested_intent: CopilotChatRequest["requested_intent"] = "auto") {
    if (task.current || blocked) return;
    if (needsSetup) {
      setNote(status?.demo_enabled
        ? "Enter an API key or switch to Server Demo AI or Offline to send."
        : "Enter an API key or switch to Offline to send.");
      setupAction.current?.focus();
      return;
    }
    setStaleContext(false);
    if (mode === "demo" && !ready) {
      setLimited(true);
      setNote("Server Demo AI quota reached. Resets at midnight UTC.");
      return;
    }
    const controller = new AbortController();
    task.current = controller;
    setNote("");
    setLimited(false);
    pendingQuestion.current = question ? (draft.trim() === question ? draft : question) : "";
    setBusy(question ? "Checking evidence…" : "Testing connection…");
    try {
      if (!question) {
        const result = await api.test({ ...config, provider }, credential, controller.signal);
        if (!controller.signal.aborted) setNote(result.detail + " · " + result.latency_ms + " ms");
        return;
      }
      const id = ++sequence.current;
      const frozen = generation.current;
      const clash_context = view === "clash" ? currentClashPool() : undefined;
      const frozenScope = JSON.stringify([token, clash_context ?? null]);
      active.current = frozenScope;
      const title = branch ? "Forge · Branch " + branch.branch + " · revision " + branch.branch_revision
        : subject.kit_context ? "Kit · " + subject.kit_context.champion_id : viewTitle(view, state);
      const current = thread.filter(t => !t.answer.brief_draft && t.scope === frozenScope && t.generation === frozen);
      const messages = current.slice(-5).flatMap(t => [
        { role: "user", content: t.question }, { role: "assistant", content: t.answer.reply },
      ]);
      messages.push({ role: "user", content: question });
      const answer = await api.chat({ ...config, mode, requested_intent, workspace_id, context_id, active_view: view,
        ...subject, clash_context, thread_context: current.at(-1)?.answer.resolved_context,
        messages: messages as CopilotChatRequest["messages"] }, credential, controller.signal);
      if (controller.signal.aborted) return;
      requireCurrentContext(context_id ?? "", answer.context_id ?? "");
      if (status) setStatus({ ...status, demo_remaining_today: answer.demo_remaining_today });
      const show = answer.proposed_actions?.find(action => action.kind === "navigate_ui" && action.auto_apply);
      const changed = frozen !== generation.current || active.current !== frozenScope || id !== sequence.current ||
        (view === "clash" && JSON.stringify(clash_context) !== JSON.stringify(currentClashPool()));
      const player = answer.brief_draft?.audience === "PLAYER_SAFE";
      const turn = { id, question: player ? "Player preview · " + (answer.brief_draft?.template === "custom"
        ? answer.brief_draft.role_ids.join(" + ") || "All roles" : "") : question, answer, scope: frozenScope, generation: frozen, subject: title };
      setThread(old => [...old.filter(t => !answer.brief_draft || t.answer.brief_draft?.template !== "custom"), turn].slice(-6));
      if (show?.kind === "navigate_ui" && !changed) {
        void host.navigateView(show.view, show).then(receipt => {
          // A verified read-only destination is current until the next change. Keep
          // the original scope for history and never rebind a write proposal.
          const shown = receipt.applied && answer.proposed_actions?.length === 1 && !answer.tactical_brief
            ? { scope: active.current, generation: generation.current } : undefined;
          setThread(old => old.map(t => t.id === id ? { ...t, receipt, shown } : t));
        });
      }
      setDraft("");
      setCopied(-1);
    } catch (error) {
      if (!controller.signal.aborted) {
        if (question) setDraft(question);
        feedback(error);
        refresh();
      }
    } finally {
      if (!controller.signal.aborted) {
        task.current = null;
        setBusy("");
        requestAnimationFrame(() => editor.current?.focus({ preventScroll: true }));
      }
    }
  }

  function cancelChat() {
    task.current?.abort();
    task.current = null;
    setBusy("");
    setDraft(pendingQuestion.current);
    setNote("Cancelled. A request already sent may count toward your limit.");
    requestAnimationFrame(() => editor.current?.focus({ preventScroll: true }));
  }

  const starters = (
    <div className="kc-workflows">
      {workflows.map(([text, intent, icon]) => (
        <button key={intent} type="button" disabled={blocked || needsSetup || draft.length > 2000}
          onClick={() => void run(draft.trim() || text, intent)}>
          <KaironIcon name={icon} size={17} />{text}
        </button>
      ))}
    </div>
  );
  const time = voice.elapsed ?? 0;
  const voiceHint = useProviderVoice && voiceProvider
    ? byok && !directVoice
      ? "Voice via Server Demo AI (" + labels[voiceProvider.provider] + ") · Chat via " + labels[provider]
      : "Voice via " + labels[voiceProvider.provider]
    : canDictate ? "Browser dictation may send audio to your browser provider." : "Dictation unavailable. Type instead.";
  return (
    <aside id="kc-drawer" aria-label="Kairon Copilot" className="kc-panel" hidden={!open} tabIndex={-1} ref={panel}>
      <header>
        <Brand compact />
        <div className="kc-title">
          <strong>Ask Kairon</strong>
          <span className="kc-mode">{label}</span>
        </div>
        <button type="button" title="Copilot settings" aria-label="Copilot settings" aria-pressed={settings}
          disabled={blocked} onClick={() => { showSettings(!settings); setNote(""); setLimited(false); }}><SettingsIcon /></button>
        <button type="button" title="Clear thread" aria-label="Clear thread" disabled={blocked || (!thread.length && !draft)}
          onClick={() => { setThread([]); setDraft(""); setNote(""); setCopied(-1); }}>
          <Icon name="refresh" size={17} />
        </button>
        <button type="button" title="Close (Esc)" aria-label="Close Copilot" onClick={close}><Icon name="close" size={19} /></button>
      </header>
      {settings ? (
        <div className="kc-settings">
          <h2>Provider &amp; API key</h2>
          <label>Mode
            <select value={mode} disabled={pending} onChange={e => update({ mode: e.target.value as Settings["mode"] })}>
              {status?.demo_enabled && <option value="demo">Server Demo AI</option>}
              <option value="byok">My API key (BYOK)</option>
              <option value="deterministic">Deterministic Offline</option>
            </select>
          </label>
          {byok ? (
            <>
              <label>Provider
                <select disabled={pending} value={provider} onChange={e => update({
                  provider: e.target.value as Provider, key: "", model: "", custom: false,
                })}>
                  {status?.supported_providers.map(p => (
                    <option key={p.provider} value={p.provider}>{labels[p.provider]}</option>
                  ))}
                </select>
              </label>
              <label>Model
                <select value={custom ? "__custom__" : modelId ?? ""} disabled={pending || !providerInfo}
                  onChange={e => update(e.target.value === "__custom__"
                    ? { custom: true, model: "" } : { custom: false, model: e.target.value })}>
                  {providerInfo?.suggested_models.map(id => (
                    <option key={id} value={id}>{id}{id === providerInfo.default_model && " (default)"}</option>
                  ))}
                  <option value="__custom__">Custom model ID…</option>
                </select>
              </label>
              {custom && <label>Custom model ID
                <input value={model} maxLength={128} spellCheck={false} autoComplete="off" disabled={pending}
                  onChange={e => update({ model: e.target.value })} />
              </label>}
              <label>API key
                <input aria-describedby="kc-key-notice" type="password" autoComplete="off" spellCheck={false} value={key} disabled={pending}
                  maxLength={1024} onChange={e => update({ key: e.target.value.trim() })} />
              </label>
              <small id="kc-key-notice">Your key is stored in this browser tab. For each request, our server forwards it
                over HTTPS to your selected provider and never saves it. Clear the key on shared devices.</small>
              <a href={consoleLinks[provider]} target="_blank" rel="noopener noreferrer">
                Create API key · {labels[provider]}
              </a>
              {provider === "gemini" && <small>Sign in to Google AI Studio, select a project, and create a key.
                A limited free tier is available for eligible use. Eligible Google AI Pro members can also claim
                USD 10/month in developer credits through the Google Developer Program. Check model limits and billing.
                Consumer chat logins are not API keys.</small>}
              {!secure && <small>Keys require HTTPS. Use offline mode here.</small>}
              <div className="kc-actions">
                <button type="button" disabled={!ready || pending} onClick={() => void run()}>Test connection</button>
                <button type="button" disabled={pending || !key} onClick={() => update({ key: "" })}>Clear key</button>
              </div>
            </>
          ) : mode === "demo" ? (
            <>
              <p>No key needed. Use public or fictional examples. Chat and transcription share your team’s daily limit.
                Resets at midnight UTC.</p>
            </>
          ) : <p>Uses the saved series, cached references and tactical rules. Chat stays on this server.</p>}
          <small>Up to five recent turns stay within this subject and provider.</small>
          <small><a href="/privacy/" target="_blank" rel="noopener noreferrer">Privacy Policy · Chat, keys and voice dictation</a></small>
          {busy && <p role="status">{busy}</p>}
          {note && <p role="status">{note}</p>}
          <button type="button" className="kc-primary" disabled={pending}
            onClick={() => { showSettings(false); setNote(""); setLimited(false); }}>Back to chat</button>
        </div>
      ) : (
        <>
          <div className="kc-context">
            <KaironIcon name={view === "forge" ? "contour-draft" : "coach-decision"} size={18} />
            <span>{viewTitle(view, state)}{state && " · Game " + state.series.game_no + " · " + state.series.teams.map(t => t.name).join(" vs ")}</span>
          </div>
          <div ref={stream} className="kc-stream" role="log" aria-label="Coaching thread" aria-live="polite">
            {!thread.length && !busy && (
              <div className="kc-starters">
                <h2>What should we check?</h2>
                {starters}
                {prompts.map((text, i) => (
                  <button key={text} type="button" disabled={blocked || needsSetup} onClick={() => void run(text)}>
                    <KaironIcon name={i === 0 ? "draft-pick" : i === 1 ? "action-window" : "plan-edit"} size={19} />
                    <span>{text}</span><Icon name="chevron" size={16} />
                  </button>
                ))}
              </div>
            )}
            {thread.map(({ id, question, answer, generation: sent, scope: original, subject: title, receipt, shown }, index) => (
              <div key={id} className="kc-turn">
                <p className="kc-question">{question}</p>
                <article>
                  <div className="kc-byline">
                    <strong>Kairon</strong>
                    <span>{answer.mode_used === "deterministic" ? "Deterministic" : answer.mode_used === "demo" ? "Server Demo AI" : "BYOK"}</span>
                    <button type="button" aria-label={copied === index ? "Copied" : "Copy answer"}
                      onClick={async () => {
                        try { await navigator.clipboard.writeText(answer.reply); setCopied(index); }
                        catch { setNote("Clipboard blocked. Select the answer to copy it."); }
                      }}><Icon name={copied === index ? "check" : "copy"} size={16} /></button>
                  </div>
                  {answer.fallback_code === "UNAVAILABLE_SCOPE"
                    ? <strong className="kc-scope">Outside available scope</strong>
                    : answer.fallback_reason && <small>{answer.fallback_reason} Showing offline guidance.</small>}
                  {answer.resolved_context && (!!answer.resolved_context.champion_ids?.length ||
                    answer.resolved_context.role || answer.resolved_context.opponent_team) &&
                    <small>{["Context", ...answer.resolved_context.champion_ids?.map(cid =>
                      host.catalog?.champions.find(c => c.id === cid)?.name ?? cid) ?? [],
                      answer.resolved_context.role?.replace(/(.)(.*)/, (_, a, b) => a + b.toLowerCase()),
                      answer.resolved_context.opponent_team].filter(Boolean).join(" · ")}</small>}
                  {((shown?.generation ?? sent) !== generation.current || scope !== (shown?.scope ?? original)) &&
                    <strong className="kc-scope">{title} · View changed since this answer</strong>}
                  <p>{answer.reply}</p>
                  {answer.context_id && answer.context_id !== context_id && <small>Earlier series revision</small>}
                  <CopilotActionCards revision={branch?.branch_revision} projection={api.projection} discard={() => {
                    setThread(old => old.filter(t => t.id !== id));
                    editor.current?.focus();
                  }} stale={sent !== generation.current || scope !== original || !open && !!answer.brief_draft} receipt={receipt} host={host} state={state} answer={answer} close={close} />
                  {answer.citations.length > 0 && <details>
                    <summary>{answer.grounding_status === "VERIFIED" ? "Evidence checks passed" : "Offline fallback"} · Sources</summary>
                    {answer.citations.map(c => <small key={c}>{c}</small>)}
                  </details>}
                </article>
              </div>
            ))}
            {thread.length > 0 && !busy && starters}
            {busy && <p role="status">{busy}</p>}
          </div>
          <form className="kc-compose" onSubmit={e => { e.preventDefault(); if (draft.trim()) void run(draft.trim()); }}>
            {needsSetup && <div className="kc-setup">
              <p id="kc-setup-reason">{!key ? "BYOK mode needs an API key to send messages."
                : !secure ? "BYOK mode requires HTTPS." : "Choose a model in Settings to send messages."}</p>
              <div className="kc-actions">
                <button type="button" ref={status?.demo_enabled ? null : setupAction} disabled={blocked} onClick={() => showSettings(true)}>Enter API Key</button>
                {status?.demo_enabled && <button type="button" ref={setupAction} disabled={blocked}
                  onClick={() => update({ mode: "demo" })}>Use Server Demo AI</button>}
                <button type="button" disabled={blocked} onClick={() => update({ mode: "deterministic" })}>Use Offline</button>
              </div>
            </div>}
            {note && <p role="status">{note}</p>}
            {staleContext && <button type="button" disabled={blocked}
              onClick={() => void refreshSeries()}>Refresh series</button>}
            {limited && <div className="kc-actions">
              <button type="button" disabled={blocked} onClick={() => { update({ mode: "byok" }); showSettings(true); }}>
                Open BYOK Settings
              </button>
              <button type="button" disabled={blocked} onClick={() => update({ mode: "deterministic" })}>
                Use Deterministic Offline
              </button>
            </div>}
            {mode === "demo" && <small>{demoNotice}</small>}
            {byok && ready && <small>Sending shares this thread and series context with {labels[provider]}. Use approved data only.
              {useProviderVoice && !directVoice && " Voice uses one Server Demo AI request. Use public examples only."}</small>}
            <textarea aria-label="Copilot question" ref={editor} value={draft} rows={2} maxLength={2000}
              aria-describedby={needsSetup ? "kc-setup-reason" : undefined}
              placeholder="Ask about a pick, timing or trade…" readOnly={blocked} onChange={e => setDraft(e.target.value)}
              onKeyDown={e => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  if (!blocked && draft.trim() && draft.length <= 2000) void run(draft.trim());
                }
              }} />
            <div className="kc-controls">
              <button type="button" aria-pressed={recording} aria-label={recording ? "Stop recording" : "Record voice instruction"}
                disabled={pending || (!useProviderVoice && !canDictate)} title={voiceHint} onClick={() => { setLimited(false); if (!recording) voiceGeneration.current = generation.current; void voice.toggle(); }}>
                {recording ? <Icon name="pause" size={18} /> :
                  <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" stroke="currentColor" fill="none" strokeWidth="1.8" strokeLinecap="round">
                    <rect x="9" y="2" width="6" height="13" rx="3" /><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-3 0h6" />
                  </svg>}
              </button>
              <small className={recording ? "kc-clock" : ""}>{recording
                ? Math.floor(time / 60) + ":" + String(time % 60).padStart(2, "0") + " / 1:00"
                : voice.pending ? "Processing voice…" : voiceHint}</small>
              {busy && pendingQuestion.current
                ? <button key="cancel" type="button" onClick={cancelChat}>Cancel</button>
                : <button type="submit" aria-label="Send question" className="kc-primary"
                    title={needsSetup ? "Add an API key in Settings or switch mode" : undefined}
                    disabled={blocked || !draft.trim() || draft.length > 2000}><Icon name="arrow" size={19} /></button>}
            </div>
          </form>
        </>
      )}
    </aside>
  );
}
