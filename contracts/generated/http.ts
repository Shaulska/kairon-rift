/* Generated from canonical Python models. Do not edit. */

export type RiftOracleHttpContract =
  | CreateWorkspaceRequest
  | WorkspaceCommand
  | NextMapRequest
  | AssessPlanRequest
  | ReviewAdaptRequest
  | DraftActionRequest
  | DraftLockRequest
  | ActivatePlanRequest
  | ReplayCommandRequest
  | CoachResponseRequest
  | WorkspaceSnapshot
  | FixtureMetadata
  | CatalogView
  | PatchLookup
  | RetrospectiveView
  | RetrospectiveSeek
  | DelayedSeriesView
  | StartTimedReplay
  | ControlTimedReplay
  | TimedReplayView
  | AttachedScoutingFinding
  | ScoutingTeamsResponse
  | ScoutingProfileResponse
  | DraftRangeResponse
  | PlanMonitorResponse
  | MonitorWindowDetailResponse
  | ReviewAdaptationView
  | AuthSessionRequest
  | AuthStatusResponse
  | AgentAskRequest
  | AgentAnswerResponse
  | OpsHealthResponse
  | PatchRegimesResponse
  | ResearchRunsResponse
  | WorkspaceExportRequest
  | WorkspaceExportResponse;
export type FixtureId = string;
export type IdempotencyKey = string;
export type SchemaVersion = '1.0';
export type ContextHash = string;
export type ImmutableContextId = string;
export type ExpectedStateVersion = number;
export type IdempotencyKey1 = string;
export type SchemaVersion1 = '1.0';
export type WorkspaceId = string;
export type ExpectedStateVersion1 = number;
export type IdempotencyKey2 = string;
export type ReservePick = string | null;
export type SchemaVersion2 = '1.0';
export type WorkspaceId1 = string;
export type AsOf = string;
export type AttachedAt = string | null;
export type Axis = 'ROLE_POOL_BLIND' | 'OBJECTIVE_TRADEOFF' | 'RIVER_ENTRY_PROXY';
export type Cutoff = string;
export type DecisionEffect = 'CONFIRMS' | 'CHALLENGES' | 'REOPENS';
export type Denominator = number;
export type EvidenceBasis = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type FindingId = string;
export type SourceMode = 'LOCAL_GRID_ARCHIVE' | 'SYNTHETIC_FIXTURE';
export type Summary = string;
export type TargetAssumption = string;
export type TeamId = string;
export type TeamName = string;
export type Visibility = 'OBSERVER_OBJECTIVE' | 'TEAM_VISION_UNKNOWN';
export type AttachedScoutingFindings = AttachedScoutingFinding[];
export type BranchId = ('primary' | 'substitute') | null;
export type ExpectedStateVersion2 = number;
export type IdempotencyKey3 = string;
export type Fallback = string;
export type FlexiblePick = string;
export type Objective = string;
export type PickOrder = 'FIRST' | 'SECOND';
export type Priority = string;
export type RequiredPick = string;
export type WinCondition = string;
export type Window = 'RIVER_09' | 'MANUAL';
export type Operation = 'ASSESS' | 'SELECT' | 'MANUAL_DRAFT' | 'ATTACH_SCOUTING';
export type SchemaVersion3 = '1.0';
export type WorkspaceId2 = string;
export type AlternativeId = string;
export type CoachNote = string | null;
export type ExpectedStateVersion3 = number;
export type IdempotencyKey4 = string;
export type MarkId = string;
export type SchemaVersion4 = '1.0';
export type WorkspaceId3 = string;
export type ActingTeamId = string;
export type ChampionId = string;
export type Kind = 'PICK' | 'BAN';
export type ExpectedDraftVersion = number;
export type ExpectedStateVersion4 = number;
export type IdempotencyKey5 = string;
export type SchemaVersion5 = '1.0';
export type WorkspaceId4 = string;
export type ExpectedDraftVersion1 = number;
export type ExpectedStateVersion5 = number;
export type IdempotencyKey6 = string;
export type SchemaVersion6 = '1.0';
export type WorkspaceId5 = string;
export type ExpectedPlanVersion = number;
export type ExpectedStateVersion6 = number;
export type IdempotencyKey7 = string;
export type OriginatingContextHash = string;
export type SchemaVersion7 = '1.0';
export type SelectedRevision = number;
export type WorkspaceId6 = string;
export type Command = 'step' | 'seek' | 'reset';
export type CursorGameMs = number | null;
export type ExpectedStateVersion7 = number;
export type IdempotencyKey8 = string;
export type SchemaVersion8 = '1.0';
export type WorkspaceId7 = string;
export type ExpectedResponseId = string | null;
export type ExpectedStateVersion8 = number;
export type IdempotencyKey9 = string;
export type Response = 'ACKNOWLEDGED' | 'ACCEPTED' | 'DEFERRED' | 'REJECTED';
export type SchemaVersion9 = '1.0';
export type WorkspaceId8 = string;
export type ActivatedAt = string;
export type ActorId = string;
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
export type PlanId = string;
export type PlanVersion = number;
export type ScenarioOptions = string[];
export type SchemaVersion10 = '1.0';
export type SeriesIntent = string;
export type TimingWindowIds = string[];
export type WorkspaceId9 = string;
export type AttachedScoutingFindings1 = AttachedScoutingFinding[];
export type AuthorKind1 = 'HUMAN' | 'SYSTEM';
export type ActingTeamId1 = string;
export type ChampionId1 = string;
export type Kind1 = 'PICK' | 'BAN';
export type Actions = AssessedDraftAction[];
export type Assumption = string;
export type BranchId2 = 'primary' | 'substitute';
export type EvidenceIds1 = string[];
export type Label = string;
export type NextPool = string[];
export type PatchEffect = string;
export type PickId = string;
export type Branches = AssessedBranch[];
export type Cutoff1 = string;
export type GameNo = number;
export type Limitations = string[];
export type ManualDraft = boolean;
export type AvailableAt = string;
export type ChampionId2 = string;
export type Change = string;
export type CurrentReadyMs = number;
export type FromPatch = string;
export type PreviousReadyMs = number;
export type SourceId = string;
export type ToPatch = string;
export type PatchId = string;
export type PoolBasis = 'OFFICIAL_VERIFIED' | 'PATCH_POOL_MINUS_FEARLESS';
export type PoolBasisCaveats = string[];
export type RulesetId = string;
export type SelectedBranchId = ('primary' | 'substitute') | null;
export type Side = 'BLUE' | 'RED' | 'UNKNOWN';
export type Cutoff2 = string;
export type Denominator1 = number | null;
export type Filters = string[];
export type Finding = string;
export type GameIds = string[];
export type AvailableAt1 = string;
export type GameId = string;
export type OpeningBans = string[];
export type Games = ScoutGame[];
export type Numerator = number | null;
export type SourceId1 = string;
export type AttachedScoutingFindings2 = AttachedScoutingFinding[];
export type ActivatedAt1 = string | null;
export type ActivatedByActorId = string | null;
export type AdaptationId = string;
export type AlternativeId1 = string;
export type AlternativeLabel = string;
export type AlternativeRationale = string;
export type CoachNote1 = string | null;
export type EvidenceIds2 = string[];
export type MarkGameClockSeconds = number;
export type MarkId1 = string;
export type After = string;
export type Before = string;
export type EvidenceBasis1 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type EvidenceIds3 = string[];
export type Field = 'objective_focus' | 'prerequisite_threshold' | 'fallback';
export type Label1 = string;
export type Reason = string;
export type PlanDiff = PlanDiffEntry[];
export type PlanId1 = string;
export type PriorPlanVersion = number;
export type ProposedByActorId = string;
export type ProposedPlanVersion = number;
export type SourceGameNo = number;
export type SourceMapId = string;
export type Status = 'PROPOSED' | 'ACTIVATED';
export type TargetGameNo = number;
export type AsOf1 = string;
export type AvailabilityBasis = string;
export type BranchId3 = string;
export type CursorGameMs1 = number | null;
export type DatasetVersion = string | null;
export type FeatureSetVersion = string | null;
export type GameNo1 = number;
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
export type PatchId1 = string | null;
export type Kind2 = 'TEAM' | 'OBSERVER';
export type TeamId1 = string | null;
export type PlanId2 = string | null;
export type PlanVersion1 = number | null;
export type PolicyId = string;
export type PolicyVersion = number;
export type ReplaySessionId = string | null;
export type RulesetId1 = string;
export type SchemaVersion11 = '1.0';
export type SeriesContextId = string;
export type SeriesContextVersion = number;
export type SeriesId = string;
export type SnapshotHash = string;
export type StateId = string;
export type StateVersion = number;
export type VisibilityScope = string;
export type WorkspaceId10 = string;
export type ActingTeamId2 = string;
export type ActionId = string;
export type ChampionId3 = string;
export type Kind3 = 'PICK' | 'BAN';
export type Actions1 = DraftActionView[];
export type Bans = string[];
export type Complete = boolean;
export type DraftId = string;
export type DraftVersion = number;
export type Locked = boolean;
export type ActingTeamId3 = string;
export type Kind4 = 'PICK' | 'BAN';
export type Available = boolean;
export type ChampionId4 = string;
export type Name = string;
export type Reasons = string[];
export type Pool = ChampionView[];
export type Basis = 'SYNTHETIC_FIXED_PROFILE' | 'SYNTHETIC_FIRST_SELECTION';
export type BlueTeamId = string | null;
export type FirstPickTeamId = string | null;
export type MissingReason = 'DRAFT_PRIORITY_UNRESOLVED' | null;
export type RedTeamId = string | null;
export type SecondPickTeamId = string | null;
export type SelectionRightTeamId = string | null;
export type SideMissingReason = 'MAP_SIDE_UNRESOLVED' | null;
export type SourceId2 = string;
export type ChampionId5 = string;
export type AvailableGames = number;
export type EligibleGames = number;
export type GameIds1 = string[];
export type GameNo2 = number;
export type PickedGames = number;
export type ReachedGames = number;
/**
 * @minItems 2
 * @maxItems 2
 */
export type ScoreBefore = [number, number];
export type Cohorts = MapCohort[];
export type Cutoff3 = string;
export type MaxGames = number;
export type PatchId2 = string;
export type RulesetId2 = string;
export type SourceId3 = string;
export type Assumptions1 = string[];
export type Estimate =
  (ProbabilityEstimate | CategoricalEstimate | TimeQuantileEstimate | DescriptiveEstimate) | null;
export type Kind5 = 'PROBABILITY';
export type Value = number;
export type Kind6 = 'CATEGORICAL_DISTRIBUTION';
export type TruncatedMass = number;
/**
 * @minItems 1
 */
export type Values = [CategoryProbability, ...CategoryProbability[]];
export type Label2 = string;
export type Probability = number;
export type Kind7 = 'TIME_QUANTILE';
export type Quantile = number;
export type ReferenceEvent = string;
export type Unit = 'ms';
export type Value1 = number;
export type Kind8 = 'DESCRIPTIVE_VALUE';
export type Unit1 = string;
export type Value2 = number;
export type EstimateKind =
  'PROBABILITY' | 'CATEGORICAL_DISTRIBUTION' | 'TIME_QUANTILE' | 'DESCRIPTIVE_VALUE';
export type EvidenceBasis2 =
  ('OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY' | 'MODEL_ESTIMATE') | null;
