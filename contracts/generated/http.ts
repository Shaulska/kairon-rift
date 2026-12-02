/* Generated from canonical Python models. Do not edit. */

export type RiftOracleHttpContract =
  | CreateWorkspaceRequest
  | WorkspaceCommand
  | DraftActionRequest
  | DraftLockRequest
  | ActivatePlanRequest
  | ReplayCommandRequest
  | CoachResponseRequest
  | WorkspaceSnapshot
  | FixtureMetadata
  | CatalogView
  | RetrospectiveView
  | RetrospectiveSeek;
export type IdempotencyKey = string;
export type SchemaVersion = '1.0';
export type ContextHash = string;
export type ImmutableContextId = string;
export type ExpectedStateVersion = number;
export type IdempotencyKey1 = string;
export type SchemaVersion1 = '1.0';
export type WorkspaceId = string;
export type ActingTeamId = string;
export type ChampionId = string;
export type Kind = 'PICK' | 'BAN';
export type ExpectedDraftVersion = number;
export type ExpectedStateVersion1 = number;
export type IdempotencyKey2 = string;
export type SchemaVersion2 = '1.0';
export type WorkspaceId1 = string;
export type ExpectedDraftVersion1 = number;
export type ExpectedStateVersion2 = number;
export type IdempotencyKey3 = string;
export type SchemaVersion3 = '1.0';
export type WorkspaceId2 = string;
export type ExpectedPlanVersion = number;
export type ExpectedStateVersion3 = number;
export type IdempotencyKey4 = string;
export type OriginatingContextHash = string;
export type SchemaVersion4 = '1.0';
export type SelectedRevision = number;
export type WorkspaceId3 = string;
export type Command = 'step' | 'seek' | 'reset';
export type CursorGameMs = number | null;
export type ExpectedStateVersion4 = number;
export type IdempotencyKey5 = string;
export type SchemaVersion5 = '1.0';
export type WorkspaceId4 = string;
export type ExpectedResponseId = string | null;
export type ExpectedStateVersion5 = number;
export type IdempotencyKey6 = string;
export type Response = 'ACKNOWLEDGED' | 'ACCEPTED' | 'DEFERRED' | 'REJECTED';
export type SchemaVersion6 = '1.0';
export type WorkspaceId5 = string;
export type AsOf = string;
export type AvailabilityBasis = string;
export type BranchId = string;
export type CursorGameMs1 = number | null;
export type DatasetVersion = string | null;
export type FeatureSetVersion = string | null;
export type GameNo = number;
export type GenerationId = string;
export type HistoryCutoff = string;
export type MapId = string | null;
export type Mode =
  | 'PRE_MATCH'
  | 'DRAFT_SIMULATION'
  | 'REPLAY'
  | 'SCRIM'
  | 'DELAYED_ANALYSIS'
  | 'AUTHORIZED_LIVE'
  | 'BETWEEN_GAMES'
  | 'POST_MATCH';
export type ModelBundleVersion = string | null;
export type OpponentBeliefVersion = string | null;
export type PatchId = string | null;
export type Kind1 = 'TEAM' | 'OBSERVER';
export type TeamId = string | null;
export type PlanId = string | null;
export type PlanVersion = number | null;
export type PolicyId = string;
export type PolicyVersion = number;
export type ReplaySessionId = string | null;
export type RulesetId = string;
export type SchemaVersion7 = '1.0';
export type SeriesContextId = string;
export type SeriesContextVersion = number;
export type SeriesId = string;
export type SnapshotHash = string;
export type StateId = string;
export type StateVersion = number;
export type VisibilityScope = string;
export type WorkspaceId6 = string;
export type ActingTeamId1 = string;
export type ActionId = string;
export type ChampionId1 = string;
export type Kind2 = 'PICK' | 'BAN';
export type Actions = DraftActionView[];
export type Bans = string[];
export type Complete = boolean;
export type DraftId = string;
export type DraftVersion = number;
export type Locked = boolean;
export type ActingTeamId2 = string;
export type Kind3 = 'PICK' | 'BAN';
export type Available = boolean;
export type ChampionId2 = string;
export type Name = string;
export type Reasons = string[];
export type Pool = ChampionView[];
export type Assumptions = string[];
export type Estimate =
  (ProbabilityEstimate | CategoricalEstimate | TimeQuantileEstimate | DescriptiveEstimate) | null;
