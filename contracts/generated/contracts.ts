/* Generated from canonical Python models. Do not edit. */

export type RiftOracleCoreContract =
  | DecisionContext
  | ContextReference
  | CanonicalEvent
  | Ruleset
  | PlanRevision
  | TimingWindow
  | Recommendation
  | ModelResult;
export type AsOf = string;
export type AvailabilityBasis = string;
export type BranchId = string;
export type CursorGameMs = number | null;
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
export type Kind = 'TEAM' | 'OBSERVER';
export type TeamId = string | null;
export type PlanId = string | null;
export type PlanVersion = number | null;
export type PolicyId = string;
export type PolicyVersion = number;
export type ReplaySessionId = string | null;
export type RulesetId = string;
export type SchemaVersion = '1.0';
export type SeriesContextId = string;
export type SeriesContextVersion = number;
export type SeriesId = string;
export type SnapshotHash = string;
export type StateId = string;
export type StateVersion = number;
export type VisibilityScope = string;
export type WorkspaceId = string;
export type ContextHash = string;
export type ImmutableContextId = string;
export type ActorId = string | null;
export type AllowedPurposes = string[];
export type AvailabilityBasis1 = string;
export type AvailableAt = string | null;
export type X = number;
export type Y = number;
export type CorrectionId = string | null;
export type EventId = string;
export type EventRevision = number;
export type EventType = 'CONDITION_OBSERVED' | 'ITEM_PURCHASED' | 'MAP_STARTED' | 'MAP_ENDED';
export type GameMs = number;
export type IngestAt = string | null;
export type LicenseId = string;
export type Lineage = string[];
export type MapId1 = string;
export type OccurredAt = string | null;
export type Payload =
  ConditionObservedPayload | ItemPurchasedPayload | MapStartedPayload | MapEndedPayload;
export type ConditionId = string;
export type MissingReason = string | null;
export type Value = boolean | null;
export type ItemId = string;
export type StartKind = 'SYNTHETIC' | 'OBSERVED';
export type WinnerTeamId = string;
export type ReceivedAt = string | null;
export type SchemaVersion1 = '1.0';
export type SeriesId1 = string;
export type SourceId = string;
export type SourceSeq = number | null;
export type SourceSessionId = string | null;
export type TargetId = string | null;
export type VisibilityMask = string;
/**
 * @minItems 1
 */
