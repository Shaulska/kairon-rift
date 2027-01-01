import { Activity, useEffect, useLayoutEffect, useRef, useState } from "react";
import type {
  CopilotChatRequest, CopilotChatResponse, CopilotNavigateAction, CopilotProvider, CopilotStatusResponse, CopilotSpeechContext, MimeType,
} from "../../contracts/generated/http";
import { api as workspaceApi, ApiError, copilotApi, copilotStorage, currentClashPool, requireCurrentContext } from "./api";
import { CopilotActionCards } from "./CopilotActionCards";
import { Brand } from "./Design";
import { Icon } from "./Icons";
import { KaironIcon } from "./components/icons";
import type { CopilotProps } from "./KaironCopilotOrb";
import { readStorage, writeStorage } from "./storage";
import { format, Speech, turnLanguage, useAcknowledgments, useVoice } from "./useVoice";
import { normalizeLolTranscript, safeVoiceNavigation } from "./lolPhoneticNormalizer";
import { AgentContext } from "./AgentContext";
import { useSeriesScout } from "./CoachEvidence";
import { speechContext, subjectIds } from "./speechContext";
import { viewTitle, useWorkspaceShell, type Receipt, type Subject } from "./WorkspaceShellContext";

type Provider = CopilotProvider["provider"];
type VoiceLanguage = NonNullable<CopilotSpeechContext["language_hint"]>;
const voiceLanguages: readonly [code: VoiceLanguage, label: string, locale?: string][] = [
  ["auto", "Auto-detect"],
  ["en", "English (US / Pro LoL)", "en-US"],
  ["zh", "Chinese (ZH)", "zh-CN"],
  ["es", "Spanish (ES)", "es-ES"],
  ["fr", "French (FR)", "fr-FR"],
  ["pt", "Portuguese (PT)", "pt-BR"],
  ["de", "German (DE)", "de-DE"],
  ["ja", "Japanese (JA)", "ja-JP"],
  ["vi", "Vietnamese (VI)", "vi-VN"],
  ["tr", "Turkish (TR)", "tr-TR"],
  ["ko", "Korean (KO)", "ko-KR"],
  ["pl", "Polish (PL)", "pl-PL"],
  ["ru", "Russian (RU)", "ru-RU"],
];
type Settings = {
  owner: string;
  mode: CopilotChatResponse["mode_used"] | "auto";
  provider: Provider;
  model: string;
  custom: boolean;
  spoken: boolean;
  voiceLanguage: VoiceLanguage;
  key: string;
};
const phases = {
  idle: "Idle", listening: "Listening", transcribing: "Transcribing", needs_review: "Needs review",
  thinking: "Thinking", acting: "Acting", applied: "Applied", interrupted: "Interrupted", failed: "Failed",
};
type Phase = keyof typeof phases;

type Props = CopilotProps & {
  open: boolean;
  sheet: boolean;
  scale: number;
  close: () => void;
  status: CopilotStatusResponse | null;
  setStatus: (status: CopilotStatusResponse) => void;
  setActivity: (state: string) => void;
};
const workflows = [
  ["Build 5-min Tactical Brief", "tactical_brief", "plan-edit", "Tactical brief"],
  ["Draft Options & Next Step", "draft_plan", "draft-pick", "Draft options"],
  ["Generate Role Tasks", "role_tasks", "coach-decision", "Role tasks"],
  ["Top Pro Meta & Scouting", "auto", "contour-intel", "Meta & scouting"],
] as const;
type Turn = {
  id: number; question: string; answer: CopilotChatResponse; subject: string; scope: string;
  generation: number; receipt?: Receipt;
  destination?: string;
  back?: { view: CopilotProps["view"]; filters: Partial<CopilotNavigateAction> };
};
function evidenceLabel(answer: CopilotChatResponse, receipt?: Receipt) {
  const navigation = answer.proposed_actions?.find(action => action.kind === "navigate_ui" && action.auto_apply);
  if (navigation?.kind === "navigate_ui" && (!receipt?.applied || receipt.actualView !== navigation.view)) {
    return "Navigation incomplete";
  }
  if (answer.grounding_status !== "VERIFIED") return "Offline fallback";
  if (!navigation && answer.proposed_actions?.some(action => action.kind === "navigate_ui")) return "Evidence";
  return "Evidence checks passed";
}

const labels: Record<Provider, string> = {
  gemini: "Google Gemini", anthropic: "Anthropic (Claude)", openai: "OpenAI (GPT)",
};
const consoleLinks: Record<Provider, string> = {
  gemini: "https://aistudio.google.com/api-keys",
  anthropic: "https://platform.claude.com/keys/api-keys",
  openai: "https://platform.openai.com/api-keys",
};
const demoNotice = "Server Demo AI is for public or fictional examples. Keep private rosters and scrims out of chat and voice.";