export type Kind4 = 'PROBABILITY';
export type Value = number;
export type Kind5 = 'CATEGORICAL_DISTRIBUTION';
export type TruncatedMass = number;
/**
 * @minItems 1
 */
export type Values = [CategoryProbability, ...CategoryProbability[]];
export type Label = string;
export type Probability = number;
export type Kind6 = 'TIME_QUANTILE';
export type Quantile = number;
export type ReferenceEvent = string;
export type Unit = 'ms';
export type Value1 = number;
export type Kind7 = 'DESCRIPTIVE_VALUE';
export type Unit1 = string;
export type Value2 = number;
export type EstimateKind =
  'PROBABILITY' | 'CATEGORICAL_DISTRIBUTION' | 'TIME_QUANTILE' | 'DESCRIPTIVE_VALUE';
export type EvidenceClass = ('OBSERVED' | 'MODEL_ESTIMATE' | 'CAUSAL_EVIDENCE') | null;
export type EvidenceIds = string[];
export type Message = string;
export type ModelId = string;
export type ModelVersion = string;
export type ReasonCodes = string[];
export type RequestId = string;
export type ResultId = string;
export type SchemaVersion8 = '1.0';
export type Status = 'OK' | 'DESCRIPTIVE_ONLY' | 'NO_RECOMMENDATION';
export type Coverage = number | null;
export type Cutoff = string | null;
export type EffectiveN = number | null;
export type N = number | null;
export type SupportGroups = string[];
export type Unit2 = string;
export type Synthetic = boolean;
export type Target = string;
export type TargetDefinitionId = string;
export type IntervalType = 'PARAMETER' | 'PREDICTION' | 'CALIBRATION';
export type Level = number;
export type Limitations = string[];
export type Lower = number;
export type Method = string;
export type Upper = number;
export type ClockBasis = 'GAME' | 'WALL' | 'CONTEXT';
export type Condition = string;
export type ModelUseGate = string;
export type StateDependencyIds = string[];
export type ValidUntil = string | null;
export type Notice = string;
export type ActivatedAt = string;
export type ActorId = string;
export type ContextHash1 = string;
export type Assumptions1 = string[];
export type AuthorKind = 'HUMAN' | 'AGENT' | 'SYSTEM';
export type BranchId1 = string;
export type ChangeReason = string;
export type Constraints = string[];
export type EvidenceIds1 = string[];
export type Lifecycle = 'PROPOSED' | 'ACTIVE' | 'SUPERSEDED' | 'ARCHIVED';
export type MapObjectives = string[];
export type ParentVersion = number | null;
export type PlanId1 = string;
export type PlanVersion1 = number;
export type ScenarioOptions = string[];
export type SchemaVersion9 = '1.0';
export type SeriesIntent = string;
export type TimingWindowIds = string[];
export type Title = string;
export type WorkspaceId7 = string;
export type ActionBasis = ('PLAN_DERIVED' | 'DETERMINISTIC_RULE' | 'MODEL_DERIVED') | null;
export type ActionText = string;
export type CoachResponse = 'PENDING' | 'ACKNOWLEDGED' | 'ACCEPTED' | 'DEFERRED' | 'REJECTED';
export type EarliestGameMs = number | null;
export type ExecutionStatus = 'UNKNOWN';
export type Goal = string;
export type Kind8 = 'OBSERVATION' | 'CHECK' | 'ACTION_OPTION' | 'PLAN_REVISION';
export type LatestGameMs = number | null;
export type LatestResponseId = string | null;
export type Lifecycle1 = 'PROPOSED' | 'ACTIVE' | 'SUPERSEDED' | 'EXPIRED' | 'REVOKED';
export type ReasonCodes1 = string[];
export type RecommendationId = string;
export type Alternatives = string[];
export type ActionBasis1 = 'PLAN_DERIVED' | 'DETERMINISTIC_RULE' | 'MODEL_DERIVED';
export type ActionId1 = string;
export type Admission = 'ADMITTED' | 'WITHHELD';
export type AdmissionReasonCodes = string[];
export type Description = string;
export type EvidenceIds2 = string[];
export type Label1 = string;
export type ModelResultIds = string[];
export type ConditionId = string;
export type Description1 = string;
export type Expected = boolean;
export type Prerequisites = Condition1[];
export type RuleId = string | null;
export type CandidateActions = CandidateAction[];
export type EvidenceIds3 = string[];
export type Goal1 = string;
export type Kind9 = 'OBSERVATION' | 'CHECK' | 'ACTION_OPTION' | 'PLAN_REVISION';
export type Lifecycle2 = 'PROPOSED' | 'ACTIVE' | 'SUPERSEDED' | 'EXPIRED' | 'REVOKED';
export type Limitations1 = string[];
export type ModelResultIds1 = string[];
export type PlanId2 = string | null;
export type PlanVersion2 = number | null;
export type Prerequisites1 = Condition1[];
export type RecommendationId1 = string;
export type Revision = number;
export type SchemaVersion10 = '1.0';
export type SupersedesId = string | null;
export type TimingWindowIds1 = string[];
export type UncertaintySummary = string;
export type WithdrawalReason = string | null;
export type Revision1 = number;
export type WithdrawalReason1 = string | null;
export type Recommendations = RecommendationView[];
export type GameMs = number;
export type Label2 = string;
export type Checkpoints = ReplayCheckpoint[];
export type CursorGameMs2 = number;
export type MissingReason = string | null;
export type Value3 = boolean | null;
export type MaxGameMs = number;
export type OutcomeAvailable = boolean;
export type AvailableGameMs = number;
export type EventId = string;
export type GameMs1 = number;
export type Label3 = string;
export type RevealedEvents = RevealedEventView[];
export type SessionId = string;
export type AcceptedOptions = number;
export type GameNo1 = number;
export type Lessons = string[];
export type MapId1 = string;
export type ObservedExecutions = number | null;
export type Summary = string;
export type WinnerTeamId = string;
export type HistoryBanRestriction = 'NONE';
export type HistoryPickRestriction = 'BOTH_TEAMS';
export type Label4 = string;
export type Provenance = 'SYNTHETIC_FIXTURE';
export type RulesetId1 = string;
export type SchemaVersion11 = '1.0';
export type Bans1 = string[];
export type ConfirmedAt = string;
export type GameNo2 = number;
export type MapId2 = string;
export type WinnerTeamId1 = string;
export type CompletedMaps = CompletedMapView[];
export type GameNo3 = number;
export type Label5 = string;
export type SeriesId1 = string;
export type Name1 = string;
export type Score = number;
export type TeamId1 = string;
export type Teams = TeamView[];
export type WinsRequired = number;
export type Stage = 'DRAFT' | 'PLAN' | 'REPLAY' | 'REVIEW' | 'COMPLETE';
export type Synthetic1 = true;
export type ClockBasis1 = 'GAME' | 'WALL' | 'CONTEXT';
export type ClosingConditions = Condition1[];
export type EarliestGameMs1 = number | null;
export type EvidenceIds4 = string[];
export type ExpiryCondition = string;
export type Fallback = string;
export type Goal2 = string;
export type LatestGameMs1 = number | null;
export type ClockBasis2 = 'GAME' | 'WALL' | 'CONTEXT';
export type Condition2 = string;
export type GameMs2 = number | null;
export type OpeningConditions = Condition1[];
export type PlanId3 = string;
export type PlanVersion3 = number;
export type PreparationLeadTime = number;
export type Prerequisites2 = Condition1[];
export type SchemaVersion12 = '1.0';
export type Status1 = 'NOT_STARTED' | 'OPEN' | 'CLOSED' | 'INVALIDATED' | 'UNKNOWN';
export type WindowId = string;
export type WorkspaceId8 = string;
export type ChampionId3 = string;
export type Name2 = string;
export type Champions = FixtureChampion[];
export type Description2 = string;
export type DraftSteps = number;
export type FixtureId = string;
export type Label6 = string;
export type SchemaVersion13 = '1.0';
export type Synthetic2 = true;
export type Teams1 = TeamView[];
export type Id = string;
export type ImageUrl = string;
export type Key = string;
export type Name3 = string;
export type Champions1 = CatalogChampion[];
export type CheckedAt = string | null;
export type Locale = string;
export type Scope = 'current' | 'historical';
export type Status2 = 'ready' | 'stale' | 'unavailable' | 'unknown_patch';
export type Version = string | null;
export type Availability = 'VIRTUAL_FILE_ORDER';
export type CheckpointCount = number;
export type ContextHash2 = string;
export type Cursor = number;
export type Checkpoint = 'Opening draft' | 'Completed draft' | 'In game' | 'Map review';
export type ClockSeconds = number | null;
export type Champion = string;
export type Kind10 = 'pick' | 'ban';
export type Sequence = number;
export type Side = 'blue' | 'red';
export type Team = string;
export type Draft = ObservedDraftAction[];
export type FileLine = number;
export type MapNumber = number;
export type Phase = 'PREGAME' | 'IN_GAME' | 'FINISHED' | 'UNKNOWN';
export type PreviousMapDraft = ObservedDraftAction[];
export type Name4 = string | null;
export type ObservedMoney = number | null;
export type Side1 = ('blue' | 'red') | null;
export type Teams2 = ObservedTeam[];
export type Winner = string | null;
export type Generation = number;
export type OfficialPool = 'ABSTAIN_RULES_AND_UNIVERSE_UNVERIFIED';
export type Perspective1 = 'RETROSPECTIVE_OBSERVER';
export type SchemaVersion14 = '1.0';
export type SessionId1 = string;
export type SourceFileSha256 = string;
export type SourceRevision = string;
export type TeamVisibility = 'UNVERIFIED';
export type Version1 = number;
export type Command1 = 'seek' | 'reset';
export type ContextHash3 = string;
export type Cursor1 = number;
export type ExpectedVersion = number;
export type IdempotencyKey7 = string;
export type SchemaVersion15 = '1.0';