export type ChampionUniverse = [string, ...string[]];
export type CurrentMapUnique = boolean;
export type DisabledChampions = string[];
export type DraftOrder = [DraftStep, ...DraftStep[]] | [PriorityDraftStep, ...PriorityDraftStep[]];
export type Kind1 = 'PICK' | 'BAN';
export type TeamId1 = string;
export type Kind2 = 'PICK' | 'BAN';
export type Priority = 'FIRST' | 'SECOND';
export type EffectiveScope = string;
export type EngineSchemaVersion = '1.0';
export type HistoryBanScope = 'NONE' | 'OWN_TEAM' | 'BOTH_TEAMS';
export type HistoryEligibility = 'CONFIRMED_COMPLETED';
export type HistoryPickScope = 'NONE' | 'OWN_TEAM' | 'BOTH_TEAMS';
export type Label = string;
export type MaxGames = number;
export type PoolBasis = ('OFFICIAL_VERIFIED' | 'PATCH_POOL_MINUS_FEARLESS') | null;
export type PoolBasisCaveats = string[];
export type Provenance = 'OFFICIAL_SOURCE' | 'CUSTOM_SIMULATION' | 'SYNTHETIC_FIXTURE';
export type RulesetId1 = string;
export type SchemaVersion2 = '1.0';
export type SemanticVersion = string;
export type ContentHash = string;
export type Reference = string;
export type RetrievedAt = string;
export type Sections = string[];
export type SourceReferences = RuleSource[];
export type ValidationStatus = 'NOT_RUN' | 'PASS' | 'FAIL';
export type VerificationStatus = 'UNVERIFIED' | 'VERIFIED';
export type WinsRequired = number;
export type ActivatedAt = string;
export type ActorId1 = string;
export type ContextHash1 = string;
export type Assumptions = string[];
export type AuthorKind = 'HUMAN' | 'AGENT' | 'SYSTEM';
export type BranchId1 = string;
export type ChangeReason = string;
export type Constraints = string[];
export type EvidenceIds = string[];
export type Lifecycle = 'PROPOSED' | 'ACTIVE' | 'SUPERSEDED' | 'ARCHIVED';
export type MapObjectives = string[];
export type ParentVersion = number | null;
export type PlanId1 = string;
export type PlanVersion1 = number;
export type Audience = 'STAFF_ONLY' | 'PLAYER_VISIBLE';
export type Fallback = string;
export type Phase = string;
export type RevokedAt = string | null;
export type Role = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type SourceNoteId = string | null;
export type TaskId = string;
export type Trigger = string;
export type UpdatedAt = string;
export type UpdatedBy = string;
export type RoleTasks = RoleTask[];
export type ScenarioOptions = string[];
export type SchemaVersion3 = '1.0';
export type SeriesIntent = string;
export type TimingWindowIds = string[];
export type WorkspaceId1 = string;
export type ClockBasis = 'GAME' | 'WALL' | 'CONTEXT';
export type ConditionId1 = string;
export type Description = string;
export type Expected = boolean;
export type ClosingConditions = Condition[];
export type EarliestGameMs = number | null;
export type EvidenceIds1 = string[];
export type ExpiryCondition = string;
export type Fallback1 = string;
export type Goal = string;
export type LatestGameMs = number | null;
export type ClockBasis1 = 'GAME' | 'WALL' | 'CONTEXT';
export type Condition1 = string;
export type GameMs1 = number | null;
export type OpeningConditions = Condition[];
export type PlanId2 = string;
export type PlanVersion2 = number;
export type PreparationLeadTime = number;
export type Prerequisites = Condition[];
export type SchemaVersion4 = '1.0';
export type Status = 'NOT_STARTED' | 'OPEN' | 'CLOSED' | 'INVALIDATED' | 'UNKNOWN';
export type WindowId = string;
export type Alternatives = string[];
export type ActionBasis = 'PLAN_DERIVED' | 'DETERMINISTIC_RULE' | 'MODEL_DERIVED';
export type ActionId = string;
export type Admission = 'ADMITTED' | 'WITHHELD';
export type AdmissionReasonCodes = string[];
export type Description1 = string;
export type EvidenceIds2 = string[];
export type Label1 = string;
export type ModelResultIds = string[];
export type Prerequisites1 = Condition[];
export type RuleId = string | null;
export type CandidateActions = CandidateAction[];
export type EvidenceIds3 = string[];
export type Goal1 = string;
export type Kind3 = 'OBSERVATION' | 'CHECK' | 'ACTION_OPTION' | 'PLAN_REVISION';
export type Lifecycle1 = 'PROPOSED' | 'ACTIVE' | 'SUPERSEDED' | 'EXPIRED' | 'REVOKED';
export type Limitations = string[];
export type ModelResultIds1 = string[];
export type PlanId3 = string | null;
export type PlanVersion3 = number | null;
export type Prerequisites2 = Condition[];
export type RecommendationId = string;
export type Revision = number;
export type SchemaVersion5 = '1.0';
export type SupersedesId = string | null;
export type TimingWindowIds1 = string[];
export type UncertaintySummary = string;
export type ClockBasis2 = 'GAME' | 'WALL' | 'CONTEXT';
export type Condition2 = string;
export type ModelUseGate = string;
export type StateDependencyIds = string[];
export type ValidUntil = string | null;
export type WithdrawalReason = string | null;
export type Assumptions1 = string[];
export type Estimate =
  (ProbabilityEstimate | CategoricalEstimate | TimeQuantileEstimate | DescriptiveEstimate) | null;
export type Kind4 = 'PROBABILITY';
export type Value1 = number;
export type Kind5 = 'CATEGORICAL_DISTRIBUTION';
export type TruncatedMass = number;
/**
 * @minItems 1
 */
export type Values = [CategoryProbability, ...CategoryProbability[]];
export type Label2 = string;
export type Probability = number;
export type Kind6 = 'TIME_QUANTILE';
export type Quantile = number;
export type ReferenceEvent = string;
export type Unit = 'ms';
export type Value2 = number;
export type Kind7 = 'DESCRIPTIVE_VALUE';
export type Unit1 = string;
export type Value3 = number;
export type EstimateKind =
  'PROBABILITY' | 'CATEGORICAL_DISTRIBUTION' | 'TIME_QUANTILE' | 'DESCRIPTIVE_VALUE';
export type EvidenceBasis =
  ('OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY' | 'MODEL_ESTIMATE') | null;
export type EvidenceClass = ('OBSERVED' | 'MODEL_ESTIMATE' | 'CAUSAL_EVIDENCE') | null;
export type EvidenceIds4 = string[];
export type ModelId = string;
export type ModelVersion = string;
export type ReasonCodes = string[];
export type RequestId = string;
export type ResultId = string;
export type SchemaVersion6 = '1.0';
export type Status1 = 'OK' | 'DESCRIPTIVE_ONLY' | 'NO_RECOMMENDATION';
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
export type Limitations1 = string[];
export type Lower = number;
export type Method = string;
export type Upper = number;