function loadSettings(owner: string): Settings {
  const defaults: Settings = { owner, mode: "auto", provider: "gemini", model: "", custom: false, key: "", spoken: false, voiceLanguage: "auto" };
  try {
    const stored = JSON.parse(readStorage("sessionStorage", copilotStorage) ?? "null");
    if (stored?.owner !== owner) return defaults;
    if (typeof stored.provider !== "string" || !Object.hasOwn(labels, stored.provider)) {
      return defaults;
    }
    if (["auto", "byok", "demo", "deterministic"].includes(stored.mode)
        && typeof stored.key === "string" && typeof stored.model === "string") {
      return { owner, provider: stored.provider, mode: stored.mode, key: stored.key,
        voiceLanguage: typeof stored.voiceLanguage === "string" && voiceLanguages.some(([code]) => code === stored.voiceLanguage)
          ? stored.voiceLanguage : "auto",
        model: stored.model, custom: stored.custom === true, spoken: stored.spoken === true };
    }
  } catch { /* An unreadable tab preference is safe to discard. */ }
  return defaults;
}

async function connectionId(provider: Provider, model: string, key: string) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(key));
  return JSON.stringify([provider, model, ...new Uint8Array(digest)]);
}

function returnFilters(subject: Subject, catalog: CopilotProps["host"]["catalog"]): Partial<CopilotNavigateAction> {
  const meta = subject.meta_context;
  if (meta) return {
    role_filter: meta.role === "ALL" ? null : meta.role, champion_search: meta.search || null,
    league_filter: meta.league, from_patch: meta.from_patch, to_patch: meta.to_patch, sort_by: meta.sort_by,
  };
  const pair = subject.matchup_context;
  const name = (id?: string | null) => catalog?.champions.find(c => c.id === id)?.name;
  if (pair) return {
    matchup_lane: pair.lane, matchup_mode: pair.mode, league_filter: pair.league,
    from_patch: pair.from_patch, to_patch: pair.to_patch,
    champion_search: name(pair.champion_id), opponent_champion: name(pair.opponent_id),
    ally_partner_champion: name(pair.ally_partner_id), opponent_partner_champion: name(pair.opponent_partner_id),
  };
  return {};
}

function SettingsIcon() {
  return <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true">
    <path strokeLinejoin="round" d="M10 2h4l.6 2.6 2.1 1.2 2.6-.7 2 3.5-1.9 1.9v3l1.9 1.9-2 3.5-2.6-.7-2.1 1.2L14 22h-4l-.6-2.6-2.1-1.2-2.6.7-2-3.5 1.9-1.9v-3L2.7 8.6l2-3.5 2.6.7 2.1-1.2Z" />
    <circle cx="12" cy="12" r="3.5" />
  </svg>;
}