export type EvidenceClass = ('OBSERVED' | 'MODEL_ESTIMATE' | 'CAUSAL_EVIDENCE') | null;
export type EvidenceIds4 = string[];
export type Message = string;
export type ModelId = string;
export type ModelVersion = string;
export type ReasonCodes = string[];
export type RequestId = string;
export type ResultId = string;
export type SchemaVersion12 = '1.0';
export type Status1 = 'OK' | 'DESCRIPTIVE_ONLY' | 'NO_RECOMMENDATION';
export type Coverage = number | null;
export type Cutoff4 = string | null;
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
export type ClockBasis = 'GAME' | 'WALL' | 'CONTEXT';
export type Condition = string;
export type ModelUseGate = string;
export type StateDependencyIds = string[];
export type ValidUntil = string | null;
export type Notice = string;
export type Assumptions2 = string[];
export type AuthorKind2 = 'HUMAN' | 'AGENT' | 'SYSTEM';
export type BranchId4 = string;
export type ChangeReason1 = string;
export type Constraints1 = string[];
export type EvidenceIds5 = string[];
export type Lifecycle1 = 'PROPOSED' | 'ACTIVE' | 'SUPERSEDED' | 'ARCHIVED';
export type MapObjectives1 = string[];
export type ParentVersion1 = number | null;
export type PlanId3 = string;
export type PlanVersion2 = number;
export type ScenarioOptions1 = string[];
export type SchemaVersion13 = '1.0';
export type SeriesIntent1 = string;
export type TimingWindowIds1 = string[];
export type Title = string;
export type WorkspaceId11 = string;
export type ActionBasis = ('PLAN_DERIVED' | 'DETERMINISTIC_RULE' | 'MODEL_DERIVED') | null;
export type ActionText = string;
export type CoachResponse = 'PENDING' | 'ACKNOWLEDGED' | 'ACCEPTED' | 'DEFERRED' | 'REJECTED';
export type EarliestGameMs = number | null;
export type ExecutionStatus = 'UNKNOWN';
export type Goal = string;
export type Kind9 = 'OBSERVATION' | 'CHECK' | 'ACTION_OPTION' | 'PLAN_REVISION';
export type LatestGameMs = number | null;
export type LatestResponseId = string | null;
export type Lifecycle2 = 'PROPOSED' | 'ACTIVE' | 'SUPERSEDED' | 'EXPIRED' | 'REVOKED';
export type OpportunityId = string | null;
export type ReasonCodes1 = string[];
export type RecommendationId = string;
export type Alternatives = string[];
export type ActionBasis1 = 'PLAN_DERIVED' | 'DETERMINISTIC_RULE' | 'MODEL_DERIVED';
export type ActionId1 = string;
export type Admission = 'ADMITTED' | 'WITHHELD';
export type AdmissionReasonCodes = string[];
export type Description = string;
export type EvidenceIds6 = string[];
export type Label3 = string;
export type ModelResultIds = string[];
export type ConditionId = string;
export type Description1 = string;
export type Expected = boolean;
export type Prerequisites = Condition1[];
export type RuleId = string | null;
export type CandidateActions = CandidateAction[];
export type EvidenceIds7 = string[];
export type Goal1 = string;
export type Kind10 = 'OBSERVATION' | 'CHECK' | 'ACTION_OPTION' | 'PLAN_REVISION';
export type Lifecycle3 = 'PROPOSED' | 'ACTIVE' | 'SUPERSEDED' | 'EXPIRED' | 'REVOKED';
export type Limitations2 = string[];
export type ModelResultIds1 = string[];
export type PlanId4 = string | null;
export type PlanVersion3 = number | null;
export type Prerequisites1 = Condition1[];
export type RecommendationId1 = string;
export type Revision = number;
export type SchemaVersion14 = '1.0';
export type SupersedesId = string | null;
export type TimingWindowIds2 = string[];
export type UncertaintySummary = string;
export type WithdrawalReason = string | null;
export type Revision1 = number;
export type WithdrawalReason1 = string | null;
export type Recommendations = RecommendationView[];
export type GameMs = number;
export type Label4 = string;
export type Checkpoints = ReplayCheckpoint[];
export type CursorGameMs2 = number;
export type MissingReason1 = string | null;
export type Value3 = boolean | null;
export type MaxGameMs = number;
export type OutcomeAvailable = boolean;
export type AvailableGameMs = number;
export type EventId = string;
export type GameNo3 = number;
export type WinnerTeamId = string;
export type AvailableGameMs1 = number;
export type EventId1 = string;
export type GameMs1 = number;
export type Label5 = string;
export type RevealedEvents = RevealedEventView[];
export type SessionId = string;
export type AcceptedOptions = number;
export type GameNo4 = number;
export type Lessons = string[];
export type MapId1 = string;
export type NextPool1 = string[] | null;
export type ObservedExecutions = number | null;
export type Summary1 = string;
export type WinnerTeamId1 = string;
export type After1 = string;
export type Basis1 = 'CONFIRMED_HISTORY' | 'COACH_EDIT' | 'AVAILABLE_CANDIDATE';
export type Before1 = string;
export type EvidenceIds8 = string[];
export type Field1 = string;
export type Reason1 = string;
export type Changes = RevisionChange[];
export type GameNo5 = number;
export type NextPool2 = string[];
export type PreviousBranchId = 'primary' | 'substitute';
export type PreviousPick = string;
export type PriorPlanVersion1 = number;
export type SelectedPick = string | null;
export type SpentEvidenceIds = string[];
export type HistoryBanRestriction = 'NONE';
export type HistoryPickRestriction = 'BOTH_TEAMS';
export type Label6 = string;
export type Provenance = 'SYNTHETIC_FIXTURE';
export type RulesetId3 = string;
export type SchemaVersion15 = '1.0';
export type Bans1 = string[];
export type ConfirmedAt = string;
export type GameNo6 = number;
export type MapId2 = string;
export type WinnerTeamId2 = string;
export type CompletedMaps = CompletedMapView[];
export type FixtureId1 = string;
export type GameNo7 = number;
export type Label7 = string;
export type MaxGames1 = number;
export type ReachableGames = number[];
export type SeriesId1 = string;
export type Name1 = string;
export type Score = number;
export type TeamId2 = string;
export type Teams = TeamView[];
export type WinsRequired = number;
export type Assumption1 = string;
export type BranchId5 = 'primary' | 'substitute';
export type AssumedWinnerTeamId = string;
export type FallbackStatus = 'RESERVED' | 'PICKED_NOW' | 'UNAVAILABLE' | 'UNUSED_AT_END';
export type GameNo8 = number;
export type ReachableScores = [number, number][];
/**
 * @minItems 2
 * @maxItems 2
 */
export type ScoreAfter = [number, number];
/**
 * @minItems 2
 * @maxItems 2
 */
export type ScoreBefore1 = [number, number];
export type Games1 = ProjectedGame[];
export type Branches1 = SeriesBranch[];
/**
 * @minItems 2
 * @maxItems 2
 */
export type ConfirmedScore = [number, number];
export type Cutoff5 = string | null;
export type FallbackPickId = string;
export type MaxGames2 = number;
export type PoolBasis1 = 'OFFICIAL_VERIFIED' | 'PATCH_POOL_MINUS_FEARLESS';
export type PoolBasisCaveats1 = string[];
export type RoleFeasibility = 'UNKNOWN';
export type RulesetId4 = string | null;
export type SeriesContextVersion1 = number;
export type StartGameNo = number;
export type TeamIds = string[];
export type WinsRequired1 = number;
export type Stage = 'DRAFT' | 'PLAN' | 'REPLAY' | 'REVIEW' | 'COMPLETE';
export type Synthetic1 = true;
export type ClockBasis1 = 'GAME' | 'WALL' | 'CONTEXT';
export type ClosingConditions = Condition1[];
export type EarliestGameMs1 = number | null;
export type EvidenceIds9 = string[];
export type ExpiryCondition = string;
export type Fallback1 = string;
export type Goal2 = string;
export type LatestGameMs1 = number | null;
export type LatestStartGameMs = number | null;
export type ClockBasis2 = 'GAME' | 'WALL' | 'CONTEXT';
export type Condition2 = string;
export type GameMs2 = number | null;
export type OpeningConditions = Condition1[];
export type PlanId5 = string;
export type PlanVersion4 = number;
export type PreparationLeadTime = number;
export type Prerequisites2 = Condition1[];
export type SchemaVersion16 = '1.0';
export type Status2 = 'NOT_STARTED' | 'OPEN' | 'CLOSED' | 'INVALIDATED' | 'UNKNOWN';
export type StatusReason = string | null;
export type WindowId = string;
export type WorkspaceId12 = string;
export type ChampionId6 = string;
export type Name2 = string;
export type Champions = FixtureChampion[];
export type Description2 = string;
export type DraftSteps = number;
export type FixtureId2 = string;
export type Label8 = string;
export type SchemaVersion17 = '1.0';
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
export type Status3 = 'ready' | 'stale' | 'unavailable' | 'unknown_patch';
export type Version = string | null;
export type Cutoff6 = string;
export type Mode1 = string | null;
export type NotesRevision = string | null;
export type OfficialLabel = string | null;
export type Scope1 = 'PUBLIC_PATCH' | 'TOURNAMENT_STAGE';
export type SourceBuild = string | null;
export type StageId = string | null;
export type TournamentId = string | null;
export type Build = string;
/**
 * @minItems 5
 * @maxItems 5
 */
export type CooldownSecondsByRank = [number, number, number, number, number];
export type ObservedAt = string;
export type Sha256 = string;
export type Url = string;
export type AvailableAt2 = string;
export type ChampionId7 = string;
export type ChampionKey = string;
export type EvidenceId = string;
export type Mode2 = string;
export type BodySha256 = string;
export type ContentId = string;
export type CurrentRankOneSeconds = number;
export type ObservedAt1 = string;
export type PreviousRankOneSeconds = number;
export type PublishedAt = string;
export type Revision2 = string;
export type Url1 = string;
export type OfficialLabel1 = string;
export type SpellId = string;
export type StageId1 = null;
export type TournamentId1 = null;
export type ElapsedSeconds = number;
export type Premise = string;
export type SecondCastReadyAfter = boolean;
export type SecondCastReadyBefore = boolean;
export type UnaffectedAlternative = string;
export type Reason2 = string | null;
export type Status4 = 'VERIFIED' | 'PENDING';
export type Availability = 'VIRTUAL_FILE_ORDER';
export type CheckpointCount = number;
export type ContextHash2 = string;
export type Cursor = number;
export type Checkpoint =
  | 'Draft in progress'
  | 'Opening draft'
  | 'Completed draft'
  | 'In game'
  | 'Map review'
  | 'Blue side dragon by 10:00 — unknown'
  | 'Red side dragon by 10:00 — unknown'
  | 'Blue side dragon by 10:00 — absence confirmed'
  | 'Red side dragon by 10:00 — absence confirmed';
export type ClockSeconds = number | null;
export type Champion = string;
export type Kind11 = 'pick' | 'ban';
export type Sequence = number;
export type Side1 = 'blue' | 'red';
export type Team = string;
export type Draft = ObservedDraftAction[];
export type DragonObservation = ('UNCONFIRMED' | 'CONFIRMED') | null;
export type FileLine = number;
export type MapNumber = number;
export type Phase = 'PREGAME' | 'IN_GAME' | 'FINISHED' | 'UNKNOWN';
export type PreviousMapDraft = ObservedDraftAction[];
export type Name4 = string | null;
export type ObservedMoney = number | null;
export type Side2 = ('blue' | 'red') | null;
export type Teams2 = ObservedTeam[];
export type Winner = string | null;
export type Generation = number;
export type OfficialPool = 'ABSTAIN_RULES_AND_UNIVERSE_UNVERIFIED';
export type Perspective1 = 'RETROSPECTIVE_OBSERVER';
export type SchemaVersion18 = '1.0';
export type SessionId1 = string;
export type SourceFileSha256 = string;
export type SourceRevision = string;
export type TeamVisibility = 'UNVERIFIED';
export type Version1 = number;
export type Command1 = 'seek' | 'reset';
export type ContextHash3 = string;
export type Cursor1 = number;
export type ExpectedVersion = number;
export type IdempotencyKey10 = string;
export type SchemaVersion19 = '1.0';
export type DeclaredSourceDelaySeconds = 300 | null;
export type Failure =
  | (
      | 'ACCESS_DENIED'
      | 'RATE_LIMITED'
      | 'TRANSPORT_UNAVAILABLE'
      | 'STATE_UNAVAILABLE'
      | 'INVALID_RESPONSE'
    )
  | null;