export interface CreateWorkspaceRequest {
  idempotency_key: IdempotencyKey;
  schema_version: SchemaVersion;
}
export interface WorkspaceCommand {
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion;
  idempotency_key: IdempotencyKey1;
  schema_version: SchemaVersion1;
  workspace_id: WorkspaceId;
}
export interface ContextReference {
  context_hash: ContextHash;
  immutable_context_id: ImmutableContextId;
}
export interface DraftActionRequest {
  action: DraftActionInput;
  context_ref: ContextReference;
  expected_draft_version: ExpectedDraftVersion;
  expected_state_version: ExpectedStateVersion1;
  idempotency_key: IdempotencyKey2;
  schema_version: SchemaVersion2;
  workspace_id: WorkspaceId1;
}
export interface DraftActionInput {
  acting_team_id: ActingTeamId;
  champion_id: ChampionId;
  kind: Kind;
}
export interface DraftLockRequest {
  context_ref: ContextReference;
  expected_draft_version: ExpectedDraftVersion1;
  expected_state_version: ExpectedStateVersion2;
  idempotency_key: IdempotencyKey3;
  schema_version: SchemaVersion3;
  workspace_id: WorkspaceId2;
}
export interface ActivatePlanRequest {
  context_ref: ContextReference;
  expected_plan_version: ExpectedPlanVersion;
  expected_state_version: ExpectedStateVersion3;
  idempotency_key: IdempotencyKey4;
  originating_context_hash: OriginatingContextHash;
  schema_version: SchemaVersion4;
  selected_revision: SelectedRevision;
  workspace_id: WorkspaceId3;
}
export interface ReplayCommandRequest {
  command: Command;
  context_ref: ContextReference;
  cursor_game_ms?: CursorGameMs;
  expected_state_version: ExpectedStateVersion4;
  idempotency_key: IdempotencyKey5;
  schema_version: SchemaVersion5;
  workspace_id: WorkspaceId4;
}
export interface CoachResponseRequest {
  context_ref: ContextReference;
  expected_response_id?: ExpectedResponseId;
  expected_state_version: ExpectedStateVersion5;
  idempotency_key: IdempotencyKey6;
  response: Response;
  schema_version: SchemaVersion6;
  workspace_id: WorkspaceId5;
}
export interface WorkspaceSnapshot {
  context: DecisionContext;
  context_ref: ContextReference;
  draft: DraftView;
  model_result: ModelResultView;
  notice: Notice;
  plan: PlanView | null;
  recommendations: Recommendations;
  replay: ReplayView | null;
  review: ReviewView | null;
  ruleset: RulesetView;
  schema_version: SchemaVersion11;
  series: SeriesView;
  stage: Stage;
  synthetic: Synthetic1;
  timing_window: TimingWindow | null;
  workspace_id: WorkspaceId8;
}
export interface DecisionContext {
  as_of: AsOf;
  availability_basis: AvailabilityBasis;
  branch_id: BranchId;
  context_missing_reasons: ContextMissingReasons;
  cursor_game_ms: CursorGameMs1;
  dataset_version: DatasetVersion;
  feature_set_version: FeatureSetVersion;
  game_no: GameNo;
  generation_id: GenerationId;
  history_cutoff: HistoryCutoff;
  map_id: MapId;
  mode: Mode;
  model_bundle_version: ModelBundleVersion;
  opponent_belief_version: OpponentBeliefVersion;
  patch_id: PatchId;
  perspective: Perspective;
  plan_id: PlanId;
  plan_version: PlanVersion;
  policy_id: PolicyId;
  policy_version: PolicyVersion;
  replay_session_id: ReplaySessionId;
  ruleset_id: RulesetId;
  schema_version: SchemaVersion7;
  series_context_id: SeriesContextId;
  series_context_version: SeriesContextVersion;
  series_id: SeriesId;
  snapshot_hash: SnapshotHash;
  state_id: StateId;
  state_version: StateVersion;
  visibility_scope: VisibilityScope;
  workspace_id: WorkspaceId6;
}
export interface ContextMissingReasons {
  [k: string]: string;
}
export interface Perspective {
  kind: Kind1;
  team_id: TeamId;
}
export interface DraftView {
  actions: Actions;
  bans: Bans;
  complete: Complete;
  draft_id: DraftId;
  draft_version: DraftVersion;
  locked: Locked;
  next_action: DraftNextAction | null;
  picks: Picks;
  pool: Pool;
}
export interface DraftActionView {
  acting_team_id: ActingTeamId1;
  action_id: ActionId;
  champion_id: ChampionId1;
  kind: Kind2;
}
export interface DraftNextAction {
  acting_team_id: ActingTeamId2;
  kind: Kind3;
}
export interface Picks {
  [k: string]: string[];
}
export interface ChampionView {
  available: Available;
  champion_id: ChampionId2;
  name: Name;
  reasons: Reasons;
}
export interface ModelResultView {
  assumptions: Assumptions;
  context?: DecisionContext | null;
  context_ref?: ContextReference | null;
  estimate: Estimate;
  estimate_kind: EstimateKind;
  evidence_class: EvidenceClass;
  evidence_ids: EvidenceIds;
  message: Message;
  model_id: ModelId;
  model_version: ModelVersion;
  reason_codes: ReasonCodes;
  request_id: RequestId;
  result_id: ResultId;
  schema_version: SchemaVersion8;
  status: Status;
  support: Support;
  synthetic: Synthetic;
  target: Target;
  target_definition_id: TargetDefinitionId;
  uncertainty: Uncertainty | null;
  validity: Validity;
}
export interface ProbabilityEstimate {
  kind: Kind4;
  value: Value;
}
export interface CategoricalEstimate {
  kind: Kind5;
  truncated_mass: TruncatedMass;
  values: Values;
}
export interface CategoryProbability {
  label: Label;
  probability: Probability;
}
export interface TimeQuantileEstimate {
  kind: Kind6;
  quantile: Quantile;
  reference_event: ReferenceEvent;
  unit: Unit;
  value: Value1;
}
export interface DescriptiveEstimate {
  kind: Kind7;
  unit: Unit1;
  value: Value2;
}
export interface Support {
  coverage: Coverage;
  cutoff: Cutoff;
  effective_n: EffectiveN;
  missing_reasons: MissingReasons;
  n: N;
  support_groups: SupportGroups;
  unit: Unit2;
}
export interface MissingReasons {
  [k: string]: string;
}
export interface Uncertainty {
  interval_type: IntervalType;
  level: Level;
  limitations: Limitations;
  lower: Lower;
  method: Method;
  upper: Upper;
}
export interface Validity {
  clock_basis: ClockBasis;
  condition: Condition;
  model_use_gate: ModelUseGate;
  state_dependency_ids: StateDependencyIds;
  valid_until: ValidUntil;
}
export interface PlanView {
  activation: ActivationRecord | null;
  assumptions: Assumptions1;
  author_kind: AuthorKind;
  branch_id: BranchId1;
  change_reason: ChangeReason;
  constraints: Constraints;
  evidence_ids: EvidenceIds1;
  lifecycle: Lifecycle;
  map_objectives: MapObjectives;
  originating_context_ref: ContextReference;
  parent_version: ParentVersion;
  plan_id: PlanId1;
  plan_version: PlanVersion1;
  scenario_options: ScenarioOptions;
  schema_version: SchemaVersion9;
  series_intent: SeriesIntent;
  timing_window_ids: TimingWindowIds;
  title: Title;
  workspace_id: WorkspaceId7;
}
export interface ActivationRecord {
  activated_at: ActivatedAt;
  actor_id: ActorId;
  context_hash: ContextHash1;
}
export interface RecommendationView {
  action_basis: ActionBasis;
  action_text: ActionText;
  coach_response: CoachResponse;
  context_ref: ContextReference;
  earliest_game_ms: EarliestGameMs;
  execution_status: ExecutionStatus;
  goal: Goal;
  kind: Kind8;
  latest_game_ms: LatestGameMs;
  latest_response_id?: LatestResponseId;
  lifecycle: Lifecycle1;
  reason_codes: ReasonCodes1;
  recommendation_id: RecommendationId;
  record: Recommendation;
  revision: Revision1;
  withdrawal_reason: WithdrawalReason1;
}
export interface Recommendation {
  alternatives: Alternatives;
  candidate_actions: CandidateActions;
  context?: DecisionContext | null;
  context_ref?: ContextReference | null;
  evidence_ids: EvidenceIds3;
  goal: Goal1;
  kind: Kind9;
  lifecycle: Lifecycle2;
  limitations: Limitations1;
  model_result_ids: ModelResultIds1;
  plan_id: PlanId2;
  plan_version: PlanVersion2;
  prerequisites: Prerequisites1;
  recommendation_id: RecommendationId1;
  revision: Revision;
  schema_version: SchemaVersion10;
  supersedes_id: SupersedesId;
  timing_window_ids: TimingWindowIds1;
  uncertainty_summary: UncertaintySummary;
  validity: Validity;
  withdrawal_reason: WithdrawalReason;
}
export interface CandidateAction {
  action_basis: ActionBasis1;
  action_id: ActionId1;
  admission: Admission;
  admission_reason_codes: AdmissionReasonCodes;
  description: Description;
  evidence_ids: EvidenceIds2;
  label: Label1;
  model_result_ids: ModelResultIds;
  prerequisites: Prerequisites;
  rule_id: RuleId;
}
export interface Condition1 {
  condition_id: ConditionId;
  description: Description1;
  expected: Expected;
}
export interface ReplayView {
  checkpoints: Checkpoints;
  cursor_game_ms: CursorGameMs2;
  facts: ReplayFacts;
  max_game_ms: MaxGameMs;
  outcome_available: OutcomeAvailable;
  revealed_events: RevealedEvents;
  session_id: SessionId;
}
export interface ReplayCheckpoint {
  game_ms: GameMs;
  label: Label2;
}
export interface ReplayFacts {
  mid_priority: ObservedBoolean;
  objective_spawned: ObservedBoolean;
  river_vision: ObservedBoolean;
}
export interface ObservedBoolean {
  missing_reason: MissingReason;
  value: Value3;
}
export interface RevealedEventView {
  available_game_ms: AvailableGameMs;
  event_id: EventId;
  game_ms: GameMs1;
  label: Label3;
}
export interface ReviewView {
  accepted_options: AcceptedOptions;
  game_no: GameNo1;
  lessons: Lessons;
  map_id: MapId1;
  observed_executions: ObservedExecutions;
  summary: Summary;
  winner_team_id: WinnerTeamId;
}
export interface RulesetView {
  history_ban_restriction: HistoryBanRestriction;
  history_pick_restriction: HistoryPickRestriction;
  label: Label4;
  provenance: Provenance;
  ruleset_id: RulesetId1;
}
export interface SeriesView {
  completed_maps: CompletedMaps;
  game_no: GameNo3;
  label: Label5;
  series_id: SeriesId1;
  teams: Teams;
  wins_required: WinsRequired;
}
export interface CompletedMapView {
  bans: Bans1;
  confirmed_at: ConfirmedAt;
  game_no: GameNo2;
  map_id: MapId2;
  picks: Picks1;
  winner_team_id: WinnerTeamId1;
}
export interface Picks1 {
  [k: string]: string[];
}
export interface TeamView {
  name: Name1;
  score: Score;
  team_id: TeamId1;
}
export interface TimingWindow {
  clock_basis: ClockBasis1;
  closing_conditions: ClosingConditions;
  earliest_game_ms: EarliestGameMs1;
  evidence_ids: EvidenceIds4;
  expiry_condition: ExpiryCondition;
  fallback: Fallback;
  goal: Goal2;
  latest_game_ms: LatestGameMs1;
  missing_reasons: MissingReasons1;
  next_check: NextCheck;
  opening_conditions: OpeningConditions;
  origin_context_ref: ContextReference;
  plan_id: PlanId3;
  plan_version: PlanVersion3;
  preparation_lead_time: PreparationLeadTime;
  prerequisites: Prerequisites2;
  schema_version: SchemaVersion12;
  status: Status1;
  window_id: WindowId;
}
export interface MissingReasons1 {
  [k: string]: string;
}
export interface NextCheck {
  clock_basis: ClockBasis2;
  condition: Condition2;
  game_ms: GameMs2;
}
export interface FixtureMetadata {
  champions: Champions;
  description: Description2;
  draft_steps: DraftSteps;
  fixture_id: FixtureId;
  label: Label6;
  schema_version: SchemaVersion13;
  synthetic: Synthetic2;
  teams: Teams1;
}
export interface FixtureChampion {
  champion_id: ChampionId3;
  name: Name2;
}
export interface CatalogView {
  champions: Champions1;
  checked_at: CheckedAt;
  locale: Locale;
  scope: Scope;
  status: Status2;
  version: Version;
}
export interface CatalogChampion {
  id: Id;
  image_url: ImageUrl;
  key: Key;
  name: Name3;
}
export interface RetrospectiveView {
  availability: Availability;
  checkpoint_count: CheckpointCount;
  context_hash: ContextHash2;
  cursor: Cursor;
  frame: RetrospectiveFrame;
  generation: Generation;
  official_pool: OfficialPool;
  perspective: Perspective1;
  schema_version: SchemaVersion14;
  session_id: SessionId1;
  source_file_sha256: SourceFileSha256;
  source_revision: SourceRevision;
  team_visibility: TeamVisibility;
  version: Version1;
}
export interface RetrospectiveFrame {
  checkpoint: Checkpoint;
  clock_seconds: ClockSeconds;
  draft: Draft;
  file_line: FileLine;
  map_number: MapNumber;
  phase: Phase;
  previous_map_draft: PreviousMapDraft;
  teams: Teams2;
  winner: Winner;
}
export interface ObservedDraftAction {
  champion: Champion;
  kind: Kind10;
  sequence: Sequence;
  side: Side;
  team: Team;
}
export interface ObservedTeam {
  name: Name4;
  observed_money: ObservedMoney;
  side: Side1;
}
export interface RetrospectiveSeek {
  command: Command1;
  context_hash: ContextHash3;
  cursor: Cursor1;
  expected_version: ExpectedVersion;
  idempotency_key: IdempotencyKey7;
  schema_version: SchemaVersion15;
}