export function KaironCopilotDrawer({ auth, open, sheet, scale, close, state, host, view, onError, status, setStatus, setActivity,
  forgeAsk, consumeForgeAsk, switchingSeries, returnToDraft }: Props) {
  const owner = JSON.stringify([auth.auth_mode, auth.principal?.actor_id, auth.principal?.team_id]);
  const [options, setOptions] = useState(() => loadSettings(owner));
  const [settings, showSettings] = useState(false);
  const sequence = useRef(0);
  const { display, setPaletteOpen, navigateView } = useWorkspaceShell();
  const [autoRun, setAutoRun] = useState(false);
  const [phase, setPhase] = useState<Phase>("idle");
  const generation = useRef(0);
  const [thread, setThread] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState("");
  const [staleContext, setStaleContext] = useState(false);
  const setupAction = useRef<HTMLButtonElement>(null);
  const [offerOffline, setOfferOffline] = useState(false);
  const [browserVoice, setBrowserVoice] = useState(false);
  const [demoConsent, setDemoConsent] = useState(false);
  const [connection, setConnection] = useState<{ id: string; detail: string } | null>(null);
  useEffect(() => {
    if (!connection) return;
    const expires = window.setTimeout(() => setConnection(null), 120000);
    return () => clearTimeout(expires);
  }, [connection]);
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
  const claude = byok && provider === "anthropic";
  const voiceProvider = mode === "deterministic" ? null : directVoice ? providerInfo
    : claude && !demoConsent ? null : demoVoice;
  const useProviderVoice = Boolean(!browserVoice && ready && voiceProvider && format);
  const canDictate = Boolean(Speech && (browserVoice || (!claude && (!voiceProvider || !format))));
  const workspace_id = state?.workspace_id;
  const context_id = state?.context_ref.immutable_context_id;
  const [directory, setDirectory] = useState<{ context: string; names: string[] }>();
  useEffect(() => {
    if (!open || !state || !context_id || view === "forge" || !useProviderVoice) return;
    const controller = new AbortController();
    workspaceApi.scoutingTeams(state.context.as_of, controller.signal).then(result => {
      if (controller.signal.aborted || result.source_mode !== "LEAGUEPEDIA_ARCHIVE") return;
      const names = result.teams.filter(t => state.series.teams.some(team =>
        team.team_id === t.team_id && team.name === t.name)).map(t => t.name);
      setDirectory({ context: context_id, names });
    }).catch(() => { /* Offline hints remain available. */ });
    return () => controller.abort();
  }, [open, context_id, state, view, useProviderVoice]);
  const providerName = selected && ({ gemini: "Gemini", anthropic: "Claude", openai: "OpenAI" })[selected];
  const label = byok ? "Your " + providerName + " key" : mode === "demo"
    ? `Server Demo AI · ${status?.demo_remaining_today}/${status?.demo_daily_limit}`
    : "Offline · Deterministic";
  const sharing = needsSetup ? "Key setup required" : selected ? "Shared with " + providerName : "Offline only";

  function update(change: Partial<Settings>) {
    setPhase("idle");
    setBrowserVoice(false);
    setDemoConsent(false);
    setConnection(null);
    setOfferOffline(false);
    setOptions({ ...options, ...change });
    setNote("");
  }

  function feedback(error: unknown, voiceDemo = false) {
    if (error instanceof ApiError && error.code.startsWith("PROVIDER_") && !voiceDemo) setConnection(null);
    if (error instanceof ApiError && error.status === 401 && error.code === "UNAUTHENTICATED") return onError(error);
    setStaleContext(error instanceof ApiError && error.status === 409 && error.code === "STALE_CONTEXT");
    setOfferOffline(error instanceof ApiError && [400, 401, 404, 424, 429].includes(error.status));
    if (error instanceof ApiError && error.status === 429 && error.code !== "ASSISTANT_BUSY") {
      const personal = byok && !voiceDemo;
      setNote(error.code === "DEMO_QUOTA_EXCEEDED" ? "Server Demo AI quota reached. Resets at midnight UTC."
        : personal ? "Your personal API key is rate limited. Check your provider quota or retry later."
        : "Server Demo AI is rate limited. Retry later or continue offline.");
    } else setNote(error instanceof ApiError ? error.message : "No response. Retry or choose offline mode.");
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
    if (signal) void api.status(signal).then(value => { if (!signal.aborted) setStatus(value); }).catch(() => {});
  }

  async function transcribe(audio_base64: string, mime_type: MimeType) {
    const controller = new AbortController();
    task.current = controller;
    setPhase("transcribing");
    try {
      const hint = options.voiceLanguage === "auto"
        ? turnLanguage(draft || thread.at(-1)?.question || "") : options.voiceLanguage;
      const screen_context = speechContext(subject, state, view, host.catalog?.version, hint,
        directory && directory.context === context_id ? directory.names : []);
      const clip = { audio_base64, mime_type, workspace_id, screen_context };
      const result = directVoice
        ? await api.transcribe({ ...clip, mode: "byok", provider, model: modelId }, key, controller.signal)
        : await api.transcribe({ ...clip, mode: "demo" }, "", controller.signal);
      return result.transcript;
    } catch (error) {
      if (!controller.signal.aborted) {
        feedback(error, !directVoice);
        if (!claude && error instanceof ApiError && error.status === 400 && error.code === "STT_UNAVAILABLE") {
          setBrowserVoice(true);
        }
      }
      throw error;
    } finally {
      if (!controller.signal.aborted) refresh();
      if (task.current === controller) task.current = null;
    }
  }

  const subject: Subject = !switchingSeries && display?.view === view ? display.subject : {};
  const branch = subject.forge_context;
  const identity = JSON.stringify([owner, workspace_id, context_id, state?.context.state_version,
    state?.context.map_id, state?.series.game_no, state?.draft.next_action, branch?.branch, branch?.branch_revision]);
  const token = JSON.stringify([identity, auth.principal?.role, auth.grants, view, mode, selected, modelId, subject,
    display?.evaluation, display?.exclusions, display?.filter, display?.sort, display?.search, host.blockedReason]);
  useLayoutEffect(() => { generation.current++; }, [token]);
  const scope = JSON.stringify([token, view === "clash" ? currentClashPool() : null]);
  const speech = useAcknowledgments(open && options.spoken && options.owner === owner, scope);
  function speakDestination(receipt: Receipt, target: string, question: string, kit?: string | null) {
    if (!receipt.applied || receipt.actualView !== target) return;
    if (kit && target === "forge") speech.say("kit", question);
    else if (target === "matchups" || target === "meta" || target === "forge" || target === "research" ||
      target === "scouting" || target === "signals" || target === "playbook" || target === "clash") speech.say(target, question);
  }
  // A confirmed navigation remains current while Forge loads its evaluation. Evidence,
  // history and all edits still use the full scope, including the evaluation identity.
  const destination = JSON.stringify([identity, view, mode, selected, modelId,
    branch ? { ...branch, evaluation_id: undefined } : subject,
    display?.filter, display?.sort, display?.search, display?.exclusions]);
  const currentDestination = useRef(destination);
  const active = useRef(scope);
  useLayoutEffect(() => {
    active.current = scope;
    currentDestination.current = destination;
  }, [scope, destination]);
  const ids = subjectIds(subject, state, view);
  const voiceGeneration = useRef(0);
  const voice = useVoice(open, (text, confident) => {
    const changed = voiceGeneration.current !== generation.current || scope !== active.current ||
      (view === "clash" && scope !== JSON.stringify([token, currentClashPool() ?? null]));
    const raw = text.trim();
    const normalized = changed ? raw : normalizeLolTranscript(raw, ids);
    const value = draft ? draft + " " + normalized : normalized;
    setDraft(value);
    const command = !changed && !draft && confident && autoRun && raw === normalized
      ? safeVoiceNavigation(raw, host.catalog?.champions ?? []) : undefined;
    if (command && !host.blockedReason) {
      void navigateByVoice(value, command);
      return;
    }
    setPhase("needs_review");
    setNote(changed ? "View changed during dictation. Check the target before sending."
      : value.length > 2000 ? "Shorten the instruction to 2,000 characters."
      : /\b(?:way|why)\b/i.test(normalized) ? "Check the champion name or ID before sending."
      : "Review the transcript, then send.");
    editor.current?.focus({ preventScroll: true });
  }, error => { setNote(error); setPhase("failed"); }, useProviderVoice ? transcribe : undefined,
    voiceLanguages.find(([code]) => code === options.voiceLanguage)?.[2]);

  async function navigateByVoice(text: string, command: NonNullable<ReturnType<typeof safeVoiceNavigation>>) {
    const controller = new AbortController();
    task.current = controller;
    pendingQuestion.current = text;
    setBusy("Checking destination…");
    setPhase("acting");
    try {
      const receipt = await host.navigateView(command.view, command, controller.signal);
      if (controller.signal.aborted) return;
      speakDestination(receipt, command.view, text, command.kit_champion_id);
      const confirmed = receipt.applied && receipt.actualView === command.view;
      setPhase(confirmed ? "applied" : "failed");
      setNote(confirmed ? "Opened " + (command.kit_champion_id ?? viewTitle(command.view, state))
        : receipt.reason ?? "Check the destination.");
      if (confirmed) setDraft("");
    } catch {
      if (!controller.signal.aborted) { setPhase("failed"); setNote("Check the view and try again."); }
    } finally {
      if (task.current === controller) { task.current = null; setBusy(""); }
    }
  }
  const recording = voice.elapsed !== null;
  const priorIdentity = useRef(identity);
  useLayoutEffect(() => {
    if (priorIdentity.current === identity) return;
    priorIdentity.current = identity;
    // A confirmed navigation can itself change the selected subject.
    if (phase !== "acting" && (task.current || recording || voice.pending || phase === "listening")) {
      interrupt();
      setNote("Context changed. Review the new selection before sending.");
    }
  }, [identity]);
  const pending = Boolean(busy || voice.pending);
  const blocked = pending || recording;
  const scout = useSeriesScout(open && !thread.length && view === "draft" && !state?.synthetic ? state : null);
  const opponent = scout?.profile.team_name;
  const champion = scout?.opener?.champion_name;
  const prompts = [
    ...(opponent && champion && scout?.comparison ? [
      `What does ${opponent} pick most in Game 1 when it is open, and should we ban it?`,
      `If we ban ${champion} in Game 1, what does ${opponent} play top instead?`,
      `If we ban ${champion} in Game 1, can they still pick it in Game 2?`,
      `How much does ${opponent}'s Game 2 win rate drop if we ban ${champion} in Game 1?`,
    ] : []),
    state ? view === "forge" ? "Compare our remaining Fearless options" : "Summarize our Game " + state.series.game_no + " draft options"
      : "Which champions have a meta sample?",
    state && view !== "research" ? "Explain cooldowns and patch changes for our draft" : "When should we prepare for Baron?",
    "Prepare early, mid and late game talking points",
  ];

  const activity = recording ? "listening" : voice.pending && phase !== "listening" ? "transcribing" : phase;
  useEffect(() => { setActivity(open ? activity : "idle"); }, [open, activity, setActivity]);
  useLayoutEffect(() => {
    if (!open || !sheet) return;
    const drawer = panel.current!;
    const shell = drawer.parentElement!;
    const background = shell.querySelectorAll<HTMLElement>(":scope > :is(.skip-link, .sidebar, .main-shell)");
    background.forEach(el => { el.inert = true; });
    const y = shell.scrollTop;
    const windowY = window.scrollY;
    const viewport = window.visualViewport;
    function fit() {
      drawer.style.height = (viewport?.height ?? innerHeight) / scale + "px";
      drawer.style.top = (viewport?.offsetTop ?? 0) / scale + "px";
    }
    fit();
    viewport?.addEventListener("resize", fit);
    viewport?.addEventListener("scroll", fit);
    return () => {
      viewport?.removeEventListener("resize", fit);
      viewport?.removeEventListener("scroll", fit);
      drawer.style.height = drawer.style.top = "";
      background.forEach(el => { el.inert = false; });
      shell.scrollTop = y;
      window.scrollTo(0, windowY);
    };
  }, [open, sheet, scale]);
  useEffect(() => {
    if (!open) return;
    const escape = (event: KeyboardEvent) => {
      if (event.target instanceof Element && event.target.closest(".kr-profile[open]")) return;
      if (event.key === "Escape" && !event.isComposing && !document.querySelector("dialog[open]")) { event.stopPropagation(); close(); }
    };
    document.addEventListener("keydown", escape, true);
    return () => document.removeEventListener("keydown", escape, true);
  }, [open, close]);
  useEffect(() => {
    if (open) (editor.current ?? panel.current)?.focus({ preventScroll: true });
    else if (busy || phase === "listening" || phase === "transcribing") interrupt();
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
    speech.stop();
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
      setOfferOffline(true);
      setNote("Server Demo AI quota reached. Resets at midnight UTC.");
      return;
    }
    const controller = new AbortController();
    task.current = controller;
    setNote("");
    setOfferOffline(false);
    pendingQuestion.current = draft || question || "";
    setPhase("thinking");
    setBusy(question ? "Checking evidence…" : "Testing connection…");
    try {
      if (!question) {
        const id = await connectionId(provider, modelId ?? "", credential);
        if (controller.signal.aborted) return;
        if (connection?.id === id) {
          setPhase("idle");
          return;
        }
        const result = await api.test({ ...config, provider }, credential, controller.signal);
        if (!controller.signal.aborted) {
          if (result.ok && result.credentials_ok && result.generation_ok) {
            setConnection({ id, detail: "Connected · JSON generation verified · " + result.latency_ms + " ms" });
            setPhase("idle");
          } else {
            setNote("Generation was not verified. Check your model and quota.");
            setPhase("failed");
          }
        }
        return;
      }
      const id = ++sequence.current;
      const frozen = generation.current;
      const clash_context = view === "clash" ? currentClashPool() : undefined;
      const frozenScope = JSON.stringify([token, clash_context ?? null]);
      active.current = frozenScope;
      const title = branch ? "Forge · Branch " + branch.branch + " · revision " + branch.branch_revision
        : subject.kit_context ? "Kit · " + subject.kit_context.champion_id
        : [viewTitle(view, state), subject.matchup_context && ids.join(" / "),
          subject.meta_context?.role, state && "Game " + state.series.game_no].filter(Boolean).join(" · ");
      const current = thread.filter(t => t.receipt?.applied !== false && !t.answer.brief_draft && t.scope === frozenScope && t.generation === frozen);
      const messages = current.slice(-5).flatMap(t => [
        { role: "user", content: t.question }, { role: "assistant", content: t.answer.reply },
      ]);
      messages.push({ role: "user", content: question });
      const answer = await api.chat({ ...config, mode, requested_intent, workspace_id, context_id,
        context_ref: state?.context_ref, active_view: view,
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
        ? answer.brief_draft.role_ids.join(" + ") || "All roles" : "") : question, answer, scope: frozenScope, generation: frozen, subject: title + " · " + label };
      const append = (next: Turn) => setThread(old => [
        ...old.filter(t => !answer.brief_draft || t.answer.brief_draft?.template !== "custom"), next,
      ].slice(-6));
      if (show?.kind === "navigate_ui" && !changed) {
        setPhase("acting");
        setBusy("Checking destination…");
        const receipt = await host.navigateView(show.view, show, controller.signal);
        if (controller.signal.aborted) return;
        if (receipt.applied && receipt.actualView === show.view) {
          const filters = returnFilters(subject, host.catalog);
          const navigationOnly = !answer.brief_draft && !answer.tactical_brief &&
            answer.proposed_actions?.every(a => a.kind === "navigate_ui");
          append({ ...turn, receipt,
            ...(navigationOnly ? {
              scope: active.current, generation: generation.current, destination: currentDestination.current,
              subject: [viewTitle(show.view, state), show.matchup_lane ?? show.role_filter, label].filter(Boolean).join(" · "),
            } : {}),
            back: show.series_target ? undefined : { view, filters } });
          setPhase("applied");
          speakDestination(receipt, show.view, question, show.kit_champion_id);
        } else {
          const why = !state && show.view === "scouting" && receipt.reason === "Choose a series first."
            ? "Open a series first to inspect Scouting" + (show.opponent_filter ? " for " + show.opponent_filter : "") + "."
            : receipt.reason ?? "Destination not confirmed. Check the current view.";
          append({ ...turn, receipt: { ...receipt, applied: false }, answer: { ...answer, reply: why } });
          setPhase(receipt.blockedByPlan ? "needs_review" : "failed");
        }
      } else {
        append(show ? { ...turn, receipt: { applied: false, reason: "Context changed. Check the destination." } } : turn);
        setPhase(changed || answer.proposed_actions?.length ? "needs_review" : "idle");
        if (!changed && !player) {
          const preview = answer.proposed_actions?.find(a => a.kind === "propose_role_tasks" ||
            a.kind === "propose_plan_draft" || a.kind === "propose_draft_step" || a.kind === "propose_forge_lineup");
          if (preview) speech.say(preview.kind === "propose_role_tasks" ? "tasks" :
            preview.kind === "propose_plan_draft" ? "plan" : "draft", question);
        }
      }
      if (answer.fallback_code?.startsWith("PROVIDER_")) {
        setOfferOffline(true);
      } else if (question === draft.trim()) setDraft("");
      setCopied(-1);
    } catch (error) {
      if (!controller.signal.aborted) {
        setPhase("failed");
        if (question) setDraft(pendingQuestion.current);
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

  function interrupt() {
    const local = recording || phase === "listening";
    voice.discard();
    task.current?.abort();
    task.current = null;
    setBusy("");
    if (busy) setDraft(pendingQuestion.current);
    setPhase("interrupted");
    setNote(local ? "Recording discarded." : "Cancelled on this device. Requests already sent may count toward your limit.");

    requestAnimationFrame(() => editor.current?.focus({ preventScroll: true }));
  }

  const starters = (
    <div className="kc-workflows">
      {workflows.map(([text, intent, icon, short]) => (
        <button key={intent} type="button" aria-label={text} title={text} disabled={blocked || needsSetup || draft.length > 2000}
          onClick={() => void run(draft.trim() || text, intent)}>
          {thread.length ? short : <><KaironIcon name={icon} size={17} />{text}</>}
        </button>
      ))}
    </div>
  );
  const time = voice.elapsed ?? 0;
  const voiceHint = useProviderVoice && voiceProvider
    ? byok && !directVoice
      ? "Voice via Server Demo AI (" + labels[voiceProvider.provider] + ") · Chat via " + labels[provider]
      : byok && provider === "gemini" && ["gemini-3.8-flash", "gemini-4-neon"].includes(modelId ?? "")
        ? "Voice via Gemini 3.5 Flash-Lite" : "Voice via " + labels[voiceProvider.provider]
    : canDictate ? "Browser dictation may send audio to your browser provider."
    : claude ? "Type or choose voice in Settings." : "Dictation unavailable. Type instead.";
  return (
    <aside id="kc-drawer" aria-label="Kairon Agent" role={sheet ? "dialog" : "complementary"}
      aria-modal={sheet || undefined} data-activity={activity} className="kc-panel" hidden={!open} tabIndex={-1} ref={panel}>
      <header>
        <Brand compact />
        <div className="kc-title">
          <strong>Kairon Agent</strong>
          <span className="kc-mode">{label}</span>
        </div>
        <button type="button" title="Search (⌘K)" aria-label="Search commands (⌘K)"
          onClick={() => setPaletteOpen(true)}><Icon name="search" size={18} /></button>
        <button type="button" title="Copilot settings" aria-label="Copilot settings" aria-pressed={settings}
          disabled={blocked} onClick={() => { showSettings(!settings); setNote(""); setOfferOffline(false); }}><SettingsIcon /></button>
        <button type="button" title="Clear thread" aria-label="Clear thread" disabled={blocked || (!thread.length && !draft)}
          onClick={() => { speech.stop(); setPhase("idle"); setThread([]); setDraft(""); setNote(""); setCopied(-1); }}>
          <Icon name="refresh" size={17} />
        </button>
        <button type="button" title="Close (Esc)" aria-label="Close Kairon Agent and return to workspace" onClick={close}><Icon name="close" size={19} /></button>
      </header>
      {speech.speaking && <div className="kc-speaking">
        <span role="status">Speaking · Local voice</span>
        <button type="button" onClick={speech.stop}>Stop speaking</button>
      </div>}
      {speech.silent && <small className="kc-speaking" role="status">Local voice unavailable · Text only</small>}
      <div className="kc-status" role="status" aria-live="polite">{phases[activity]}</div>
      <AgentContext subject={subject} view={view} state={state} catalog={host.catalog} sharing={sharing}
        switchingSeries={switchingSeries} returnToDraft={returnToDraft} />
      {settings && (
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
              <a href={consoleLinks[provider]} target="_blank" rel="noopener noreferrer">
                {provider === "gemini" ? "Get a Gemini API key" : "Create API key · " + labels[provider]}
              </a>
              {provider === "gemini" && <small>Sign in to Google AI Studio, choose a project, then create a key.
                Free access depends on eligibility and model limits. Check billing before use.</small>}
              <label>API key
                <input aria-describedby="kc-key-notice" type="password" autoComplete="off" spellCheck={false} value={key} disabled={pending}
                  maxLength={1024} onChange={e => update({ key: e.target.value.trim() })} />
              </label>
              <small id="kc-key-notice">Stored locally in this browser tab. Forwarded over HTTPS and never saved to our servers.</small>
              <small>Testing sends a tiny prompt to verify JSON generation. Provider charges may apply.</small>
              {!secure && <small>Keys require HTTPS. Use offline mode here.</small>}
              <div className="kc-actions">
                <button type="button" disabled={!ready || pending} onClick={() => void run()}>Test connection</button>
                <button type="button" disabled={pending || !key} onClick={() => update({ key: "" })}>Clear key</button>
              </div>
              {connection && <small role="status">{connection.detail} · Cached for two minutes</small>}
              {note && <p role="status">{note}</p>}
              {claude && <>
                <label>Voice for Claude
                  <select value={browserVoice ? "browser" : demoConsent ? "demo" : "type"} disabled={pending}
                    onChange={e => {
                      setBrowserVoice(e.target.value === "browser");
                      setDemoConsent(e.target.value === "demo");
                    }}>
                    <option value="type">Type only</option>
                    <option value="browser" disabled={!Speech}>Browser dictation</option>
                    <option value="demo" disabled={!demoVoice || !format}>Server Demo AI · {status?.demo_remaining_today ?? 0} left today</option>
                  </select>
                </label>
                <small>Browser dictation may send audio to your browser provider. Demo sends audio to
                  {status?.demo_provider ? " " + labels[status.demo_provider] : " the demo provider"} and uses one team request per clip.
                  Use public examples only.</small>
              </>}
            </>
          ) : mode === "demo" ? (
            <>
              <small>Model · {status?.demo_model}</small>
              <p>No key needed. Use public or fictional examples. Chat and transcription share your team’s daily limit.
                Resets at midnight UTC.</p>
            </>
          ) : <p>Uses the saved series, cached references and tactical rules. Chat stays on this server.</p>}
          <label>Voice language
            <select value={options.voiceLanguage} disabled={pending}
              onChange={event => setOptions({ ...options, voiceLanguage: event.target.value as VoiceLanguage })}>
              {voiceLanguages.map(([code, label]) =>
                <option key={code} value={code}>{label}</option>)}
            </select>
          </label>
          {!claude && Speech && voiceProvider && <label className="kc-opt-in">
            <input type="checkbox" checked={browserVoice} onChange={e => setBrowserVoice(e.target.checked)} />
            Use browser dictation
          </label>}
          <label className="kc-opt-in">
            <input type="checkbox" checked={autoRun} onChange={e => setAutoRun(e.target.checked)} />
            Auto-run safe navigation
          </label>
          <small>Only exact, confident browser commands such as “Open Draft Forge” run locally.
            Provider transcripts and all edits need review.</small>
          <label className="kc-opt-in">
            <input type="checkbox" checked={options.spoken} onChange={e => setOptions({ ...options, spoken: e.target.checked })} />
            Spoken acknowledgments (local device voice)
          </label>
          <small>Short confirmations only. If no local voice is available, the agent stays silent.</small>
          <small>Up to five recent turns stay within this subject and provider.</small>
          <small><a href="/privacy/" target="_blank" rel="noopener noreferrer">Privacy Policy · Chat, keys and voice dictation</a></small>
          {busy && <p role="status">{busy}</p>}
          {settings && busy && <button type="button" onClick={interrupt}>Cancel</button>}
          {!byok && note && <p role="status">{note}</p>}
          <button type="button" className="kc-primary" disabled={pending}
            onClick={() => { showSettings(false); setNote(""); setOfferOffline(false); }}>Back to chat</button>
        </div>
      )}
      <Activity mode={settings ? "hidden" : "visible"}>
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
            {thread.map(({ id, question, answer, generation: sent, scope: original, subject: title, receipt, back, destination: target }, index) => (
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
                  {receipt?.applied && receipt.actualView && <strong className="kc-receipt" role="status">
                    Opened {viewTitle(receipt.actualView, state)}
                  </strong>}
                  {answer.fallback_code === "UNAVAILABLE_SCOPE"
                    ? <strong className="kc-scope">Outside available scope</strong>
                    : answer.fallback_reason && <small>{answer.fallback_reason} Showing offline guidance.</small>}
                  {answer.resolved_context && (!!answer.resolved_context.champion_ids?.length ||
                    answer.resolved_context.role || answer.resolved_context.opponent_team) &&
                    <small>{["Context", ...answer.resolved_context.champion_ids?.map(cid =>
                      host.catalog?.champions.find(c => c.id === cid)?.name ?? cid) ?? [],
                      answer.resolved_context.role?.replace(/(.)(.*)/, (_, a, b) => a + b.toLowerCase()),
                      answer.resolved_context.opponent_team].filter(Boolean).join(" · ")}</small>}
                  <small>{title}</small>
                  {(target ? target !== destination : sent !== generation.current || scope !== original) &&
                    <strong className="kc-scope">Superseded · View changed since this answer</strong>}
                  <p>{answer.reply}</p>
                  {receipt && !receipt.applied && !state && receipt.reason === "Choose a series first." &&
                    <button type="button" className="kc-primary" onClick={() => {
                      navigateView("draft", { syncSeriesUrl: true });
                      if (sheet) close();
                    }}>Choose series</button>}
                  {back && target === destination &&
                    <button type="button" disabled={blocked} onClick={async () => {
                      setBusy("Returning…");
                      try {
                        const result = await host.navigateView(back.view, back.filters);
                        if (!result.applied) setNote(result.reason ?? "Could not return to the prior view.");
                      } finally { setBusy(""); }
                    }}>Back</button>}
                  {answer.context_id && answer.context_id !== context_id && <small>Earlier series revision</small>}
                  {receipt?.blockedByPlan ? <div className="kc-actions">
                    <strong role="status">Blocked · Unsaved edits</strong>
                    <button type="button" disabled={blocked} onClick={async () => {
                      const result = await host.navigateView("strategy");
                      if (!result.applied) setNote(result.reason ?? "Check the current plan.");
                      else if (sheet) close();
                    }}>Open Plan</button>
                  </div> : <CopilotActionCards stopSpeaking={speech.stop} revision={branch?.branch_revision} projection={api.projection} discard={() => {
                    setThread(old => old.filter(t => t.id !== id));
                    editor.current?.focus();
                  }} stale={sent !== generation.current || scope !== original || !open && !!answer.brief_draft} receipt={receipt} host={host} state={state} answer={answer} close={close} />}
                  {answer.citations.length > 0 && <details>
                    <summary>{evidenceLabel(answer, receipt)} · Sources</summary>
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
            {offerOffline && <div className="kc-actions">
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
              placeholder="Ask about a pick, timing or trade…" readOnly={blocked} onChange={e => { setDraft(e.target.value); setPhase("idle"); }}
              onKeyDown={e => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  if (!blocked && draft.trim() && draft.length <= 2000) void run(draft.trim());
                }
              }} />
            <div className="kc-controls">
              <button type="button" aria-pressed={recording} aria-label={recording ? "Stop & transcribe" : "Record voice instruction"}
                disabled={pending || (!useProviderVoice && !canDictate)} title={voiceHint} onClick={() => { speech.stop(); setOfferOffline(false);
                  setNote("");
                  if (!recording) voiceGeneration.current = generation.current;
                  setPhase(recording ? "transcribing" : "listening");
                  void voice.toggle(); }}>
                {recording ? "Stop & transcribe" :
                  <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" stroke="currentColor" fill="none" strokeWidth="1.8" strokeLinecap="round">
                    <rect x="9" y="2" width="6" height="13" rx="3" /><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-3 0h6" />
                  </svg>}
              </button>
              <small className={recording ? "kc-clock" : ""}>{recording
                ? Math.floor(time / 60) + ":" + String(time % 60).padStart(2, "0") + " / 1:00"
                : voice.pending ? "Processing voice…" : voiceHint}</small>
              {recording || voice.pending || busy
                ? <button key="cancel" type="button" onClick={interrupt}>{recording ? "Discard" : "Cancel"}</button>
                : <button type="submit" aria-label="Send question" className="kc-primary"
                    title={needsSetup ? "Add an API key in Settings or switch mode" : undefined}
                    disabled={blocked || !draft.trim() || draft.length > 2000}><Icon name="arrow" size={19} /></button>}
            </div>
          </form>
      </Activity>
    </aside>
  );
}