export type LastSuccessfulFetchAgeSeconds = number | null;
export type LastSuccessfulFetchAt = string | null;
export type Mode3 = ('LOOPFEED' | 'DELAYED_ANALYSIS') | null;
export type Revision3 = number;
export type SchemaVersion20 = '1.0';
export type SeriesId2 = string | null;
export type Finished = boolean;
export type GamesObserved = number;
export type Started = boolean;
export type Kills = number | null;
export type Name5 = string | null;
export type Score1 = number | null;
export type TeamId3 = string;
export type Teams3 = DelayedSeriesTeam[];
export type Status5 = 'disabled' | 'key_missing' | 'waiting' | 'ready' | 'stale' | 'unavailable';
export type Source = 'SYNTHETIC' | 'HISTORICAL';
export type Command2 = 'play' | 'pause' | 'speed_1' | 'speed_2' | 'earlier_cutoff' | 'later_cutoff';
export type Availability1 = 'VIRTUAL_FILE_ORDER';
export type Cursor2 = number;
export type Error = string | null;
export type Mode4 = 'REPLAY';
export type ObjectiveReview = boolean;
export type Perspective2 = 'FICTIONAL_OBSERVER' | 'RETROSPECTIVE_OBSERVER';
export type SessionId2 = string;
export type Source1 = 'SYNTHETIC' | 'HISTORICAL';
export type SourceFileSha2561 = string;
export type SourceRevision1 = string;
export type Speed = 1 | 2;
export type Status6 = 'PAUSED' | 'PLAYING' | 'EOF' | 'ERROR';
export type DefaultAsOf = string;
export type EarliestRelease = string | null;
export type EmbargoHours = 24;
export type LatestRelease = string | null;
export type ModelAdmission = 'MODEL_NOT_ADMITTED';
export type Patches = string[];
export type SchemaVersion21 = '1.0';
export type SourceMode1 = 'LOCAL_GRID_ARCHIVE' | 'SYNTHETIC_FIXTURE';
export type Synthetic3 = boolean;
export type EarliestRelease1 = string | null;
export type LatestRelease1 = string | null;
export type MapCount = number;
export type Name6 = string;
export type Patches1 = string[];
export type SeriesCount = number;
export type TeamId4 = string;
export type Teams4 = ScoutingTeamSummary[];
export type AsOf2 = string;
export type BlindPicks = number;
export type BlindRateAmongResolved = number | null;
export type BlindWilson95 = number[] | null;
export type CensoringBounds = number[] | null;
export type FlexAmbiguous = number;
export type ResolvedAtPick = number;
export type ResponsePicks = number;
export type TotalDraftPicks = number;
export type UnclassifiablePicks = number;
export type UnknownRole = number;
export type Axis1 = 'ROLE_POOL_BLIND' | 'OBJECTIVE_TRADEOFF' | 'RIVER_ENTRY_PROXY';
export type Caveat = string;
export type Cutoff7 = string;
export type Denominator2 = number;
export type EvidenceBasis3 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type FindingId1 = string;
export type SuggestedAssumption = string;
export type Summary2 = string;
export type Title1 = string;
export type Visibility1 = 'OBSERVER_OBJECTIVE' | 'TEAM_VISION_UNKNOWN';
export type DecisionFindings = ScoutingFindingCandidate[];
export type EffectiveReleaseCutoff = string;
export type EligibleSeriesCount = number;
export type EligibleTeamMaps = number;
export type EmbargoHours1 = 24;
export type ArchivalStatus = 'ACTIVE_ERA' | 'PRE_RESET_ARCHIVAL';
export type CutoffSeconds = 600;
export type EpisodeRef = string;
export type FirstDragon = 'YES' | 'NO' | 'UNKNOWN';
export type GameId1 = string;
export type GameNumber = number;
export type Patch = string | null;
export type ReleasedAt = string;
export type SeriesId3 = string;
export type Session = number;
export type Side3 = 'blue' | 'red';
export type SpatialObservedBins = number | null;
export type VoidGrub = 'YES' | 'NO' | 'UNKNOWN';
export type Episodes = ScoutingEpisodeRef[];
export type IncompleteDraftMaps = number;
export type InvalidOutcomeMaps = number;
export type MissingPatchMaps = number;
export type QuarantinedRolePicks = number;
export type SparseSupport = boolean;
export type UnknownFirstDragonMaps = number;
export type UnknownVoidGrubMaps = number;
export type UnresolvedRolePicks = number;
export type Warnings = string[];
export type Limitations3 = string[];
export type MatchedPatches = string[];
export type ModelAdmission1 = 'MODEL_NOT_ADMITTED';
export type CutoffSeconds1 = 600;
export type EvidenceBasis4 = 'OBSERVED_OBJECTIVE';
export type CensoringBounds1 = number[] | null;
export type KnownDenominator = number;
export type KnownRate = number | null;
export type No = number;
export type TotalDenominator = number;
export type Unknown = number;
export type Wilson95 = number[] | null;
export type Yes = number;
export type TeamMaps = number;
export type PatchFilter = string | null;
export type ActiveEraMaps = number;
export type ActiveResetPatch = string | null;
export type CrossesRegimeResetBoundary = boolean;
export type EffectiveFromPatch = string | null;
export type PreResetExcludedMaps = number;
export type PreResetMaps = number;
export type Warnings1 = ('CROSSES_REGIME_RESET_BOUNDARY' | 'PRE_RESET_ARCHIVAL')[];
export type EvidenceBasis5 = 'OBSERVED_OBJECTIVE';
export type QuarantinedPicks = number;
export type ResolvedPicks = number;
export type ResolvedPicks1 = number;
export type Role = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type ChampionName = string;
export type Count = number;
export type Share = number;
export type TopChampions = ChampionFrequency[];
export type Roles = RolePoolEntry[];
export type TopBansAgainst = ChampionFrequency[];
export type TopTeamBans = ChampionFrequency[];
export type TotalPicks = number;
export type UnresolvedPicks = number;
export type SchemaVersion22 = '1.0';
export type SourceMode2 = 'LOCAL_GRID_ARCHIVE' | 'SYNTHETIC_FIXTURE';
export type Caveat1 = string;
export type EvidenceBasis6 = 'OBSERVER_SPATIAL_PROXY';
export type BotRiver2PMedianSec = number | null;
export type BotRiver2PObserved = number;
export type MeanBot300360 = number | null;
export type MeanBot480540 = number | null;
export type MeanTop300360 = number | null;
export type MeanTop480540 = number | null;
export type ObservedMaps = number;
export type TeamMaps1 = number;
export type TopRiver2PMedianSec = number | null;
export type TopRiver2PObserved = number;
export type Visibility2 = 'TEAM_VISION_UNKNOWN';
export type Synthetic4 = boolean;
export type TeamId5 = string;
export type TeamName1 = string;
export type ActingTeamId4 = string | null;
export type ActingTeamName = string | null;
export type ActionKind = ('PICK' | 'BAN') | null;
export type AsOf3 = string;
export type BranchId6 = string;
export type ChampionId8 = string;
export type ChampionName1 = string;
export type Probability1 = number;
export type Rank = number;
export type RiotCatalogImageUrl = string | null;
export type Candidates = DraftRangeCandidate[];
export type ContextHash4 = string;
export type DraftId1 = string;
export type DraftVersion1 = number;
export type EffectiveReleaseCutoff1 = string;
export type EmbargoHours2 = 24;
export type AssignmentCount = number;
export type EntropyBits = number;
export type Basis2 = 'PLAYER_CHAMPION' | 'PLAYER' | 'CHAMPION' | 'UNKNOWN';
export type ChampionId9 = string;
export type ChampionName2 = string;
export type ResolvedRole = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
export type Status7 = 'RESOLVED' | 'FLEX_AMBIGUOUS' | 'UNKNOWN';
export type Picks2 = FlexPickMarginal[];
export type Side4 = 'BLUE' | 'RED' | 'UNKNOWN';
export type Status8 = 'RESOLVED' | 'FLEX_AMBIGUOUS' | 'UNKNOWN';
export type TeamId6 = string;
export type TeamName2 = string;
export type TopAssignmentProbability = number | null;
export type UnassignedMass = number;
export type FlexByTeam = TeamFlexAssignment[];
export type GameNo9 = number;
export type LegalPoolSize = number;
export type Limitations4 = string[];
export type Estimate1 = null;
export type Message1 = string;
export type ReasonCode = 'KR_GRID_03_AWAITING_SEALED_HOLDOUT';
export type ServingAdmission = 'MODEL_NOT_ADMITTED';
export type Status9 = 'ABSTAIN';
export type ModelId1 = 'M02_L2_cond';
export type ModelWeightsSha256 = string;
export type OtherCount = number;
export type OtherMass = number | null;
export type PatchId3 = string | null;
export type Phase1 = string | null;
export type PoolBasis2 = 'OFFICIAL_VERIFIED' | 'PATCH_POOL_MINUS_FEARLESS';
export type PoolBasisCaveats2 = string[];
export type ProbabilitySum = number | null;
export type RegimeAdmissionStatus = 'SAME_REGIME' | 'MODEL_NOT_ADMITTED_NEW_REGIME';
export type SchemaVersion23 = '1.0';
export type ServingAdmission1 = 'MODEL_NOT_ADMITTED';
export type ShadowStatus = 'OFFLINE_PROSPECTIVE_CANDIDATE_PENDING_G0_G8';
export type SourceMode3 = 'LOCAL_GRID_ARCHIVE' | 'SYNTHETIC_FIXTURE';
export type Status10 =
  'ACTIVE_TURN' | 'DRAFT_COMPLETE' | 'PRIORITY_UNRESOLVED' | 'EMPTY_LEGAL_POOL' | 'REGIME_WITHHELD';