export interface DecisionContext {
  as_of: AsOf;
  availability_basis: AvailabilityBasis;
  branch_id: BranchId;
  context_missing_reasons: ContextMissingReasons;
  cursor_game_ms: CursorGameMs;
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
  schema_version: SchemaVersion;
  series_context_id: SeriesContextId;
  series_context_version: SeriesContextVersion;
  series_id: SeriesId;
  snapshot_hash: SnapshotHash;
  state_id: StateId;
  state_version: StateVersion;
  visibility_scope: VisibilityScope;
  workspace_id: WorkspaceId;
}
export interface ContextMissingReasons {
  [k: string]: string;
}
export interface Perspective {
  kind: Kind;
  team_id: TeamId;
}
export interface ContextReference {
  context_hash: ContextHash;
  immutable_context_id: ImmutableContextId;
}
export interface CanonicalEvent {
  actor_id: ActorId;
  allowed_purposes: AllowedPurposes;
  availability_basis: AvailabilityBasis1;
  available_at: AvailableAt;
  coords: Coordinates | null;
  correction_id: CorrectionId;
  event_id: EventId;
  event_revision: EventRevision;
  event_type: EventType;
  game_ms: GameMs;
  ingest_at: IngestAt;
  license_id: LicenseId;
  lineage: Lineage;
  map_id: MapId1;
  missing_reasons: MissingReasons;
  occurred_at: OccurredAt;
  payload: Payload;
  received_at: ReceivedAt;
  schema_version: SchemaVersion1;
  series_id: SeriesId1;
  source_id: SourceId;
  source_seq: SourceSeq;
  source_session_id: SourceSessionId;
  target_id: TargetId;
  visibility_mask: VisibilityMask;
}
export interface Coordinates {
  x: X;
  y: Y;
}
export interface MissingReasons {
  [k: string]: string;
}
export interface ConditionObservedPayload {
  condition_id: ConditionId;
  missing_reason: MissingReason;
  value: Value;
}
export interface ItemPurchasedPayload {
  item_id: ItemId;
}
export interface MapStartedPayload {
  start_kind: StartKind;
}
export interface MapEndedPayload {
  winner_team_id: WinnerTeamId;
}
export interface Ruleset {
  champion_universe: ChampionUniverse;
  current_map_unique: CurrentMapUnique;
  disabled_champions: DisabledChampions;
  draft_order: DraftOrder;
  effective_scope: EffectiveScope;
  engine_schema_version: EngineSchemaVersion;
  history_ban_scope: HistoryBanScope;
  history_eligibility: HistoryEligibility;
  history_pick_scope: HistoryPickScope;
  label: Label;
  max_games: MaxGames;
  pool_basis?: PoolBasis;
  pool_basis_caveats?: PoolBasisCaveats;
  provenance: Provenance;
  ruleset_id: RulesetId1;
  schema_version: SchemaVersion2;
  semantic_version: SemanticVersion;
  source_references: SourceReferences;
  validation_status: ValidationStatus;
  verification_status: VerificationStatus;
  wins_required: WinsRequired;
}
export interface DraftStep {
  kind: Kind1;
  team_id: TeamId1;
}
export interface PriorityDraftStep {
  kind: Kind2;
  priority: Priority;
}
export interface RuleSource {
  content_hash: ContentHash;
  reference: Reference;
  retrieved_at: RetrievedAt;
  sections: Sections;
}
export interface PlanRevision {
  activation: ActivationRecord | null;
  assumptions: Assumptions;
  author_kind: AuthorKind;
  branch_id: BranchId1;
  change_reason: ChangeReason;
  constraints: Constraints;
  evidence_ids: EvidenceIds;
  lifecycle: Lifecycle;
  map_objectives: MapObjectives;
  originating_context_ref: ContextReference;
  parent_version: ParentVersion;
  plan_id: PlanId1;
  plan_version: PlanVersion1;
  role_tasks?: RoleTasks;
  scenario_options: ScenarioOptions;
  schema_version: SchemaVersion3;
  series_intent: SeriesIntent;
  timing_window_ids: TimingWindowIds;
  workspace_id: WorkspaceId1;
}
export interface ActivationRecord {
  activated_at: ActivatedAt;
  actor_id: ActorId1;
  context_hash: ContextHash1;
}
export interface RoleTask {
  audience?: Audience;
  fallback: Fallback;
  phase: Phase;
  revoked_at?: RevokedAt;
  role: Role;
  source_note_id?: SourceNoteId;
  task_id: TaskId;
  trigger: Trigger;
  updated_at: UpdatedAt;
  updated_by: UpdatedBy;
}
export interface TimingWindow {
  clock_basis: ClockBasis;
  closing_conditions: ClosingConditions;
  earliest_game_ms: EarliestGameMs;
  evidence_ids: EvidenceIds1;
  expiry_condition: ExpiryCondition;
  fallback: Fallback1;
  goal: Goal;
  latest_game_ms: LatestGameMs;
  missing_reasons: MissingReasons1;
  next_check: NextCheck;
  opening_conditions: OpeningConditions;
  origin_context_ref: ContextReference;
  plan_id: PlanId2;
  plan_version: PlanVersion2;
  preparation_lead_time: PreparationLeadTime;
  prerequisites: Prerequisites;
  schema_version: SchemaVersion4;
  status: Status;
  window_id: WindowId;
}
export interface Condition {
  condition_id: ConditionId1;
  description: Description;
  expected: Expected;
}
export interface MissingReasons1 {
  [k: string]: string;
}
export interface NextCheck {
  clock_basis: ClockBasis1;
  condition: Condition1;
  game_ms: GameMs1;
}
export interface Recommendation {
  alternatives: Alternatives;
  candidate_actions: CandidateActions;
  context?: DecisionContext | null;
  context_ref?: ContextReference | null;
  evidence_ids: EvidenceIds3;
  goal: Goal1;
  kind: Kind3;
  lifecycle: Lifecycle1;
  limitations: Limitations;
  model_result_ids: ModelResultIds1;
  plan_id: PlanId3;
  plan_version: PlanVersion3;
  prerequisites: Prerequisites2;
  recommendation_id: RecommendationId;
  revision: Revision;
  schema_version: SchemaVersion5;
  supersedes_id: SupersedesId;
  timing_window_ids: TimingWindowIds1;
  uncertainty_summary: UncertaintySummary;
  validity: Validity;
  withdrawal_reason: WithdrawalReason;
}
export interface CandidateAction {
  action_basis: ActionBasis;
  action_id: ActionId;
  admission: Admission;
  admission_reason_codes: AdmissionReasonCodes;
  description: Description1;
  evidence_ids: EvidenceIds2;
  label: Label1;
  model_result_ids: ModelResultIds;
  prerequisites: Prerequisites1;
  rule_id: RuleId;
}
export interface Validity {
  clock_basis: ClockBasis2;
  condition: Condition2;
  model_use_gate: ModelUseGate;
  state_dependency_ids: StateDependencyIds;
  valid_until: ValidUntil;
}
export interface ModelResult {
  assumptions: Assumptions1;
  context?: DecisionContext | null;
  context_ref?: ContextReference | null;
  estimate: Estimate;
  estimate_kind: EstimateKind;
  evidence_basis?: EvidenceBasis;
  evidence_class: EvidenceClass;
  evidence_ids: EvidenceIds4;
  model_id: ModelId;
  model_version: ModelVersion;
  reason_codes: ReasonCodes;
  request_id: RequestId;
  result_id: ResultId;
  schema_version: SchemaVersion6;
  status: Status1;
  support: Support;
  synthetic: Synthetic;
  target: Target;
  target_definition_id: TargetDefinitionId;
  uncertainty: Uncertainty | null;
  validity: Validity;
}
export interface ProbabilityEstimate {
  kind: Kind4;
  value: Value1;
}
export interface CategoricalEstimate {
  kind: Kind5;
  truncated_mass: TruncatedMass;
  values: Values;
}
export interface CategoryProbability {
  label: Label2;
  probability: Probability;
}
export interface TimeQuantileEstimate {
  kind: Kind6;
  quantile: Quantile;
  reference_event: ReferenceEvent;
  unit: Unit;
  value: Value2;
}
export interface DescriptiveEstimate {
  kind: Kind7;
  unit: Unit1;
  value: Value3;
}
export interface Support {
  coverage: Coverage;
  cutoff: Cutoff;
  effective_n: EffectiveN;
  missing_reasons: MissingReasons2;
  n: N;
  support_groups: SupportGroups;
  unit: Unit2;
}
export interface MissingReasons2 {
  [k: string]: string;
}
export interface Uncertainty {
  interval_type: IntervalType;
  level: Level;
  limitations: Limitations1;
  lower: Lower;
  method: Method;
  upper: Upper;
}