export type Synthetic5 = boolean;
export type TopK = number;
export type Turn = number | null;
export type WorkspaceId13 = string;
export type ChangedPrerequisite = string | null;
export type Consequence = string;
export type EarliestGameMs2 = number;
export type EvidenceBasis7 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type Fallback2 = string;
export type LatestFeasibleStartMs = number;
export type ObjectiveName = string;
export type PlanId6 = string | null;
export type PlanVersion5 = number | null;
export type PreparationLeadTimeMs = number;
export type Detail = string;
export type EvidenceBasis8 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type EvidenceIds10 = string[];
export type Label9 = string;
export type ObservedAtSeconds = number | null;
export type PrerequisiteId = string;
export type ReasonCode1 = string | null;
export type RequiredForWindow = boolean;
export type Satisfied = boolean;
export type Status11 = 'SATISFIED' | 'UNMET' | 'UNKNOWN';
export type VisibilityBasis = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type Prerequisites3 = MonitorPrerequisite[];
export type ReadyDeadlineMs = number;
export type RecommendationLifecycle = 'ACTIVE' | 'REVOKED' | 'SUPERSEDED' | 'EXPIRED';
export type Status12 = 'NOT_STARTED' | 'OPEN' | 'CLOSED' | 'INVALIDATED' | 'UNKNOWN';
export type StatusReason1 = string;
export type VisibilityBasis1 = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type WindowId1 = string;
export type AsOfSeconds = number;
export type AvailabilityBasis1 = string;
export type BranchId7 = string;
export type ContextHash5 = string;
export type DetailStepSeconds = 2;
export type GameNo10 = number;
export type IncludeCorrection = boolean;
export type Limitations5 = string[];
export type Estimate2 = null;
export type Message2 = string;
export type ReasonCode2 = 'M08_MODEL_NOT_ADMITTED';
export type ServingAdmission2 = 'MODEL_NOT_ADMITTED';
export type Status13 = 'ABSTAIN';
export type MapId3 = string;
export type AlternativeId2 = string;
export type EvidenceBasis9 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type EvidenceIds11 = string[];
export type Label10 = string;
export type ProposedFallback = string;
export type ProposedObjectiveFocus = string;
export type ProposedPrerequisiteThreshold = string;
export type Rationale = string;
export type AdaptationAlternatives = AdaptationAlternative[];
export type AvailabilityBasis2 = string;
export type ChangedPrerequisite1 = string;
export type Consequence1 = string;
export type EvidenceBasis10 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type Fallback3 = string;
export type GameClockSeconds = number;
export type ArrivedAtSeconds = number;
export type CorrectedPrerequisiteStatus = 'SATISFIED' | 'UNMET' | 'UNKNOWN';
export type CorrectionId = string;
export type ImpactSummary = string;
export type ReasonCode3 = string;
export type RevertedEventId = string;
export type SourceCursor = number;
export type ViewKind = 'CORRECTED_RECONSTRUCTION';
export type LatestFeasibleStartMs1 = number;
export type MarkId2 = string;
export type ChangedPrerequisite2 = string;
export type EvidenceBasis11 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type EvidenceIds12 = string[];
export type GameClockSeconds1 = number;
export type PrerequisiteStatus = 'SATISFIED' | 'UNMET' | 'UNKNOWN';
export type SourceCursor1 = number;
export type Summary3 = string;
export type ViewKind1 = 'AS_KNOWN_THEN';
export type VisibilityBasis2 = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type WindowStatus = 'NOT_STARTED' | 'OPEN' | 'CLOSED' | 'INVALIDATED' | 'UNKNOWN';
export type PlanId7 = string | null;
export type PlanVersion6 = number | null;
export type SourceCursor2 = number;
export type VisibilityBasis3 = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type Marks = MonitorEpisodeMark[];
export type MaxSeconds = number;
export type OverviewStepSeconds = 10;
export type AlliedPitCount = number | null;
export type AlliedRiverCount = number | null;
export type ControlWardsPurchased = number;
export type DrakeAlive = boolean | null;
export type DrakeRespawnSeconds = number | null;
export type EnemyRiverCount = number | null;
export type EvidenceBasis12 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type Reason3 = string | null;
export type Seconds = number;
export type UltimateCastsObserved = number;
export type VisibilityBasis4 = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type VoidGrubsAllied = number | null;
export type VoidGrubsEnemy = number | null;
export type WindowStatus1 = 'NOT_STARTED' | 'OPEN' | 'CLOSED' | 'INVALIDATED' | 'UNKNOWN';
export type OverviewTimeline = MonitorOverviewBin[];
export type RecommendedDetailEndSeconds = number;
export type RecommendedDetailStartSeconds = number;
export type RedactedObserverFields = string[];
export type SchemaVersion24 = '1.0';
export type ScrimAdmissionStatus = 'SCRIM_FEED_NOT_PROVISIONED';
export type SourceMode4 = 'SYNTHETIC_FIXTURE' | 'LOCAL_GRID_ARCHIVE';
export type Synthetic6 = boolean;
export type WorkspaceId14 = string;
export type ContextHash6 = string;
export type EndSeconds = number;
export type EvidenceBasis13 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type FrameCount = number;
export type EvidenceBasis14 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type Alive = boolean | null;
export type NpcId = string;
export type RedactionStatus = 'OBSERVER_ONLY_REDACTED' | null;
export type RespawnSeconds = number | null;
export type X = number | null;
export type Y = number | null;
export type Npcs = MonitorDetailNpc[];
export type PitProximity = string | null;
export type PlayerLabel = string;
export type RedactionStatus1 = 'OBSERVER_ONLY_REDACTED' | null;
export type Role1 = string | null;
export type Sector = string | null;
export type TeamSide = 'ALLY' | 'ENEMY';
export type VisionScore = number | null;
export type X1 = number | null;
export type Y1 = number | null;
export type Players = MonitorDetailPlayer[];
export type Reason4 = string | null;
export type Seconds1 = number;
export type VisibilityBasis5 = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type Frames = MonitorDetailFrame[];
export type GameNo11 = number;
export type MapId4 = string;
export type MaxSpanSeconds = 120;
export type RedactedObserverFields1 = string[];
export type SchemaVersion25 = '1.0';
export type SourceMode5 = 'SYNTHETIC_FIXTURE' | 'LOCAL_GRID_ARCHIVE';
export type StartSeconds = number;
export type StepSeconds = 2;
export type Synthetic7 = boolean;
export type VisibilityBasis6 = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type WorkspaceId15 = string;
export type Token = string;
export type AllowedOperations = string[];
export type AuthMode = 'LOCAL_LOOPBACK' | 'SHARED_STAFF';
export type Authenticated = boolean;
export type ActorId1 = string;
export type DisplayName = string;
export type Role2 = 'COACH' | 'ANALYST' | 'VIEWER';
export type TeamId7 = string | null;
export type SchemaVersion26 = '1.0';
export type AsOfSeconds1 = number | null;
export type ExpectedStateVersion9 = number;
export type Focus = 'AUTO' | 'DRAFT_BRANCH' | 'TIMING_WINDOW' | 'SCOUTING' | 'REVIEW_ADAPTATION';
export type IncludeCorrection1 = boolean;
export type Question = string;
export type SchemaVersion27 = '1.0';
export type AbstainReasonCodes = string[];
export type ActionBasis2 = 'PLAN_DERIVED' | 'DETERMINISTIC_RULE' | 'NONE';
export type AnswerId = string;
export type BranchId8 = string;
export type AsOf4 = string;
export type CitationId = string;
export type EvidenceBasis15 =
  'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY' | 'MODEL_ESTIMATE' | 'PLAN_FACT';
export type EvidenceId1 = string;
export type PoolBasis3 = ('OFFICIAL_VERIFIED' | 'PATCH_POOL_MINUS_FEARLESS') | null;
export type SourceModule = 'DRAFT_RANGE' | 'SCOUTING' | 'PLAN_MONITOR' | 'ASSESSMENT' | 'WORKSPACE';
export type Summary4 = string;
export type VisibilityBasis7 = string;
export type Citations = AgentCitation[];
export type CoachAuthorityNotice = string;
export type EvidenceIds13 = string[];
export type GameNo12 = number;
export type GenerationId1 = string;
export type Intent =
  | 'DRAFT_BRANCH'
  | 'TIMING_WINDOW'
  | 'SCOUTING'
  | 'REVIEW_ADAPTATION'
  | 'UNSUPPORTED_FORECAST'
  | 'UNSUPPORTED_ACTION'
  | 'PROMPT_INJECTION';
export type Limitations6 = string[];
export type PoolBasis4 = 'OFFICIAL_VERIFIED' | 'PATCH_POOL_MINUS_FEARLESS';
export type PoolBasisCaveats3 = string[];
export type Question1 = string;
export type SchemaVersion28 = '1.0';
export type Alternative = string;
export type AvailableOption = string;
export type ConditionOrDeadline = string;
export type PlanImpact = string;
export type UnknownsAndLimitations = string;
export type WhatChanged = string;
export type ServingAdmission3 = 'MODEL_NOT_ADMITTED';
export type Stage1 = 'DRAFT' | 'PLAN' | 'REPLAY' | 'REVIEW' | 'COMPLETE';
export type StateVersion1 = number;
export type Status14 =
  'ANSWERED' | 'ABSTAIN_UNSUPPORTED' | 'ABSTAIN_STALE_CONTEXT' | 'ABSTAIN_MISSING_EVIDENCE';
export type Summary5 = string;
export type FallbackUsed = boolean;
export type LanguageMode =
  'DETERMINISTIC_TEMPLATE' | 'REPHRASED_VERIFIED' | 'DETERMINISTIC_FALLBACK';
export type Passed = boolean;
export type RejectionReasons = string[];
export type VerifiedNumbers = string[];
export type WorkspaceId16 = string;
export type AlertId = string;
export type Code =
  | 'RATE_LIMITED_429'
  | 'AUTH_EXPIRED_401'
  | 'NETWORK_DROP'
  | 'STALE_STATE'
  | 'QUARANTINED_INPUT'
  | 'UNKNOWN_TOURNAMENT_PATCH'
  | 'LATE_DATA_DRAGON_RELEASE'
  | 'GATE_REJECTED'
  | 'MAJOR_REGIME_RESET_OPENED';
export type CreatedAtUtc = string;
export type Message3 = string;
export type Resolved = boolean;
export type Severity = 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL';
export type SourceName = string;
export type ActiveAlerts = OpsAlert[];
export type AppliesAsDefaultFloor = boolean;
export type DdragonBuild = string | null;
export type DetectedAtUtc = string;
export type EraId = string;
export type Notes = string;
export type RegimeClass = 'MINOR_BALANCE' | 'MID_SEASON_SHIFT' | 'MAJOR_REGIME_RESET';
export type ResetPatch = string;
export type Status15 = 'ACTIVE' | 'ARCHIVED' | 'RECORDED';
export type AdmittedCount = number;
export type Cursor3 = string | null;
export type DuplicateSkippedCount = number;
export type EntitlementStatus = string;
export type FeedKind =
  'GRID_CENTRAL_DATA' | 'GRID_SERIES_STATE' | 'RIOT_DATA_DRAGON' | 'SYNTHETIC_FEED';
export type FreshnessAgeSeconds = number | null;
export type LastErrorCode = string | null;
export type LastPollAtUtc = string | null;
export type LastSuccessAtUtc = string | null;
export type QuarantinedCount = number;
export type SourceName1 = string;
export type Status16 = 'HEALTHY' | 'DEGRADED' | 'STALE' | 'UNCONFIGURED' | 'AUTH_BLOCKED';
export type Feeds = OpsFeedStatus[];
export type FileDownloadEntitlementStatus =
  'HTTP_403_UNPROVISIONED' | 'SYNTHETIC_LOCAL' | 'PROVISIONED';
export type GeneratedAtUtc = string;
export type M08ServingAdmission = 'M08_MODEL_NOT_ADMITTED';
export type Mode5 = 'SYNTHETIC' | 'CONFIGURED' | 'UNCONFIGURED';
export type AsOfCutoffUtc = string;
export type DatasetVersion1 = string;
export type FeatureVersion = string;
export type FrozenParameters = boolean;
export type Detail1 = string;
export type GateId = 'G0' | 'G1' | 'G2' | 'G3' | 'G4' | 'G5' | 'G6' | 'G7' | 'G8';
export type Name7 = string;
export type Passed1 = boolean;
export type GateResults = ModelGateCheck[];
export type IndependentReviewCompleted = boolean;
export type ModelId2 = string;
export type PatchDomain = string;
export type PrequentialLastRefreshUtc = string | null;
export type PrequentialUpdatesCount = number;
export type PromotedAtUtc = string | null;
export type RegisteredAtUtc = string;
export type RetiredAtUtc = string | null;
export type Status17 = 'PROPOSED' | 'EXPERIMENTAL' | 'VALIDATED_FOR_SPECIFIC_USE' | 'RETIRED';
export type TargetDomain = string;
export type Version2 = string;
export type WeightsSha256 = string;
export type Models = ModelRegistryEntry[];
export type Notes1 = string[];
export type BoundSeriesCount = number;
export type CurrentVerifiedPatch = string | null;
export type LastCheckedAtUtc = string | null;
export type LateDdragonReleaseCount = number;
export type LatestDdragonBuild = string | null;
export type PendingHotfixCount = number;
export type PendingSeriesCount = number;
export type UnknownTournamentPatchCount = number;
export type SchemaVersion29 = '1.0';
export type ScrimAdmissionStatus1 = 'SCRIM_FEED_NOT_PROVISIONED';
export type ServingAdmissionSummary = 'MODEL_NOT_ADMITTED' | 'PARTIALLY_ADMITTED';
export type Status18 = 'HEALTHY' | 'DEGRADED' | 'UNCONFIGURED';
export type Unattended24HSoakStatus = 'PENDING_DEPLOYMENT';
export type Configured = boolean;
export type DefaultFloorPolicy = 'LATEST_MAJOR_REGIME_RESET';
export type DefaultFromPatch = string | null;
export type PreResetStatus = 'PRE_RESET_ARCHIVAL';
export type Regimes = PatchRegimeRecord[];
export type SchemaVersion30 = '1.0';
export type ServingAdmission4 = 'MODEL_NOT_ADMITTED';
export type ActiveVersion = string | null;
export type CandidateVersion = string;
export type DecidedAtUtc = string;
export type Decision = 'ADMITTED' | 'BLOCKED' | 'ROLLED_BACK';
export type DecisionId = string;
export type DiagnosticArtifactId = string;
export type FailedGates = string[];
export type FallbackMode = 'PRIOR_ADMITTED_VERSION' | 'DESCRIPTIVE_PLAN_ONLY';
export type GateResults1 = ModelGateCheck[];
export type ModelId3 = string;
export type Reason5 = string;
export type ResultingStatus =
  'PROPOSED' | 'EXPERIMENTAL' | 'VALIDATED_FOR_SPECIFIC_USE' | 'RETIRED';
export type ServingAdmission5 = 'ADMITTED_FOR_DOMAIN' | 'MODEL_NOT_ADMITTED';
export type PromotionDecisions = ModelPromotionDecision[];
export type RegistryModels = ModelRegistryEntry[];
export type RegistryStatus = 'CONFIGURED' | 'UNCONFIGURED';
export type BaselineComparison = string;
export type CalibrationSummary = string;
export type CoverageSummary = string;
export type DatasetScope = string;
export type FeatureSummary = string;
export type GateId1 = 'G0' | 'G1' | 'G2' | 'G3' | 'G4' | 'G5' | 'G6' | 'G7' | 'G8';
export type Name8 = string;
export type Status19 = 'OPEN' | 'PASS_OFFLINE' | 'FAIL_OFFLINE' | 'NOT_REPORTED';
export type GateResults2 = ResearchGate[];
export type LifecycleStatus =
  'PROPOSED' | 'EXPERIMENTAL' | 'VALIDATED_FOR_SPECIFIC_USE' | 'RETIRED';
export type Limitations7 = string[];
export type ModelId4 = string;
export type ProtocolId = string;
export type RejectionReason = string | null;
export type RunId = string;
export type ServingAdmission6 =
  'MODEL_NOT_ADMITTED' | 'M08_MODEL_NOT_ADMITTED' | 'ADMITTED_FOR_DOMAIN';
export type SourceAuditDoc = string;
export type SplitDescription = string;
export type Runs = ResearchRun[];
export type SchemaVersion31 = '1.0';
export type AsOfSeconds2 = number | null;
export type Format = 'MARKDOWN' | 'PRINT_HTML';
export type IncludeCorrection2 = boolean;
export type IncludeMonitor = boolean;
export type IncludeObserverOnlyTelemetry = boolean;
export type IncludeRawPayload = boolean;
export type PerspectiveKind = 'TEAM' | 'OBSERVER';
export type SchemaVersion32 = '1.0';
export type Scope2 = 'PLAN' | 'DECISION_REVIEW' | 'FULL_BRIEF';
export type Content = string;
export type ContextHash7 = string;
export type ExportId = string;
export type Format1 = 'MARKDOWN' | 'PRINT_HTML';
export type SchemaVersion33 = '1.0';

export interface CreateWorkspaceRequest {
  fixture_id?: FixtureId;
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
export interface NextMapRequest {
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion1;
  idempotency_key: IdempotencyKey2;
  reserve_pick?: ReservePick;
  schema_version: SchemaVersion2;
  workspace_id: WorkspaceId1;
}
export interface AssessPlanRequest {
  attached_scouting_findings?: AttachedScoutingFindings;
  branch_id?: BranchId;
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion2;
  idempotency_key: IdempotencyKey3;
  intent?: CoachIntent | null;
  operation: Operation;
  schema_version: SchemaVersion3;
  scouting_finding?: AttachedScoutingFinding | null;
  workspace_id: WorkspaceId2;
}
export interface AttachedScoutingFinding {
  as_of: AsOf;
  attached_at?: AttachedAt;
  axis: Axis;
  cutoff: Cutoff;
  decision_effect: DecisionEffect;
  denominator: Denominator;
  evidence_basis: EvidenceBasis;
  finding_id: FindingId;
  source_mode: SourceMode;
  summary: Summary;
  target_assumption: TargetAssumption;
  team_id: TeamId;
  team_name: TeamName;
  visibility: Visibility;
}
export interface CoachIntent {
  fallback: Fallback;
  flexible_pick: FlexiblePick;
  objective: Objective;
  pick_order: PickOrder;
  priority: Priority;
  required_pick: RequiredPick;
  win_condition: WinCondition;
  window: Window;
}
export interface ReviewAdaptRequest {
  alternative_id: AlternativeId;
  coach_note?: CoachNote;
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion3;
  idempotency_key: IdempotencyKey4;
  mark_id: MarkId;
  schema_version: SchemaVersion4;
  workspace_id: WorkspaceId3;
}
export interface DraftActionRequest {
  action: DraftActionInput;
  context_ref: ContextReference;
  expected_draft_version: ExpectedDraftVersion;
  expected_state_version: ExpectedStateVersion4;
  idempotency_key: IdempotencyKey5;
  schema_version: SchemaVersion5;
  workspace_id: WorkspaceId4;
}
export interface DraftActionInput {
  acting_team_id: ActingTeamId;
  champion_id: ChampionId;
  kind: Kind;
}
export interface DraftLockRequest {
  context_ref: ContextReference;
  expected_draft_version: ExpectedDraftVersion1;
  expected_state_version: ExpectedStateVersion5;
  idempotency_key: IdempotencyKey6;
  schema_version: SchemaVersion6;
  workspace_id: WorkspaceId5;
}
export interface ActivatePlanRequest {
  context_ref: ContextReference;
  expected_plan_version: ExpectedPlanVersion;
  expected_state_version: ExpectedStateVersion6;
  idempotency_key: IdempotencyKey7;
  originating_context_hash: OriginatingContextHash;
  schema_version: SchemaVersion7;
  selected_revision: SelectedRevision;
  workspace_id: WorkspaceId6;
}
export interface ReplayCommandRequest {
  command: Command;
  context_ref: ContextReference;
  cursor_game_ms?: CursorGameMs;
  expected_state_version: ExpectedStateVersion7;
  idempotency_key: IdempotencyKey8;
  schema_version: SchemaVersion8;
  workspace_id: WorkspaceId7;
}
export interface CoachResponseRequest {
  context_ref: ContextReference;
  expected_response_id?: ExpectedResponseId;
  expected_state_version: ExpectedStateVersion8;
  idempotency_key: IdempotencyKey9;
  response: Response;
  schema_version: SchemaVersion9;
  workspace_id: WorkspaceId8;
}
export interface WorkspaceSnapshot {
  active_series_plan?: PlanRevision | null;
  assessment?: AssessmentView | null;
  attached_scouting_findings?: AttachedScoutingFindings2;
  carried_adaptation?: ReviewAdaptationView | null;
  context: DecisionContext;
  context_ref: ContextReference;
  draft: DraftView;
  later_map_meta?: LaterMapMeta | null;
  model_result: ModelResultView;
  notice: Notice;
  plan: PlanView | null;
  recommendations: Recommendations;
  replay: ReplayView | null;
  review: ReviewView | null;
  review_adaptation?: ReviewAdaptationView | null;
  revision_comparison?: RevisionComparison | null;
  ruleset: RulesetView;
  schema_version: SchemaVersion15;
  series: SeriesView;
  series_projection?: SeriesProjection | null;
  stage: Stage;
  synthetic: Synthetic1;
  timing_window: ReplayWindow | null;
  workspace_id: WorkspaceId12;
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
  plan_id: PlanId;
  plan_version: PlanVersion;
  scenario_options: ScenarioOptions;
  schema_version: SchemaVersion10;
  series_intent: SeriesIntent;
  timing_window_ids: TimingWindowIds;
  workspace_id: WorkspaceId9;
}
export interface ActivationRecord {
  activated_at: ActivatedAt;
  actor_id: ActorId;
  context_hash: ContextHash1;
}
export interface AssessmentView {
  attached_scouting_findings?: AttachedScoutingFindings1;
  author_kind: AuthorKind1;
  branches: Branches;
  cutoff: Cutoff1;
  game_no: GameNo;
  intent: CoachIntent;
  limitations: Limitations;
  manual_draft?: ManualDraft;
  patch: PatchDependency;
  patch_id: PatchId;
  pool_basis?: PoolBasis;
  pool_basis_caveats?: PoolBasisCaveats;
  ruleset_id: RulesetId;
  selected_branch_id: SelectedBranchId;
  side: Side;
  tendency: OpponentTendency;
}
export interface AssessedBranch {
  actions: Actions;
  assumption: Assumption;
  branch_id: BranchId2;
  evidence_ids: EvidenceIds1;
  label: Label;
  next_pool: NextPool;
  patch_effect: PatchEffect;
  pick_id: PickId;
}
export interface AssessedDraftAction {
  acting_team_id: ActingTeamId1;
  champion_id: ChampionId1;
  kind: Kind1;
}
export interface PatchDependency {
  available_at: AvailableAt;
  champion_id: ChampionId2;
  change: Change;
  current_ready_ms: CurrentReadyMs;
  from_patch: FromPatch;
  previous_ready_ms: PreviousReadyMs;
  source_id: SourceId;
  to_patch: ToPatch;
}
export interface OpponentTendency {
  cutoff: Cutoff2;
  denominator: Denominator1;
  filters: Filters;
  finding: Finding;
  game_ids: GameIds;
  games: Games;
  numerator: Numerator;
  source_id: SourceId1;
}
export interface ScoutGame {
  available_at: AvailableAt1;
  game_id: GameId;
  opening_bans: OpeningBans;
}
export interface ReviewAdaptationView {
  activated_at?: ActivatedAt1;
  activated_by_actor_id?: ActivatedByActorId;
  adaptation_id: AdaptationId;
  alternative_id: AlternativeId1;
  alternative_label: AlternativeLabel;
  alternative_rationale: AlternativeRationale;
  coach_note?: CoachNote1;
  evidence_ids: EvidenceIds2;
  mark_game_clock_seconds: MarkGameClockSeconds;
  mark_id: MarkId1;
  plan_diff: PlanDiff;
  plan_id: PlanId1;
  prior_plan_version: PriorPlanVersion;
  proposed_by_actor_id: ProposedByActorId;
  proposed_plan_version: ProposedPlanVersion;
  source_game_no: SourceGameNo;
  source_map_id: SourceMapId;
  status: Status;
  target_game_no: TargetGameNo;
}
export interface PlanDiffEntry {
  after: After;
  before: Before;
  evidence_basis: EvidenceBasis1;
  evidence_ids: EvidenceIds3;
  field: Field;
  label: Label1;
  reason: Reason;
}
export interface DecisionContext {
  as_of: AsOf1;
  availability_basis: AvailabilityBasis;
  branch_id: BranchId3;
  context_missing_reasons: ContextMissingReasons;
  cursor_game_ms: CursorGameMs1;
  dataset_version: DatasetVersion;
  feature_set_version: FeatureSetVersion;
  game_no: GameNo1;
  generation_id: GenerationId;
  history_cutoff: HistoryCutoff;
  map_id: MapId;
  mode: Mode;
  model_bundle_version: ModelBundleVersion;
  opponent_belief_version: OpponentBeliefVersion;
  patch_id: PatchId1;
  perspective: Perspective;
  plan_id: PlanId2;
  plan_version: PlanVersion1;
  policy_id: PolicyId;
  policy_version: PolicyVersion;
  replay_session_id: ReplaySessionId;
  ruleset_id: RulesetId1;
  schema_version: SchemaVersion11;
  series_context_id: SeriesContextId;
  series_context_version: SeriesContextVersion;
  series_id: SeriesId;
  snapshot_hash: SnapshotHash;
  state_id: StateId;
  state_version: StateVersion;
  visibility_scope: VisibilityScope;
  workspace_id: WorkspaceId10;
}
export interface ContextMissingReasons {
  [k: string]: string;
}
export interface Perspective {
  kind: Kind2;
  team_id: TeamId1;
}
export interface DraftView {
  actions: Actions1;
  bans: Bans;
  complete: Complete;
  draft_id: DraftId;
  draft_version: DraftVersion;
  locked: Locked;
  next_action: DraftNextAction | null;
  picks: Picks;
  pool: Pool;
  selection?: MapSelection | null;
}
export interface DraftActionView {
  acting_team_id: ActingTeamId2;
  action_id: ActionId;
  champion_id: ChampionId3;
  kind: Kind3;
}
export interface DraftNextAction {
  acting_team_id: ActingTeamId3;
  kind: Kind4;
}
export interface Picks {
  [k: string]: string[];
}
export interface ChampionView {
  available: Available;
  champion_id: ChampionId4;
  name: Name;
  reasons: Reasons;
}
export interface MapSelection {
  basis: Basis;
  blue_team_id: BlueTeamId;
  first_pick_team_id: FirstPickTeamId;
  missing_reason: MissingReason;
  red_team_id: RedTeamId;
  second_pick_team_id: SecondPickTeamId;
  selection_right_team_id: SelectionRightTeamId;
  side_missing_reason?: SideMissingReason;
  source_id: SourceId2;
}
export interface LaterMapMeta {
  champion_id: ChampionId5;
  cohorts: Cohorts;
  cutoff: Cutoff3;
  max_games: MaxGames;
  patch_id: PatchId2;
  ruleset_id: RulesetId2;
  source_id: SourceId3;
}
export interface MapCohort {
  available_games: AvailableGames;
  eligible_games: EligibleGames;
  game_ids: GameIds1;
  game_no: GameNo2;
  picked_games: PickedGames;
  reached_games: ReachedGames;
  score_before: ScoreBefore;
}
export interface ModelResultView {
  assumptions: Assumptions1;
  context?: DecisionContext | null;
  context_ref?: ContextReference | null;
  estimate: Estimate;
  estimate_kind: EstimateKind;
  evidence_basis?: EvidenceBasis2;
  evidence_class: EvidenceClass;
  evidence_ids: EvidenceIds4;
  message: Message;
  model_id: ModelId;
  model_version: ModelVersion;
  reason_codes: ReasonCodes;
  request_id: RequestId;
  result_id: ResultId;
  schema_version: SchemaVersion12;
  status: Status1;
  support: Support;
  synthetic: Synthetic;
  target: Target;
  target_definition_id: TargetDefinitionId;
  uncertainty: Uncertainty | null;
  validity: Validity;
}
export interface ProbabilityEstimate {
  kind: Kind5;
  value: Value;
}
export interface CategoricalEstimate {
  kind: Kind6;
  truncated_mass: TruncatedMass;
  values: Values;
}
export interface CategoryProbability {
  label: Label2;
  probability: Probability;
}
export interface TimeQuantileEstimate {
  kind: Kind7;
  quantile: Quantile;
  reference_event: ReferenceEvent;
  unit: Unit;
  value: Value1;
}
export interface DescriptiveEstimate {
  kind: Kind8;
  unit: Unit1;
  value: Value2;
}
export interface Support {
  coverage: Coverage;
  cutoff: Cutoff4;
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
  limitations: Limitations1;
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
  assumptions: Assumptions2;
  author_kind: AuthorKind2;
  branch_id: BranchId4;
  change_reason: ChangeReason1;
  constraints: Constraints1;
  evidence_ids: EvidenceIds5;
  lifecycle: Lifecycle1;
  map_objectives: MapObjectives1;
  originating_context_ref: ContextReference;
  parent_version: ParentVersion1;
  plan_id: PlanId3;
  plan_version: PlanVersion2;
  scenario_options: ScenarioOptions1;
  schema_version: SchemaVersion13;
  series_intent: SeriesIntent1;
  timing_window_ids: TimingWindowIds1;
  title: Title;
  workspace_id: WorkspaceId11;
}
export interface RecommendationView {
  action_basis: ActionBasis;
  action_text: ActionText;
  coach_response: CoachResponse;
  context_ref: ContextReference;
  earliest_game_ms: EarliestGameMs;
  execution_status: ExecutionStatus;
  goal: Goal;
  kind: Kind9;
  latest_game_ms: LatestGameMs;
  latest_response_id?: LatestResponseId;
  lifecycle: Lifecycle2;
  opportunity_id?: OpportunityId;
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
  evidence_ids: EvidenceIds7;
  goal: Goal1;
  kind: Kind10;
  lifecycle: Lifecycle3;
  limitations: Limitations2;
  model_result_ids: ModelResultIds1;
  plan_id: PlanId4;
  plan_version: PlanVersion3;
  prerequisites: Prerequisites1;
  recommendation_id: RecommendationId1;
  revision: Revision;
  schema_version: SchemaVersion14;
  supersedes_id: SupersedesId;
  timing_window_ids: TimingWindowIds2;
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
  evidence_ids: EvidenceIds6;
  label: Label3;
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
  outcome_preview?: OutcomePreview | null;
  revealed_events: RevealedEvents;
  session_id: SessionId;
}
export interface ReplayCheckpoint {
  game_ms: GameMs;
  label: Label4;
}
export interface ReplayFacts {
  mid_priority: ObservedBoolean;
  objective_spawned: ObservedBoolean;
  river_vision: ObservedBoolean;
}
export interface ObservedBoolean {
  missing_reason: MissingReason1;
  value: Value3;
}
export interface OutcomePreview {
  available_game_ms: AvailableGameMs;
  current_scores: CurrentScores;
  event_id: EventId;
  game_no: GameNo3;
  projected_scores: ProjectedScores;
  winner_team_id: WinnerTeamId;
}
export interface CurrentScores {
  /**
   * This interface was referenced by `CurrentScores`'s JSON-Schema definition
   * via the `patternProperty` "^[A-Za-z0-9][A-Za-z0-9._:-]*$".
   */
  [k: string]: number;
}
export interface ProjectedScores {
  /**
   * This interface was referenced by `ProjectedScores`'s JSON-Schema definition
   * via the `patternProperty` "^[A-Za-z0-9][A-Za-z0-9._:-]*$".
   */
  [k: string]: number;
}
export interface RevealedEventView {
  available_game_ms: AvailableGameMs1;
  event_id: EventId1;
  game_ms: GameMs1;
  label: Label5;
}
export interface ReviewView {
  accepted_options: AcceptedOptions;
  game_no: GameNo4;
  lessons: Lessons;
  map_id: MapId1;
  next_pool?: NextPool1;
  observed_executions: ObservedExecutions;
  summary: Summary1;
  winner_team_id: WinnerTeamId1;
}
export interface RevisionComparison {
  changes: Changes;
  game_no: GameNo5;
  next_pool: NextPool2;
  previous_branch_id: PreviousBranchId;
  previous_intent: CoachIntent;
  previous_pick: PreviousPick;
  prior_plan_version: PriorPlanVersion1;
  proposed_intent: CoachIntent;
  selected_pick?: SelectedPick;
  spent_evidence_ids?: SpentEvidenceIds;
}
export interface RevisionChange {
  after: After1;
  basis: Basis1;
  before: Before1;
  evidence_ids: EvidenceIds8;
  field: Field1;
  reason: Reason1;
}
export interface RulesetView {
  history_ban_restriction: HistoryBanRestriction;
  history_pick_restriction: HistoryPickRestriction;
  label: Label6;
  provenance: Provenance;
  ruleset_id: RulesetId3;
}
export interface SeriesView {
  completed_maps: CompletedMaps;
  fixture_id?: FixtureId1;
  game_no: GameNo7;
  label: Label7;
  max_games?: MaxGames1;
  reachable_games?: ReachableGames;
  series_id: SeriesId1;
  teams: Teams;
  wins_required: WinsRequired;
}
export interface CompletedMapView {
  bans: Bans1;
  confirmed_at: ConfirmedAt;
  game_no: GameNo6;
  map_id: MapId2;
  picks: Picks1;
  selection?: MapSelection | null;
  winner_team_id: WinnerTeamId2;
}
export interface Picks1 {
  [k: string]: string[];
}
export interface TeamView {
  name: Name1;
  score: Score;
  team_id: TeamId2;
}
export interface SeriesProjection {
  branches: Branches1;
  confirmed_score: ConfirmedScore;
  cutoff?: Cutoff5;
  fallback_pick_id: FallbackPickId;
  max_games: MaxGames2;
  pool_basis?: PoolBasis1;
  pool_basis_caveats?: PoolBasisCaveats1;
  role_feasibility: RoleFeasibility;
  ruleset_id?: RulesetId4;
  series_context_version: SeriesContextVersion1;
  start_game_no: StartGameNo;
  team_ids: TeamIds;
  wins_required: WinsRequired1;
}
export interface SeriesBranch {
  assumption: Assumption1;
  branch_id: BranchId5;
  games: Games1;
}
export interface ProjectedGame {
  assumed_winner_team_id: AssumedWinnerTeamId;
  available_by_team: AvailableByTeam;
  fallback_status: FallbackStatus;
  game_no: GameNo8;
  picks_by_team: PicksByTeam;
  reachable_scores: ReachableScores;
  score_after: ScoreAfter;
  score_before: ScoreBefore1;
  selection?: MapSelection | null;
}
export interface AvailableByTeam {
  [k: string]: string[];
}
export interface PicksByTeam {
  [k: string]: string[];
}
export interface ReplayWindow {
  clock_basis: ClockBasis1;
  closing_conditions: ClosingConditions;
  earliest_game_ms: EarliestGameMs1;
  evidence_ids: EvidenceIds9;
  expiry_condition: ExpiryCondition;
  fallback: Fallback1;
  goal: Goal2;
  latest_game_ms: LatestGameMs1;
  latest_start_game_ms?: LatestStartGameMs;
  missing_reasons: MissingReasons1;
  next_check: NextCheck;
  opening_conditions: OpeningConditions;
  origin_context_ref: ContextReference;
  plan_id: PlanId5;
  plan_version: PlanVersion4;
  preparation_lead_time: PreparationLeadTime;
  prerequisites: Prerequisites2;
  schema_version: SchemaVersion16;
  status: Status2;
  status_reason?: StatusReason;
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
  fixture_id: FixtureId2;
  label: Label8;
  schema_version: SchemaVersion17;
  synthetic: Synthetic2;
  teams: Teams1;
}
export interface FixtureChampion {
  champion_id: ChampionId6;
  name: Name2;
}
export interface CatalogView {
  champions: Champions1;
  checked_at: CheckedAt;
  locale: Locale;
  scope: Scope;
  status: Status3;
  version: Version;
}
export interface CatalogChampion {
  id: Id;
  image_url: ImageUrl;
  key: Key;
  name: Name3;
}
export interface PatchLookup {
  context: PatchQuery;
  evidence?: PatchEvidence | null;
  fictional_plan_case?: FictionalPlanCase | null;
  reason?: Reason2;
  status: Status4;
}
export interface PatchQuery {
  cutoff: Cutoff6;
  mode: Mode1;
  notes_revision?: NotesRevision;
  official_label: OfficialLabel;
  scope: Scope1;
  source_build: SourceBuild;
  stage_id?: StageId;
  tournament_id?: TournamentId;
}
export interface PatchEvidence {
  after: SpellSnapshot;
  available_at: AvailableAt2;
  before: SpellSnapshot;
  champion_id: ChampionId7;
  champion_key: ChampionKey;
  evidence_id: EvidenceId;
  mode: Mode2;
  notes: PatchNotes;
  official_label: OfficialLabel1;
  spell_id: SpellId;
  stage_id: StageId1;
  tournament_id: TournamentId1;
}
export interface SpellSnapshot {
  build: Build;
  cooldown_seconds_by_rank: CooldownSecondsByRank;
  observed_at: ObservedAt;
  sha256: Sha256;
  url: Url;
}
export interface PatchNotes {
  body_sha256: BodySha256;
  content_id: ContentId;
  current_rank_one_seconds: CurrentRankOneSeconds;
  observed_at: ObservedAt1;
  previous_rank_one_seconds: PreviousRankOneSeconds;
  published_at: PublishedAt;
  revision: Revision2;
  url: Url1;
}
export interface FictionalPlanCase {
  elapsed_seconds: ElapsedSeconds;
  premise: Premise;
  second_cast_ready_after: SecondCastReadyAfter;
  second_cast_ready_before: SecondCastReadyBefore;
  unaffected_alternative: UnaffectedAlternative;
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
  schema_version: SchemaVersion18;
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
  dragon_observation?: DragonObservation;
  file_line: FileLine;
  map_number: MapNumber;
  phase: Phase;
  previous_map_draft: PreviousMapDraft;
  teams: Teams2;
  winner: Winner;
}
export interface ObservedDraftAction {
  champion: Champion;
  kind: Kind11;
  sequence: Sequence;
  side: Side1;
  team: Team;
}
export interface ObservedTeam {
  name: Name4;
  observed_money: ObservedMoney;
  side: Side2;
}
export interface RetrospectiveSeek {
  command: Command1;
  context_hash: ContextHash3;
  cursor: Cursor1;
  expected_version: ExpectedVersion;
  idempotency_key: IdempotencyKey10;
  schema_version: SchemaVersion19;
}
export interface DelayedSeriesView {
  declared_source_delay_seconds: DeclaredSourceDelaySeconds;
  failure: Failure;
  last_successful_fetch_age_seconds: LastSuccessfulFetchAgeSeconds;
  last_successful_fetch_at: LastSuccessfulFetchAt;
  mode: Mode3;
  revision: Revision3;
  schema_version: SchemaVersion20;
  series_id: SeriesId2;
  snapshot: DelayedSeriesSnapshot | null;
  status: Status5;
}
export interface DelayedSeriesSnapshot {
  finished: Finished;
  games_observed: GamesObserved;
  started: Started;
  teams: Teams3;
}
export interface DelayedSeriesTeam {
  kills: Kills;
  name: Name5;
  score: Score1;
  team_id: TeamId3;
}
export interface StartTimedReplay {
  source: Source;
}
export interface ControlTimedReplay {
  command: Command2;
}
export interface TimedReplayView {
  availability: Availability1;
  cursor: Cursor2;
  error: Error;
  frame: RetrospectiveFrame | null;
  mode: Mode4;
  objective_review?: ObjectiveReview;
  perspective: Perspective2;
  session_id: SessionId2;
  source: Source1;
  source_file_sha256: SourceFileSha2561;
  source_revision: SourceRevision1;
  speed: Speed;
  status: Status6;
}
export interface ScoutingTeamsResponse {
  default_as_of: DefaultAsOf;
  earliest_release: EarliestRelease;
  embargo_hours: EmbargoHours;
  latest_release: LatestRelease;
  model_admission: ModelAdmission;
  patches: Patches;
  schema_version: SchemaVersion21;
  source_mode: SourceMode1;
  synthetic: Synthetic3;
  teams: Teams4;
}
export interface ScoutingTeamSummary {
  earliest_release: EarliestRelease1;
  latest_release: LatestRelease1;
  map_count: MapCount;
  name: Name6;
  patches: Patches1;
  series_count: SeriesCount;
  team_id: TeamId4;
}
export interface ScoutingProfileResponse {
  as_of: AsOf2;
  blind_picks: BlindPickSummary;
  decision_findings: DecisionFindings;
  effective_release_cutoff: EffectiveReleaseCutoff;
  eligible_series_count: EligibleSeriesCount;
  eligible_team_maps: EligibleTeamMaps;
  embargo_hours: EmbargoHours1;
  episodes: Episodes;
  exclusions: ScoutingExclusions;
  limitations: Limitations3;
  matched_patches: MatchedPatches;
  model_admission: ModelAdmission1;
  objectives: ObjectiveTradeoffSummary;
  patch_filter: PatchFilter;
  regime: PatchRegimeContext;
  role_pools: RolePoolSummary;
  schema_version: SchemaVersion22;
  source_mode: SourceMode2;
  spatial: SpatialProxySummary;
  synthetic: Synthetic4;
  team_id: TeamId5;
  team_name: TeamName1;
}
export interface BlindPickSummary {
  blind_picks: BlindPicks;
  blind_rate_among_resolved: BlindRateAmongResolved;
  blind_wilson_95: BlindWilson95;
  censoring_bounds: CensoringBounds;
  flex_ambiguous: FlexAmbiguous;
  resolved_at_pick: ResolvedAtPick;
  response_picks: ResponsePicks;
  total_draft_picks: TotalDraftPicks;
  unclassifiable_picks: UnclassifiablePicks;
  unknown_role: UnknownRole;
}
export interface ScoutingFindingCandidate {
  axis: Axis1;
  caveat: Caveat;
  cutoff: Cutoff7;
  denominator: Denominator2;
  evidence_basis: EvidenceBasis3;
  finding_id: FindingId1;
  suggested_assumption: SuggestedAssumption;
  summary: Summary2;
  title: Title1;
  visibility: Visibility1;
}
export interface ScoutingEpisodeRef {
  archival_status?: ArchivalStatus;
  cutoff_seconds: CutoffSeconds;
  episode_ref: EpisodeRef;
  first_dragon: FirstDragon;
  game_id: GameId1;
  game_number: GameNumber;
  patch: Patch;
  released_at: ReleasedAt;
  series_id: SeriesId3;
  session: Session;
  side: Side3;
  spatial_observed_bins: SpatialObservedBins;
  void_grub: VoidGrub;
}
export interface ScoutingExclusions {
  incomplete_draft_maps: IncompleteDraftMaps;
  invalid_outcome_maps: InvalidOutcomeMaps;
  missing_patch_maps: MissingPatchMaps;
  quarantined_role_picks: QuarantinedRolePicks;
  sparse_support: SparseSupport;
  unknown_first_dragon_maps: UnknownFirstDragonMaps;
  unknown_void_grub_maps: UnknownVoidGrubMaps;
  unresolved_role_picks: UnresolvedRolePicks;
  warnings: Warnings;
}
export interface ObjectiveTradeoffSummary {
  cutoff_seconds: CutoffSeconds1;
  evidence_basis: EvidenceBasis4;
  matched_patch_peers: ObjectiveCohortStats;
  team: ObjectiveCohortStats;
}
export interface ObjectiveCohortStats {
  first_dragon: RateWithBounds;
  grub_given_first_dragon_no: RateWithBounds;
  grub_given_first_dragon_yes: RateWithBounds;
  joint_counts: JointCounts;
  team_maps: TeamMaps;
  void_grub: RateWithBounds;
}
export interface RateWithBounds {
  censoring_bounds: CensoringBounds1;
  known_denominator: KnownDenominator;
  known_rate: KnownRate;
  no: No;
  total_denominator: TotalDenominator;
  unknown: Unknown;
  wilson_95: Wilson95;
  yes: Yes;
}
export interface JointCounts {
  [k: string]: number;
}
export interface PatchRegimeContext {
  active_era_maps: ActiveEraMaps;
  active_reset_patch: ActiveResetPatch;
  crosses_regime_reset_boundary: CrossesRegimeResetBoundary;
  effective_from_patch: EffectiveFromPatch;
  pre_reset_excluded_maps: PreResetExcludedMaps;
  pre_reset_maps: PreResetMaps;
  warnings: Warnings1;
}
export interface RolePoolSummary {
  evidence_basis: EvidenceBasis5;
  quarantined_picks: QuarantinedPicks;
  resolved_picks: ResolvedPicks;
  roles: Roles;
  top_bans_against: TopBansAgainst;
  top_team_bans: TopTeamBans;
  total_picks: TotalPicks;
  unresolved_picks: UnresolvedPicks;
}
export interface RolePoolEntry {
  resolved_picks: ResolvedPicks1;
  role: Role;
  top_champions: TopChampions;
}
export interface ChampionFrequency {
  champion_name: ChampionName;
  count: Count;
  share: Share;
}
export interface SpatialProxySummary {
  caveat: Caveat1;
  evidence_basis: EvidenceBasis6;
  matched_patch_peers: SpatialCohortStats;
  team: SpatialCohortStats;
  visibility: Visibility2;
}
export interface SpatialCohortStats {
  bot_river_2p_median_sec: BotRiver2PMedianSec;
  bot_river_2p_observed: BotRiver2PObserved;
  mean_bot_300_360: MeanBot300360;
  mean_bot_480_540: MeanBot480540;
  mean_top_300_360: MeanTop300360;
  mean_top_480_540: MeanTop480540;
  observed_maps: ObservedMaps;
  team_maps: TeamMaps1;
  top_river_2p_median_sec: TopRiver2PMedianSec;
  top_river_2p_observed: TopRiver2PObserved;
}
export interface DraftRangeResponse {
  acting_team_id: ActingTeamId4;
  acting_team_name: ActingTeamName;
  action_kind: ActionKind;
  as_of: AsOf3;
  branch_id: BranchId6;
  candidates: Candidates;
  context_hash: ContextHash4;
  draft_id: DraftId1;
  draft_version: DraftVersion1;
  effective_release_cutoff: EffectiveReleaseCutoff1;
  embargo_hours: EmbargoHours2;
  flex_by_team: FlexByTeam;
  game_no: GameNo9;
  legal_pool_size: LegalPoolSize;
  limitations: Limitations4;
  m01_map_win: M01MapWinAbstention;
  model_id: ModelId1;
  model_weights_sha256: ModelWeightsSha256;
  other_count: OtherCount;
  other_mass: OtherMass;
  patch_id: PatchId3;
  phase: Phase1;
  pool_basis: PoolBasis2;
  pool_basis_caveats: PoolBasisCaveats2;
  probability_sum: ProbabilitySum;
  regime_admission_status?: RegimeAdmissionStatus;
  schema_version: SchemaVersion23;
  serving_admission: ServingAdmission1;
  shadow_status: ShadowStatus;
  source_mode: SourceMode3;
  status: Status10;
  synthetic: Synthetic5;
  top_k: TopK;
  turn: Turn;
  workspace_id: WorkspaceId13;
}
export interface DraftRangeCandidate {
  champion_id: ChampionId8;
  champion_name: ChampionName1;
  probability: Probability1;
  rank: Rank;
  riot_catalog_image_url?: RiotCatalogImageUrl;
}
export interface TeamFlexAssignment {
  assignment_count: AssignmentCount;
  entropy_bits: EntropyBits;
  picks: Picks2;
  side: Side4;
  status: Status8;
  team_id: TeamId6;
  team_name: TeamName2;
  top_assignment_probability?: TopAssignmentProbability;
  unassigned_mass: UnassignedMass;
}
export interface FlexPickMarginal {
  basis: Basis2;
  champion_id: ChampionId9;
  champion_name: ChampionName2;
  resolved_role?: ResolvedRole;
  role_marginals: RoleMarginals;
  status: Status7;
}
export interface RoleMarginals {
  [k: string]: number;
}
export interface M01MapWinAbstention {
  estimate?: Estimate1;
  message?: Message1;
  reason_code?: ReasonCode;
  serving_admission?: ServingAdmission;
  status?: Status9;
}
export interface PlanMonitorResponse {
  active_window: MacroTimingWindow;
  as_of_seconds: AsOfSeconds;
  availability_basis: AvailabilityBasis1;
  branch_id: BranchId7;
  context_hash: ContextHash5;
  detail_step_seconds?: DetailStepSeconds;
  game_no: GameNo10;
  include_correction: IncludeCorrection;
  limitations: Limitations5;
  m08_dynamic_win: M08DynamicWinAbstention;
  map_id: MapId3;
  marks: Marks;
  max_seconds: MaxSeconds;
  overview_step_seconds?: OverviewStepSeconds;
  overview_timeline: OverviewTimeline;
  perspective: Perspective;
  recommended_detail_end_seconds: RecommendedDetailEndSeconds;
  recommended_detail_start_seconds: RecommendedDetailStartSeconds;
  redacted_observer_fields?: RedactedObserverFields;
  schema_version: SchemaVersion24;
  scrim_admission_status?: ScrimAdmissionStatus;
  source_mode: SourceMode4;
  synthetic: Synthetic6;
  workspace_id: WorkspaceId14;
}
export interface MacroTimingWindow {
  changed_prerequisite: ChangedPrerequisite;
  consequence: Consequence;
  earliest_game_ms: EarliestGameMs2;
  evidence_basis: EvidenceBasis7;
  fallback: Fallback2;
  latest_feasible_start_ms: LatestFeasibleStartMs;
  objective_name: ObjectiveName;
  plan_id: PlanId6;
  plan_version: PlanVersion5;
  preparation_lead_time_ms: PreparationLeadTimeMs;
  prerequisites: Prerequisites3;
  ready_deadline_ms: ReadyDeadlineMs;
  recommendation_lifecycle: RecommendationLifecycle;
  status: Status12;
  status_reason: StatusReason1;
  visibility_basis: VisibilityBasis1;
  window_id: WindowId1;
}
export interface MonitorPrerequisite {
  detail: Detail;
  evidence_basis: EvidenceBasis8;
  evidence_ids?: EvidenceIds10;
  label: Label9;
  observed_at_seconds?: ObservedAtSeconds;
  prerequisite_id: PrerequisiteId;
  reason_code?: ReasonCode1;
  required_for_window: RequiredForWindow;
  satisfied: Satisfied;
  status: Status11;
  visibility_basis: VisibilityBasis;
}
export interface M08DynamicWinAbstention {
  estimate?: Estimate2;
  message?: Message2;
  reason_code?: ReasonCode2;
  serving_admission?: ServingAdmission2;
  status?: Status13;
}
export interface MonitorEpisodeMark {
  adaptation_alternatives?: AdaptationAlternatives;
  availability_basis: AvailabilityBasis2;
  changed_prerequisite: ChangedPrerequisite1;
  consequence: Consequence1;
  evidence_basis: EvidenceBasis10;
  fallback: Fallback3;
  game_clock_seconds: GameClockSeconds;
  later_correction?: MonitorLaterCorrection | null;
  latest_feasible_start_ms: LatestFeasibleStartMs1;
  mark_id: MarkId2;
  original_evidence: MonitorMarkEvidence;
  perspective: Perspective;
  plan_id: PlanId7;
  plan_version: PlanVersion6;
  source_cursor: SourceCursor2;
  visibility_basis: VisibilityBasis3;
}
export interface AdaptationAlternative {
  alternative_id: AlternativeId2;
  evidence_basis: EvidenceBasis9;
  evidence_ids: EvidenceIds11;
  label: Label10;
  proposed_fallback: ProposedFallback;
  proposed_objective_focus: ProposedObjectiveFocus;
  proposed_prerequisite_threshold: ProposedPrerequisiteThreshold;
  rationale: Rationale;
}
export interface MonitorLaterCorrection {
  arrived_at_seconds: ArrivedAtSeconds;
  corrected_prerequisite_status: CorrectedPrerequisiteStatus;
  correction_id: CorrectionId;
  impact_summary: ImpactSummary;
  reason_code: ReasonCode3;
  reverted_event_id: RevertedEventId;
  source_cursor: SourceCursor;
  view_kind?: ViewKind;
}
export interface MonitorMarkEvidence {
  changed_prerequisite: ChangedPrerequisite2;
  evidence_basis: EvidenceBasis11;
  evidence_ids: EvidenceIds12;
  game_clock_seconds: GameClockSeconds1;
  prerequisite_status: PrerequisiteStatus;
  source_cursor: SourceCursor1;
  summary: Summary3;
  view_kind?: ViewKind1;
  visibility_basis: VisibilityBasis2;
  window_status: WindowStatus;
}
export interface MonitorOverviewBin {
  allied_pit_count?: AlliedPitCount;
  allied_river_count?: AlliedRiverCount;
  control_wards_purchased: ControlWardsPurchased;
  drake_alive?: DrakeAlive;
  drake_respawn_seconds?: DrakeRespawnSeconds;
  enemy_river_count?: EnemyRiverCount;
  evidence_basis: EvidenceBasis12;
  reason?: Reason3;
  seconds: Seconds;
  ultimate_casts_observed: UltimateCastsObserved;
  visibility_basis: VisibilityBasis4;
  void_grubs_allied?: VoidGrubsAllied;
  void_grubs_enemy?: VoidGrubsEnemy;
  window_status: WindowStatus1;
}
export interface MonitorWindowDetailResponse {
  context_hash: ContextHash6;
  end_seconds: EndSeconds;
  evidence_basis: EvidenceBasis13;
  frame_count: FrameCount;
  frames: Frames;
  game_no: GameNo11;
  map_id: MapId4;
  max_span_seconds?: MaxSpanSeconds;
  perspective: Perspective;
  redacted_observer_fields?: RedactedObserverFields1;
  schema_version: SchemaVersion25;
  source_mode: SourceMode5;
  start_seconds: StartSeconds;
  step_seconds?: StepSeconds;
  synthetic: Synthetic7;
  visibility_basis: VisibilityBasis6;
  workspace_id: WorkspaceId15;
}
export interface MonitorDetailFrame {
  evidence_basis: EvidenceBasis14;
  npcs: Npcs;
  players: Players;
  reason?: Reason4;
  seconds: Seconds1;
  visibility_basis: VisibilityBasis5;
}
export interface MonitorDetailNpc {
  alive?: Alive;
  npc_id: NpcId;
  redaction_status?: RedactionStatus;
  respawn_seconds?: RespawnSeconds;
  x?: X;
  y?: Y;
}
export interface MonitorDetailPlayer {
  pit_proximity?: PitProximity;
  player_label: PlayerLabel;
  redaction_status?: RedactionStatus1;
  role?: Role1;
  sector?: Sector;
  team_side: TeamSide;
  vision_score?: VisionScore;
  x?: X1;
  y?: Y1;
}
export interface AuthSessionRequest {
  token: Token;
}
export interface AuthStatusResponse {
  allowed_operations: AllowedOperations;
  auth_mode: AuthMode;
  authenticated: Authenticated;
  principal: StaffPrincipalView | null;
  schema_version: SchemaVersion26;
}
export interface StaffPrincipalView {
  actor_id: ActorId1;
  display_name: DisplayName;
  role: Role2;
  team_id: TeamId7;
}
export interface AgentAskRequest {
  as_of_seconds?: AsOfSeconds1;
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion9;
  focus?: Focus;
  include_correction?: IncludeCorrection1;
  perspective?: Perspective | null;
  question: Question;
  schema_version?: SchemaVersion27;
}
export interface AgentAnswerResponse {
  abstain_reason_codes?: AbstainReasonCodes;
  action_basis: ActionBasis2;
  answer_id: AnswerId;
  branch_id: BranchId8;
  citations: Citations;
  coach_authority_notice: CoachAuthorityNotice;
  context_ref: ContextReference;
  evidence_ids: EvidenceIds13;
  game_no: GameNo12;
  generation_id: GenerationId1;
  intent: Intent;
  limitations?: Limitations6;
  pool_basis: PoolBasis4;
  pool_basis_caveats: PoolBasisCaveats3;
  question: Question1;
  schema_version?: SchemaVersion28;
  sections: AgentAnswerSections;
  serving_admission?: ServingAdmission3;
  stage: Stage1;
  state_version: StateVersion1;
  status: Status14;
  summary: Summary5;
  verification: ClaimVerificationResult;
  workspace_id: WorkspaceId16;
}
export interface AgentCitation {
  as_of: AsOf4;
  citation_id: CitationId;
  evidence_basis: EvidenceBasis15;
  evidence_id: EvidenceId1;
  immutable_values?: ImmutableValues;
  pool_basis?: PoolBasis3;
  source_module: SourceModule;
  summary: Summary4;
  visibility_basis: VisibilityBasis7;
}
export interface ImmutableValues {
  [k: string]: unknown;
}
export interface AgentAnswerSections {
  alternative: Alternative;
  available_option: AvailableOption;
  condition_or_deadline: ConditionOrDeadline;
  plan_impact: PlanImpact;
  unknowns_and_limitations: UnknownsAndLimitations;
  what_changed: WhatChanged;
}
export interface ClaimVerificationResult {
  fallback_used: FallbackUsed;
  language_mode: LanguageMode;
  passed: Passed;
  rejection_reasons?: RejectionReasons;
  verified_numbers?: VerifiedNumbers;
}
export interface OpsHealthResponse {
  active_alerts?: ActiveAlerts;
  active_regime?: PatchRegimeRecord | null;
  feeds?: Feeds;
  file_download_entitlement_status?: FileDownloadEntitlementStatus;
  generated_at_utc: GeneratedAtUtc;
  m08_serving_admission?: M08ServingAdmission;
  mode: Mode5;
  models?: Models;
  notes?: Notes1;
  patch_sync: PatchSyncStatus;
  schema_version?: SchemaVersion29;
  scrim_admission_status?: ScrimAdmissionStatus1;
  serving_admission_summary?: ServingAdmissionSummary;
  status: Status18;
  unattended_24h_soak_status?: Unattended24HSoakStatus;
}
export interface OpsAlert {
  alert_id: AlertId;
  code: Code;
  created_at_utc: CreatedAtUtc;
  message: Message3;
  metadata?: Metadata;
  resolved?: Resolved;
  severity: Severity;
  source_name: SourceName;
}
export interface Metadata {
  [k: string]: unknown;
}
export interface PatchRegimeRecord {
  applies_as_default_floor: AppliesAsDefaultFloor;
  ddragon_build: DdragonBuild;
  detected_at_utc: DetectedAtUtc;
  era_id: EraId;
  notes: Notes;
  regime_class: RegimeClass;
  reset_patch: ResetPatch;
  status: Status15;
}
export interface OpsFeedStatus {
  admitted_count?: AdmittedCount;
  cursor?: Cursor3;
  duplicate_skipped_count?: DuplicateSkippedCount;
  entitlement_status?: EntitlementStatus;
  feed_kind: FeedKind;
  freshness_age_seconds?: FreshnessAgeSeconds;
  last_error_code?: LastErrorCode;
  last_poll_at_utc?: LastPollAtUtc;
  last_success_at_utc?: LastSuccessAtUtc;
  quarantined_count?: QuarantinedCount;
  source_name: SourceName1;
  status: Status16;
}
export interface ModelRegistryEntry {
  as_of_cutoff_utc: AsOfCutoffUtc;
  dataset_version: DatasetVersion1;
  feature_version: FeatureVersion;
  frozen_parameters?: FrozenParameters;
  gate_results?: GateResults;
  independent_review_completed?: IndependentReviewCompleted;
  model_id: ModelId2;
  patch_domain: PatchDomain;
  prequential_last_refresh_utc?: PrequentialLastRefreshUtc;
  prequential_updates_count?: PrequentialUpdatesCount;
  promoted_at_utc?: PromotedAtUtc;
  registered_at_utc: RegisteredAtUtc;
  retired_at_utc?: RetiredAtUtc;
  status: Status17;
  target_domain: TargetDomain;
  version: Version2;
  weights_sha256: WeightsSha256;
}
export interface ModelGateCheck {
  detail: Detail1;
  gate_id: GateId;
  name: Name7;
  passed: Passed1;
}
export interface PatchSyncStatus {
  bound_series_count?: BoundSeriesCount;
  current_verified_patch?: CurrentVerifiedPatch;
  last_checked_at_utc?: LastCheckedAtUtc;
  late_ddragon_release_count?: LateDdragonReleaseCount;
  latest_ddragon_build?: LatestDdragonBuild;
  pending_hotfix_count?: PendingHotfixCount;
  pending_series_count?: PendingSeriesCount;
  unknown_tournament_patch_count?: UnknownTournamentPatchCount;
}
export interface PatchRegimesResponse {
  active_regime: PatchRegimeRecord | null;
  configured: Configured;
  default_floor_policy?: DefaultFloorPolicy;
  default_from_patch: DefaultFromPatch;
  model_regime_status: ModelRegimeStatus;
  pre_reset_status?: PreResetStatus;
  regimes: Regimes;
  schema_version?: SchemaVersion30;
  serving_admission?: ServingAdmission4;
}
export interface ModelRegimeStatus {
  [k: string]: 'SAME_REGIME' | 'MODEL_NOT_ADMITTED_NEW_REGIME';
}
export interface ResearchRunsResponse {
  promotion_decisions: PromotionDecisions;
  registry_models: RegistryModels;
  registry_status: RegistryStatus;
  runs: Runs;
  schema_version?: SchemaVersion31;
}
export interface ModelPromotionDecision {
  active_version?: ActiveVersion;
  candidate_version: CandidateVersion;
  decided_at_utc: DecidedAtUtc;
  decision: Decision;
  decision_id: DecisionId;
  diagnostic_artifact_id: DiagnosticArtifactId;
  failed_gates?: FailedGates;
  fallback_mode: FallbackMode;
  gate_results?: GateResults1;
  model_id: ModelId3;
  reason: Reason5;
  resulting_status: ResultingStatus;
  serving_admission: ServingAdmission5;
}
export interface ResearchRun {
  baseline_comparison: BaselineComparison;
  calibration_summary: CalibrationSummary;
  coverage_summary: CoverageSummary;
  dataset_scope: DatasetScope;
  feature_summary: FeatureSummary;
  gate_results: GateResults2;
  lifecycle_status: LifecycleStatus;
  limitations: Limitations7;
  model_id: ModelId4;
  protocol_id: ProtocolId;
  rejection_reason: RejectionReason;
  run_id: RunId;
  serving_admission: ServingAdmission6;
  source_audit_doc: SourceAuditDoc;
  split_description: SplitDescription;
}
export interface ResearchGate {
  gate_id: GateId1;
  name: Name8;
  status: Status19;
}
export interface WorkspaceExportRequest {
  as_of_seconds?: AsOfSeconds2;
  format: Format;
  include_correction?: IncludeCorrection2;
  include_monitor?: IncludeMonitor;
  include_observer_only_telemetry?: IncludeObserverOnlyTelemetry;
  include_raw_payload?: IncludeRawPayload;
  perspective_kind?: PerspectiveKind;
  schema_version?: SchemaVersion32;
  scope: Scope2;
}
export interface WorkspaceExportResponse {
  content: Content;
  context_hash: ContextHash7;
  export_id: ExportId;
  format: Format1;
  schema_version?: SchemaVersion33;
}
