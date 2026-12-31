/* Generated from canonical Python models. Do not edit. */

export type RiftOracleHttpContract =
  | ManualSeriesSetup
  | CreateWorkspaceRequest
  | WorkspaceCommand
  | ConfirmLineupRequest
  | PatchMapLineupRequest
  | NextMapRequest
  | AssessPlanRequest
  | ReviewAdaptRequest
  | DraftActionRequest
  | DraftLockRequest
  | PracticeCopyRequest
  | PracticePreview
  | MapNote
  | MapNoteRequest
  | RoleTask
  | RoleTaskInput
  | RoleTaskRequest
  | RoleTaskBatchRequest
  | ResultCorrection
  | RecordMapResultRequest
  | BriefSnapshot
  | IssueBriefRequest
  | RevokeBriefRequest
  | DualBriefExportResponse
  | ActivatePlanRequest
  | ReplayCommandRequest
  | CoachResponseRequest
  | ExecutionObservationRequest
  | WorkspaceSnapshot
  | SeriesHistory
  | PracticeSeriesListResponse
  | SavedSeriesListResponse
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
  | EmailLoginRequest
  | EmailRegisterRequest
  | TeamSwitchRequest
  | HostedRedeemTicketRequest
  | HostedRecoverRequest
  | HostedEndSessionRequest
  | HostedOkResponse
  | HostedSessionView
  | HostedSessionsResponse
  | HostedTeamInviteRequest
  | HostedInviteResponse
  | HostedMemberUpdateRequest
  | HostedMemberView
  | HostedMembersResponse
  | OidcStartResponse
  | BlueprintListResponse
  | PlaybookBlueprintView
  | CreateBlueprintRequest
  | UpdateBlueprintRequest
  | BlueprintVersion
  | ForkBlueprintRequest
  | PublishBlueprintRequest
  | SendToWorkspaceRequest
  | SendToWorkspaceResponse
  | AgentAskRequest
  | AgentAnswerResponse
  | DraftForgeEvaluateRequest
  | DraftForgeEvaluateResponse
  | RosterComfortOverrideRequest
  | RosterComfortOverrides
  | RosterComfortOverrideView
  | KbStatusResponse
  | KbChampionsResponse
  | KbChampionRelationsResponse
  | KbMatchupsResponse
  | SoloqSignalsResponse
  | ScrimImportRequest
  | ScrimCsvImportRequest
  | ScrimCsvImportResponse
  | ScrimListResponse
  | ScrimMetadata
  | ScrimDeleteResponse
  | H06PacketsResponse
  | H06Submission
  | H06ValidationResponse
  | ResearchComparison
  | ResearchPrefixRequest
  | ResearchWorkspaceRequest
  | DiscardedGamesSummary
  | OpsHealthResponse
  | PatchRegimesResponse
  | ResearchRunsResponse
  | WorkspaceExportRequest
  | WorkspaceExportResponse
  | ClashPoolEvaluateRequest
  | ClashPoolEvaluateResponse
  | RiotClashSyncStatusResponse
  | RiotClashLinksResponse
  | RiotClashLinkSyncRequest
  | RiotClashLinkView
  | RiotClashDeleteResponse
  | ChampionKitResponse
  | CatalogPatchDiffResponse
  | TacticalRulesetResponse
  | BriefProjectionRequest
  | BriefProjectionResponse
  | CopilotChatRequest
  | CopilotChatResponse
  | CopilotStatusResponse
  | CopilotTestRequest
  | CopilotTestResponse
  | CopilotTranscribeRequest
  | CopilotTranscribeResponse;
export type AwayTeamId = string;
export type AwayTeamName = string;
export type BlueTeamId = string | null;
export type ChampionPool = string[] | null;
export type FirstPickTeamId = string | null;
export type HomeTeamId = string;
export type HomeTeamName = string;
export type PatchId = string;
export type PriorMaps =
  | []
  | [PriorMapInput]
  | [PriorMapInput, PriorMapInput]
  | [PriorMapInput, PriorMapInput, PriorMapInput]
  | [PriorMapInput, PriorMapInput, PriorMapInput, PriorMapInput]
  | null;
/**
 * @minItems 5
 * @maxItems 5
 */
export type AwayPicks = [string, string, string, string, string];
export type BlueTeamId1 = string | null;
export type GameNo = number;
/**
 * @minItems 5
 * @maxItems 5
 */
export type HomePicks = [string, string, string, string, string];
export type WinnerTeamId = string;
export type Roster =
  | [RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer]
  | [RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | null;
/**
 * @minItems 1
 * @maxItems 200
 */
export type ChampionIds = [string, ...string[]];
export type DisplayName = string | null;
export type PlayerId = string;
export type Role = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type RulesetId = string;
export type SeriesFormat = 'BO3' | 'BO5';
export type StaffTeamId = string;
export type StarterIds = [string, string, string, string, string] | null;
export type FixtureId = string;
export type IdempotencyKey = string;
export type Origin = 'SYNTHETIC' | 'MANUAL' | 'GRID_IMPORT';
export type SchemaVersion = '1.0';
export type ContextHash = string;
export type ImmutableContextId = string;
export type ExpectedStateVersion = number;
export type IdempotencyKey1 = string;
export type SchemaVersion1 = '1.0';
export type WorkspaceId = string;
export type ExpectedStateVersion1 = number;
export type GameNo1 = number;
export type IdempotencyKey2 = string;
export type Players =
  | [RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer]
  | [RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | null;
export type SchemaVersion2 = '1.0';
/**
 * @minItems 5
 * @maxItems 5
 */
export type StarterIds1 = [string, string, string, string, string];
export type WorkspaceId1 = string;
export type ExpectedStateVersion2 = number;
export type IdempotencyKey3 = string;
export type Players1 =
  | [RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer]
  | [RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer, RosterPlayer]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | [
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer,
      RosterPlayer
    ]
  | null;
export type SchemaVersion3 = '1.0';
export type StarterIds2 = [string, string, string, string, string] | null;
export type Substitutions = {
  [k: string]: string;
} | null;
export type WorkspaceId2 = string;
export type BlueTeamId2 = string | null;
export type ExpectedStateVersion3 = number;
export type FirstPickTeamId1 = string | null;
export type IdempotencyKey4 = string;
export type ReservePick = string | null;
export type SchemaVersion4 = '1.0';
export type WorkspaceId3 = string;
export type AsOf = string;
export type AttachedAt = string | null;
export type Axis =
  'ROLE_POOL_BLIND' | 'OBJECTIVE_TRADEOFF' | 'RIVER_ENTRY_PROXY' | 'SERIES_ADAPTATION';
export type Cutoff = string;
export type DecisionEffect = 'CONFIRMS' | 'CHALLENGES' | 'REOPENS';
export type Denominator = number;
export type EvidenceBasis = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY' | 'OBSERVED_DRAFT';
export type FindingId = string;
export type SourceMode = 'LOCAL_GRID_ARCHIVE' | 'LEAGUEPEDIA_ARCHIVE' | 'SYNTHETIC_FIXTURE';
export type Summary = string;
export type TargetAssumption = string;
export type TeamId = string;
export type TeamName = string;
export type Visibility = 'OBSERVER_OBJECTIVE' | 'TEAM_VISION_UNKNOWN' | 'PUBLIC_DRAFT';
export type AttachedScoutingFindings = AttachedScoutingFinding[];
export type BranchId = ('primary' | 'substitute') | null;
export type ExpectedStateVersion4 = number;
export type IdempotencyKey5 = string;
export type Fallback = string;
export type FlexiblePick = string;
export type Objective = string;
export type PickOrder = 'FIRST' | 'SECOND';
export type Priority = string;
export type RequiredPick = string;
export type WinCondition = string;
export type Window = 'RIVER_09' | 'MANUAL';
export type Operation = 'ASSESS' | 'SELECT' | 'MANUAL_DRAFT' | 'ATTACH_SCOUTING';
export type SchemaVersion5 = '1.0';
export type WorkspaceId4 = string;
export type AlternativeId = string;
export type CoachNote = string | null;
export type ExpectedStateVersion5 = number;
export type IdempotencyKey6 = string;
export type MarkId = string;
export type SchemaVersion6 = '1.0';
export type WorkspaceId5 = string;
export type ActingTeamId = string;
export type ChampionId = string;
export type Kind = 'PICK' | 'BAN';
export type ExpectedDraftVersion = number;
export type ExpectedStateVersion6 = number;
export type IdempotencyKey7 = string;
export type SchemaVersion7 = '1.0';
export type WorkspaceId6 = string;
export type ExpectedDraftVersion1 = number;
export type ExpectedStateVersion7 = number;
export type IdempotencyKey8 = string;
export type SchemaVersion8 = '1.0';
export type WorkspaceId7 = string;
export type ExpectedDraftVersion2 = number;
export type ExpectedStateVersion8 = number;
export type IdempotencyKey9 = string;
export type PreviewHash = string | null;
export type SchemaVersion9 = '1.0';
export type WorkspaceId8 = string;
export type ActingTeamId1 = string;
export type ActionId = string;
export type ChampionId1 = string;
export type Kind1 = 'PICK' | 'BAN';
export type Actions = DraftActionView[];
export type Basis = 'STARTER' | 'ARCHIVE' | 'EXAMPLE' | 'UNVERIFIED';
export type ChampionId2 = string;
export type Count = number;
export type Fixed = boolean;
export type OutsidePool = boolean;
export type Role1 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type Total = number;
export type Bans = string[];
export type Complete = boolean;
export type DraftId = string;
export type DraftVersion = number;
export type Locked = boolean;
export type ActingTeamId2 = string;
export type Kind2 = 'PICK' | 'BAN';
export type Available = boolean;
export type ChampionId3 = string;
export type Name = string;
export type Reasons = string[];
export type Pool = ChampionView[];
export type PreviewHash1 = string;
export type Basis1 = 'SYNTHETIC_FIXED_PROFILE' | 'SYNTHETIC_FIRST_SELECTION' | 'MANUAL_SELECTION';
export type BlueTeamId3 = string | null;
export type FirstPickTeamId2 = string | null;
export type MissingReason = 'DRAFT_PRIORITY_UNRESOLVED' | null;
export type RedTeamId = string | null;
export type SecondPickTeamId = string | null;
export type SelectionRightTeamId = string | null;
export type SideMissingReason = 'MAP_SIDE_UNRESOLVED' | null;
export type SourceId = string;
export type CarryToNext = boolean;
export type CreatedBy = string;
export type GameMs = number | null;
export type MapNo = number;
export type NoteId = string;
export type Source = 'MONITOR' | 'MANUAL';
export type Text = string;
export type UpdatedAt = string;
export type CarryToNext1 = boolean;
export type ExpectedStateVersion9 = number;
export type GameMs1 = number | null;
export type IdempotencyKey10 = string;
export type NoteId1 = string | null;
export type SchemaVersion10 = '1.0';
export type Source1 = 'MONITOR' | 'MANUAL';
export type Text1 = string;
export type WorkspaceId9 = string;
export type Audience = 'STAFF_ONLY' | 'PLAYER_VISIBLE';
export type Fallback1 = string;
export type Phase = string;
export type RevokedAt = string | null;
export type Role2 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type SourceNoteId = string | null;
export type TaskId = string;
export type Trigger = string;
export type UpdatedAt1 = string;
export type UpdatedBy = string;
export type Audience1 = 'STAFF_ONLY' | 'PLAYER_VISIBLE';
export type Fallback2 = string;
export type Phase1 = string;
export type Revoke = boolean;
export type Role3 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type SourceNoteId1 = string | null;
export type TaskId1 = string | null;
export type Trigger1 = string;
export type Audience2 = 'STAFF_ONLY' | 'PLAYER_VISIBLE';
export type ExpectedStateVersion10 = number;
export type Fallback3 = string;
export type IdempotencyKey11 = string;
export type Phase2 = string;
export type Revoke1 = boolean;
export type Role4 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type SchemaVersion11 = '1.0';
export type SourceNoteId2 = string | null;
export type TaskId2 = string | null;
export type Trigger2 = string;
export type WorkspaceId10 = string;
export type ExpectedStateVersion11 = number;
export type IdempotencyKey12 = string;
export type RevokeActiveBrief = boolean;
export type SchemaVersion12 = '1.0';
/**
 * @minItems 1
 * @maxItems 5
 */
export type Tasks =
  | [ReviewedRoleTask]
  | [ReviewedRoleTask, ReviewedRoleTask]
  | [ReviewedRoleTask, ReviewedRoleTask, ReviewedRoleTask]
  | [ReviewedRoleTask, ReviewedRoleTask, ReviewedRoleTask, ReviewedRoleTask]
  | [ReviewedRoleTask, ReviewedRoleTask, ReviewedRoleTask, ReviewedRoleTask, ReviewedRoleTask];
export type Audience3 = 'STAFF_ONLY' | 'PLAYER_VISIBLE';
export type Fallback4 = string;
export type Phase3 = string;
export type Revoke2 = boolean;
export type Role5 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type SourceNoteId3 = string | null;
export type TaskId3 = string | null;
export type Trigger3 = string;
export type WorkspaceId11 = string;
export type CorrectionId = string;
export type MapNo1 = number;
export type NewWinnerTeamId = string;
export type PreviousWinnerTeamId = string;
export type Reason = string;
export type RecordedAt = string;
export type RecordedBy = string;
export type ExpectedStateVersion12 = number;
export type IdempotencyKey13 = string;
export type Reason1 = string | null;
export type SchemaVersion13 = '1.0';
export type WinnerTeamId1 = string;
export type WorkspaceId12 = string;
export type BriefId = string;
export type BriefVersion = number;
export type ContextHash1 = string;
export type IssuedAt = string;
export type IssuedBy = string;
export type MapNo2 = number;
export type PlanVersion = number;
export type RevokedAt1 = string | null;
export type RevokedReason = string | null;
export type Status = 'ACTIVE' | 'SUPERSEDED' | 'REVOKED';
export type ExpectedStateVersion13 = number;
export type IdempotencyKey14 = string;
export type SchemaVersion14 = '1.0';
export type WorkspaceId13 = string;
export type ExpectedStateVersion14 = number;
export type IdempotencyKey15 = string;
export type Reason2 = string | null;
export type SchemaVersion15 = '1.0';
export type WorkspaceId14 = string;
export type Audience4 = 'staff' | 'player';
export type BriefId1 = string;
export type BriefVersion1 = number;
export type Content = string;
export type ContextHash2 = string;
export type ExportId = string;
export type Format = 'md' | 'html' | 'chat';
export type MapNo3 = number;
export type FallbackPlan = string;
/**
 * @minItems 1
 * @maxItems 5
 */
export type MapObjectives =
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string];
export type SeriesIntent = string;
export type WinCondition1 = string;
export type ExpectedPlanVersion = number;
export type ExpectedStateVersion15 = number;
export type IdempotencyKey16 = string;
export type OriginatingContextHash = string;
export type RecordOnly = boolean;
export type SchemaVersion16 = '1.0';
export type SelectedRevision = number;
export type WorkspaceId15 = string;
export type Command = 'step' | 'next' | 'prev' | 'seek' | 'reset';
export type CursorGameMs = number | null;
export type ExpectedStateVersion16 = number;
export type IdempotencyKey17 = string;
export type SchemaVersion17 = '1.0';
export type WorkspaceId16 = string;
export type ExpectedResponseId = string | null;
export type ExpectedStateVersion17 = number;
export type IdempotencyKey18 = string;
export type Response = 'ACKNOWLEDGED' | 'ACCEPTED' | 'DEFERRED' | 'REJECTED';
export type SchemaVersion18 = '1.0';
export type WorkspaceId17 = string;
export type ExpectedResponseId1 = string;
export type ExpectedStateVersion18 = number;
export type GameMs2 = number;
export type IdempotencyKey19 = string;
export type ObservedActionId = string;
export type SchemaVersion19 = '1.0';
export type Source2 = 'COACH_REPLAY_OBSERVATION';
export type WorkspaceId18 = string;
export type ActivatedAt = string;
export type ActorId = string;
export type ContextHash3 = string;
export type Assumptions = string[];
export type AuthorKind = 'HUMAN' | 'AGENT' | 'SYSTEM';
export type BranchId1 = string;
export type ChangeReason = string;
export type Constraints = string[];
export type EvidenceIds = string[];
export type Lifecycle = 'PROPOSED' | 'ACTIVE' | 'SUPERSEDED' | 'ARCHIVED';
export type MapObjectives1 = string[];
export type ParentVersion = number | null;
export type PlanId = string;
export type PlanVersion1 = number;
export type RoleTasks = RoleTask[];
export type ScenarioOptions = string[];
export type SchemaVersion20 = '1.0';
export type SeriesIntent1 = string;
export type TimingWindowIds = string[];
export type WorkspaceId19 = string;
export type AssessmentStale = boolean;
export type AttachedScoutingFindings1 = AttachedScoutingFinding[];
export type AuthorKind1 = 'HUMAN' | 'SYSTEM';
export type ActingTeamId3 = string;
export type ChampionId4 = string;
export type Kind3 = 'PICK' | 'BAN';
export type Actions1 = AssessedDraftAction[];
export type Assignments1 = {
  [k: string]: PracticeSlot[];
} | null;
export type Assumption = string;
export type BranchId2 = 'primary' | 'substitute';
export type EvidenceIds1 = string[];
export type Label = string;
export type NextPool = string[];
export type PatchEffect = string;
export type PickId = string;
export type Fallback5 = string;
export type LineupConfirmedAt = string | null;
export type Reason3 = string;
export type Stale = boolean;
export type Status1 = 'POOL_FITS' | 'POOL_CONFLICT' | 'UNVERIFIED';
export type Branches = AssessedBranch[];
export type Cutoff1 = string;
export type GameNo2 = number;
export type Limitations = string[];
export type LineupConfirmedAt1 = string | null;
export type ManualDraft = boolean;
export type AvailableAt = string;
export type ChampionId5 = string;
export type Change = string;
export type CurrentReadyMs = number;
export type FromPatch = string;
export type PreviousReadyMs = number;
export type SourceId1 = string;
export type ToPatch = string;
export type PatchId1 = string;
/**
 * @maxItems 5
 */
export type AllySlots =
  | []
  | [BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot];
export type ChampionId6 = string;
export type Note = string;
export type Role6 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type BlueprintId = string;
export type EraId = string | null;
export type FallbackPlan1 = string;
export type FromPatch1 = string | null;
export type LeagueCohort = 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS' | 'ALL_TIER1';
export type LineupConfirmedAt2 = string | null;
export type Mode = 'NONE' | 'MANUAL_DRAFT' | 'WORKSPACE_SCOUTING';
/**
 * @maxItems 500
 */
export type PreparationExclusions = string[];
export type ScoutingTeamId = string | null;
/**
 * @maxItems 5
 */
export type Slots =
  | []
  | [BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot];
export type WorkspaceId20 = string | null;
export type PassportBasis = 'SUBMITTED_NOT_VERIFIED';
export type PatchId2 = string;
export type PickOrder1 = 'FIRST' | 'SECOND';
export type ReserveBasis = 'TWO_PICK_ALTERNATIVE' | 'STAFF_SELECTED' | 'SYNTHETIC_PLACEHOLDER';
export type ReserveFit = 'CONFIRMED' | 'MISMATCH' | 'UNVERIFIED';
export type RosterFit = 'CONFIRMED' | 'MISMATCH' | 'UNVERIFIED';
export type Scope = 'PERSONAL' | 'TEAM';
export type SourceBlueprintId = string | null;
export type SourceVersion = number | null;
export type DamageAdAvgPct = number | null;
export type DamageApAvgPct = number | null;
export type DamageProfileLabel = 'BALANCED' | 'HEAVY_AD' | 'HEAVY_AP' | 'UNKNOWN';
export type DdragonBuild = string | null;
export type DisengageMax = number | null;
export type EngageAvg = number | null;
export type EngageMax = number | null;
export type EvaluatedSlots = number;
export type Code =
  | 'NO_RELIABLE_ENGAGE'
  | 'SINGLE_DAMAGE_PROFILE_HEAVY_AP'
  | 'SINGLE_DAMAGE_PROFILE_HEAVY_AD'
  | 'LOW_WAVECLEAR_DEFENSE'
  | 'LOW_DISENGAGE_PEEL'
  | 'MISSING_STRUCTURAL_DATA';
export type RemediationHint = string;
export type Severity = 'INFO' | 'WARNING';
export type Summary1 = string;
export type Gaps = StructuralGap[];
export type PassportBasis1 = 'DDRAGON_DETERMINISTIC_STRUCTURAL';
export type StructuralCoverageCount = number;
export type Title = string;
export type Version = number;
export type WinCondition2 = string;
export type PoolBasis = 'OFFICIAL_VERIFIED' | 'PATCH_POOL_MINUS_FEARLESS';
export type PoolBasisCaveats = string[];
export type RulesetId1 = string;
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
export type SourceId2 = string;
export type AttachedScoutingFindings2 = AttachedScoutingFinding[];
export type Briefs = BriefSnapshot[];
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
export type Reason4 = string;
export type PlanDiff = PlanDiffEntry[];
export type PlanId1 = string;
export type PriorPlanVersion = number;
export type ProposedByActorId = string;
export type ProposedPlanVersion = number;
export type SourceGameNo = number;
export type SourceMapId = string;
export type Status2 = 'PROPOSED' | 'ACTIVATED';
export type TargetGameNo = number;
export type CarriedNotes = MapNote[];
export type AsOf1 = string;
export type AvailabilityBasis = string;
export type BranchId3 = string;
export type CursorGameMs1 = number | null;
export type DatasetVersion = string | null;
export type FeatureSetVersion = string | null;
export type GameNo3 = number;
export type GenerationId = string;
export type HistoryCutoff = string;
export type MapId = string | null;
export type Mode1 =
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
export type PatchId3 = string | null;
export type Kind4 = 'TEAM' | 'OBSERVER';
export type TeamId1 = string | null;
export type PlanId2 = string | null;
export type PlanVersion2 = number | null;
export type PolicyId = string;
export type PolicyVersion = number;
export type ReplaySessionId = string | null;
export type RulesetId2 = string;
export type SchemaVersion21 = '1.0';
export type SeriesContextId = string;
export type SeriesContextVersion = number;
export type SeriesId = string;
export type SnapshotHash = string;
export type StateId = string;
export type StateVersion = number;
export type VisibilityScope = string;
export type WorkspaceId21 = string;
export type Actions2 = DraftActionView[];
export type Bans1 = string[];
export type Complete1 = boolean;
export type DraftId1 = string;
export type DraftVersion1 = number;
export type Locked1 = boolean;
export type Pool1 = ChampionView[];
export type ChampionId7 = string;
export type AvailableGames = number;
export type EligibleGames = number;
export type GameIds1 = string[];
export type GameNo4 = number;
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
export type PatchId4 = string;
export type RulesetId3 = string;
export type SourceId3 = string;
export type MapNotes = MapNote[];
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
export type SchemaVersion22 = '1.0';
export type Status3 = 'OK' | 'DESCRIPTIVE_ONLY' | 'NO_RECOMMENDATION';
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
export type MapObjectives2 = string[];
export type ParentVersion1 = number | null;
export type PlanId3 = string;
export type PlanVersion3 = number;
export type RoleTasks1 = RoleTask[];
export type ScenarioOptions1 = string[];
export type SchemaVersion23 = '1.0';
export type SeriesIntent2 = string;
export type TimingWindowIds1 = string[];
export type Title1 = string;
export type WorkspaceId22 = string;
export type ActionBasis = ('PLAN_DERIVED' | 'DETERMINISTIC_RULE' | 'MODEL_DERIVED') | null;
export type ActionText = string;
export type CoachResponse = 'PENDING' | 'ACKNOWLEDGED' | 'ACCEPTED' | 'DEFERRED' | 'REJECTED';
export type CreatedCursorGameMs = number | null;
export type EarliestGameMs = number | null;
export type ExecutionStatus = 'UNKNOWN' | 'COACH_OBSERVED';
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
export type PlanVersion4 = number | null;
export type Prerequisites1 = Condition1[];
export type RecommendationId1 = string;
export type Revision = number;
export type SchemaVersion24 = '1.0';
export type SupersedesId = string | null;
export type TimingWindowIds2 = string[];
export type UncertaintySummary = string;
export type WithdrawalReason = string | null;
export type Revision1 = number;
export type WithdrawalReason1 = string | null;
export type Recommendations = RecommendationView[];
export type AtEnd = boolean;
export type GameMs3 = number;
export type Label4 = string;
export type Checkpoints = ReplayCheckpoint[];
export type CursorGameMs2 = number;
export type MissingReason1 = string | null;
export type Value3 = boolean | null;
export type MaxGameMs = number;
export type OutcomeAvailable = boolean;
export type AvailableGameMs = number;
export type EventId = string;
export type GameNo5 = number;
export type WinnerTeamId2 = string;
export type AvailableGameMs1 = number;
export type EventId1 = string;
export type GameMs4 = number;
export type Label5 = string;
export type RevealedEvents = RevealedEventView[];
export type SessionId = string;
export type AcceptedOptions = number;
export type GameNo6 = number;
export type Lessons = string[];
export type MapId1 = string;
export type NextPool1 = string[] | null;
export type ObservedExecutions = number | null;
export type Summary2 = string;
export type WinnerTeamId3 = string;
export type After1 = string;
export type Basis2 = 'CONFIRMED_HISTORY' | 'COACH_EDIT' | 'AVAILABLE_CANDIDATE';
export type Before1 = string;
export type EvidenceIds8 = string[];
export type Field1 = string;
export type Reason5 = string;
export type Changes = RevisionChange[];
export type GameNo7 = number;
export type NextPool2 = string[];
export type PreviousBranchId = 'primary' | 'substitute';
export type PreviousPick = string;
export type PriorPlanVersion1 = number;
export type SelectedPick = string | null;
export type SpentEvidenceIds = string[];
export type ConfirmedAt = string;
export type ConfirmedBy = string;
export type GameNo8 = number;
/**
 * @minItems 5
 * @maxItems 5
 */
export type StarterIds3 = [string, string, string, string, string];
export type Lineups = LineupRecord[];
export type Players2 = RosterPlayer[];
export type Status4 = 'NOT_CONFIRMED' | 'POOL_FITS' | 'POOL_CONFLICT';
export type HistoryBanRestriction = 'NONE';
export type HistoryPickRestriction = 'BOTH_TEAMS';
export type Label6 = string;
export type Provenance = 'SYNTHETIC_FIXTURE' | 'CUSTOM_SIMULATION' | 'OFFICIAL_SOURCE';
export type RulesetId4 = string;
export type SchemaVersion25 = '1.0';
export type RestoredAt = string | null;
export type SavedAt = string;
export type SuccessorId = string;
export type Bans2 = string[] | null;
export type BlueTeamId4 = string | null;
export type ConfirmedAt1 = string;
export type Corrections = ResultCorrection[];
export type GameNo9 = number;
export type HistoryBasis = 'STAFF_ATTESTED' | null;
export type MapId2 = string;
export type WinnerTeamId4 = string;
export type CompletedMaps = CompletedMapView[];
export type FixtureId1 = string;
export type GameNo10 = number;
export type Label7 = string;
export type MaxGames1 = number;
export type Origin1 = 'SYNTHETIC' | 'MANUAL' | 'GRID_IMPORT';
export type PracticeSourceId = string | null;
export type ReachableGames = number[];
export type ResetFrom = string | null;
export type ResultCorrections = ResultCorrection[];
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
export type GameNo11 = number;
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
export type RulesetId5 = string | null;
export type SeriesContextVersion1 = number;
export type StartGameNo = number;
export type TeamIds = string[];
export type WinsRequired1 = number;
export type ActionId2 = string;
export type ActorId1 = string;
export type ContextHash4 = string;
export type DecisionState = 'CONFIRMED' | 'CORRECTED' | 'REVOKED' | 'OBSERVED';
export type Kind11 =
  | 'DRAFT_ACTION'
  | 'DRAFT_CORRECTION'
  | 'PLAN_ACTIVATION'
  | 'ROLE_TASK_BATCH'
  | 'BRIEF_ISSUED'
  | 'BRIEF_REVOKED'
  | 'RESULT_RECORDED'
  | 'RESULT_CORRECTED'
  | 'EXECUTION_OBSERVED';
export type MapNo4 = number;
export type ParentActionId = string | null;
export type RecordedAt1 = string;
export type SourceRevision = number;
export type Summary3 = string;
export type StaffActionHistory = StaffActionHistoryEntry[];
export type Stage = 'DRAFT' | 'PLAN' | 'REPLAY' | 'REVIEW' | 'COMPLETE';
export type Synthetic1 = boolean;
export type ClockBasis1 = 'GAME' | 'WALL' | 'CONTEXT';
export type ClosingConditions = Condition1[];
export type EarliestGameMs1 = number | null;
export type EvidenceIds9 = string[];
export type ExpiryCondition = string;
export type Fallback6 = string;
export type Goal2 = string;
export type LatestGameMs1 = number | null;
export type LatestStartGameMs = number | null;
export type ClockBasis2 = 'GAME' | 'WALL' | 'CONTEXT';
export type Condition2 = string;
export type GameMs5 = number | null;
export type OpeningConditions = Condition1[];
export type PlanId5 = string;
export type PlanVersion5 = number;
export type PreparationLeadTime = number;
export type Prerequisites2 = Condition1[];
export type SchemaVersion26 = '1.0';
export type Status5 = 'NOT_STARTED' | 'OPEN' | 'CLOSED' | 'INVALIDATED' | 'UNKNOWN';
export type StatusReason = string | null;
export type WindowId = string;
export type WorkspaceId23 = string;
export type GameNo12 = number;
export type Label8 = string;
export type PatchId5 = string | null;
export type SavedAt1 = string;
export type Score1 = string;
export type Stage1 = string;
export type Status6 = 'BACKUP' | 'ACTIVE' | 'RESTORED';
export type WorkspaceId24 = string;
export type Entries = SeriesHistoryItem[];
export type HasMore = boolean;
export type GameNo13 = number;
export type Label9 = string;
export type PatchId6 = string | null;
export type SavedAt2 = string;
export type Score2 = string;
export type Stage2 = string;
export type StateVersion1 = number;
export type WorkspaceId25 = string;
export type Entries1 = PracticeSeriesItem[];
export type FixtureId2 = string;
export type GameNo14 = number;
export type IsPractice = boolean;
export type Label10 = string;
export type MaxGames3 = number;
export type Origin2 = 'MANUAL' | 'SYNTHETIC';
export type PatchId7 = string | null;
export type Restored = boolean;
export type SavedAt3 = string;
export type Score3 = string;
export type Stage3 = string;
export type StateVersion2 = number;
export type WorkspaceId26 = string;
export type Entries2 = SavedSeriesItem[];
export type HasMore1 = boolean;
export type ChampionId8 = string;
export type Name2 = string;
export type Champions = FixtureChampion[];
export type Description2 = string;
export type DraftSteps = number;
export type FixtureId3 = string;
export type Label11 = string;
export type SchemaVersion27 = '1.0';
export type Synthetic2 = true;
export type Teams1 = TeamView[];
export type Id = string;
export type ImageUrl = string;
export type Key = string;
export type Name3 = string;
export type Champions1 = CatalogChampion[];
export type CheckedAt = string | null;
export type Locale = string;
export type Scope1 = 'current' | 'historical';
export type Status7 = 'ready' | 'stale' | 'unavailable' | 'unknown_patch';
export type Version1 = string | null;
export type Cutoff6 = string;
export type Mode2 = string | null;
export type NotesRevision = string | null;
export type OfficialLabel = string | null;
export type Scope2 = 'PUBLIC_PATCH' | 'TOURNAMENT_STAGE';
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
export type ChampionId9 = string;
export type ChampionKey = string;
export type EvidenceId = string;
export type Mode3 = string;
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
export type Reason6 = string | null;
export type Status8 = 'VERIFIED' | 'PENDING';
export type Availability = 'VIRTUAL_FILE_ORDER';
export type CheckpointCount = number;
export type ContextHash5 = string;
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
export type Kind12 = 'pick' | 'ban';
export type Sequence = number;
export type Side1 = 'blue' | 'red';
export type Team = string;
export type Draft = ObservedDraftAction[];
export type DragonObservation = ('UNCONFIRMED' | 'CONFIRMED') | null;
export type FileLine = number;
export type MapNumber = number;
export type Phase4 = 'PREGAME' | 'IN_GAME' | 'FINISHED' | 'UNKNOWN';
export type PreviousMapDraft = ObservedDraftAction[];
export type Name4 = string | null;
export type ObservedMoney = number | null;
export type Side2 = ('blue' | 'red') | null;
export type Teams2 = ObservedTeam[];
export type Winner = string | null;
export type Generation = number;
export type OfficialPool = 'ABSTAIN_RULES_AND_UNIVERSE_UNVERIFIED';
export type Perspective1 = 'RETROSPECTIVE_OBSERVER';
export type SchemaVersion28 = '1.0';
export type SessionId1 = string;
export type SourceFileSha256 = string;
export type SourceRevision1 = string;
export type TeamVisibility = 'UNVERIFIED';
export type Version2 = number;
export type Command1 = 'seek' | 'reset';
export type ContextHash6 = string;
export type Cursor1 = number;
export type ExpectedVersion = number;
export type IdempotencyKey20 = string;
export type SchemaVersion29 = '1.0';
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
export type Mode4 = ('LOOPFEED' | 'DELAYED_ANALYSIS') | null;
export type Revision3 = number;
export type SchemaVersion30 = '1.0';
export type SeriesId2 = string | null;
export type Finished = boolean;
export type GamesObserved = number;
export type Started = boolean;
export type Kills = number | null;
export type Name5 = string | null;
export type Score4 = number | null;
export type TeamId3 = string;
export type Teams3 = DelayedSeriesTeam[];
export type Status9 = 'disabled' | 'key_missing' | 'waiting' | 'ready' | 'stale' | 'unavailable';
export type Source3 = 'SYNTHETIC' | 'HISTORICAL';
export type Command2 = 'play' | 'pause' | 'speed_1' | 'speed_2' | 'earlier_cutoff' | 'later_cutoff';
export type Availability1 = 'VIRTUAL_FILE_ORDER';
export type Cursor2 = number;
export type Error = string | null;
export type Mode5 = 'REPLAY';
export type ObjectiveReview = boolean;
export type Perspective2 = 'FICTIONAL_OBSERVER' | 'RETROSPECTIVE_OBSERVER';
export type ReplayWarnings = string[];
export type SessionId2 = string;
export type Source4 = 'SYNTHETIC' | 'HISTORICAL';
export type SourceFileSha2561 = string;
export type SourceRevision2 = string;
export type Speed = 1 | 2;
export type Status10 = 'PAUSED' | 'PLAYING' | 'EOF' | 'ERROR';
export type DefaultAsOf = string;
export type EarliestRelease = string | null;
export type EmbargoHours = 24;
export type LatestRelease = string | null;
export type ModelAdmission = 'MODEL_NOT_ADMITTED';
export type Patches = string[];
export type SchemaVersion31 = '1.0';
export type SourceMode1 = 'LOCAL_GRID_ARCHIVE' | 'LEAGUEPEDIA_ARCHIVE' | 'SYNTHETIC_FIXTURE';
export type Synthetic3 = boolean;
export type EarliestRelease1 = string | null;
export type LatestRelease1 = string | null;
export type MapCount = number;
export type Name6 = string;
export type Patches1 = string[];
export type SeriesCount = number;
export type TeamId4 = string;
export type Teams4 = ScoutingTeamSummary[];
export type AdjustedPValue = number | null;
export type Axis1 =
  'ROLE_POOL_BLIND' | 'OBJECTIVE_TRADEOFF' | 'RIVER_ENTRY_PROXY' | 'SERIES_ADAPTATION';
export type Caveat = string;
export type Cutoff7 = string;
export type Denominator2 = number;
export type EvidenceBasis3 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY' | 'OBSERVED_DRAFT';
export type FindingId1 = string;
export type SuggestedAssumption = string;
export type Summary4 = string;
export type Title2 = string;
export type Visibility1 = 'OBSERVER_OBJECTIVE' | 'TEAM_VISION_UNKNOWN' | 'PUBLIC_DRAFT';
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
export type EvidenceBasis5 = 'OBSERVED_OBJECTIVE' | 'OBSERVED_DRAFT';
export type QuarantinedPicks = number;
export type ResolvedPicks = number;
export type ResolvedPicks1 = number;
export type Role7 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type ChampionName = string;
export type Count1 = number;
export type Share = number;
export type TopChampions = ChampionFrequency[];
export type Roles = RolePoolEntry[];
export type TopBansAgainst = ChampionFrequency[];
export type TopTeamBans = ChampionFrequency[];
export type TotalPicks = number;
export type UnresolvedPicks = number;
export type SchemaVersion32 = '1.0';
export type Ban = string;
export type Count2 = number;
export type Maps = number;
export type Pick = string;
export type AfterBan = BanFollowUp[];
export type ChampionsTested = number;
export type ChampionName1 = string;
export type KPicked = number;
export type NOpen = number;
export type UnknownCount = number;
export type Wilson951 = number[] | null;
export type Comparisons = AccessComparison[];
export type CompleteDraftMaps = number;
export type CompleteDraftSeries = number;
export type EvidenceBasis6 = 'OBSERVED_DRAFT';
export type BanActions = number;
export type GameNumber1 = number;
export type Maps1 = number;
export type B1First = number;
export type B1Open = number;
export type B1Picked = number;
export type Banned = number;
export type ChampionName2 = string;
export type FirstTeamPick = number;
export type OpenMaps = number;
export type PickedWhenOpen = number;
export type PriorPick = number;
export type Taken = number;
export type Unknown1 = number;
export type OpeningAccess = OpeningAccess1[];
export type PickActions = number;
export type ActualPicks = string[];
export type EarlierMaps = number;
export type FrequentPicks = string[];
export type ReleasedAt1 = string;
export type Series = number;
export type TopBans = ChampionFrequency[];
export type Banned1 = number;
export type PriorPick1 = number;
export type Taken1 = number;
export type ChampionName3 = string;
export type Count3 = number;
export type FirstTurnK = number;
export type KPicked1 = number;
export type NOpen1 = number;
export type NTotal = number;
export type PickWhenOpenRate = number | null;
export type Share1 = number;
export type UnknownCount1 = number;
export type TopPicks = ChampionPriority[];
export type Games2 = SeriesGameDraftSummary[];
export type PairedSeriesCount = number;
export type SourceMode2 = 'LOCAL_GRID_ARCHIVE' | 'LEAGUEPEDIA_ARCHIVE' | 'SYNTHETIC_FIXTURE';
export type Caveat1 = string;
export type EvidenceBasis7 = 'OBSERVER_SPATIAL_PROXY';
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
export type ChampionId10 = string;
export type ChampionName4 = string;
export type Probability1 = number;
export type Rank = number;
export type RiotCatalogImageUrl = string | null;
export type Candidates = DraftRangeCandidate[];
export type ContextHash7 = string;
export type DraftId2 = string;
export type DraftVersion2 = number;
export type EffectiveReleaseCutoff1 = string;
export type EmbargoHours2 = 24;
export type AssignmentCount = number;
export type EntropyBits = number;
export type Basis3 = 'PLAYER_CHAMPION' | 'PLAYER' | 'CHAMPION' | 'UNKNOWN';
export type ChampionId11 = string;
export type ChampionName5 = string;
export type ResolvedRole = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
export type Status11 = 'RESOLVED' | 'FLEX_AMBIGUOUS' | 'UNKNOWN';
export type Picks3 = FlexPickMarginal[];
export type Side4 = 'BLUE' | 'RED' | 'UNKNOWN';
export type Status12 = 'RESOLVED' | 'FLEX_AMBIGUOUS' | 'UNKNOWN';
export type TeamId6 = string;
export type TeamName2 = string;
export type TopAssignmentProbability = number | null;
export type UnassignedMass = number;
export type FlexByTeam = TeamFlexAssignment[];
export type GameNo15 = number;
export type LegalPoolSize = number;
export type Limitations4 = string[];
export type Estimate1 = null;
export type Message1 = string;
export type ReasonCode = 'KR_GRID_03_AWAITING_SEALED_HOLDOUT';
export type ServingAdmission = 'MODEL_NOT_ADMITTED';
export type Status13 = 'ABSTAIN';
export type ModelId1 = 'M02_L2_cond';
export type ModelWeightsSha256 = string | null;
export type OtherCount = number;
export type OtherMass = number | null;
export type PatchId8 = string | null;
export type Phase5 = string | null;
export type PoolBasis2 = 'OFFICIAL_VERIFIED' | 'PATCH_POOL_MINUS_FEARLESS';
export type PoolBasisCaveats2 = string[];
export type ProbabilitySum = number | null;
export type RegimeAdmissionStatus =
  'SAME_REGIME' | 'MODEL_NOT_ADMITTED_NEW_REGIME' | 'OUT_OF_DOMAIN';
export type SchemaVersion33 = '1.0';
export type ServingAdmission1 = 'MODEL_NOT_ADMITTED';
export type ShadowStatus = 'OFFLINE_PROSPECTIVE_CANDIDATE_PENDING_G0_G8';
export type SourceMode3 = 'LOCAL_GRID_ARCHIVE' | 'LEAGUEPEDIA_ARCHIVE' | 'SYNTHETIC_FIXTURE';
export type Status14 =
  'ACTIVE_TURN' | 'DRAFT_COMPLETE' | 'PRIORITY_UNRESOLVED' | 'EMPTY_LEGAL_POOL' | 'REGIME_WITHHELD';
export type Synthetic5 = boolean;
export type TopK = number;
export type Turn = number | null;
export type WorkspaceId27 = string;
export type ChangedPrerequisite = string | null;
export type Consequence = string;
export type EarliestGameMs2 = number | null;
export type EvidenceBasis8 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type Fallback7 = string;
export type LatestFeasibleStartMs = number | null;
export type ObjectiveName = string;
export type PlanId6 = string | null;
export type PlanVersion6 = number | null;
export type PreparationLeadTimeMs = number | null;
export type Detail = string;
export type EvidenceBasis9 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type EvidenceIds10 = string[];
export type Label12 = string;
export type ObservedAtSeconds = number | null;
export type PrerequisiteId = string;
export type ReasonCode1 = string | null;
export type RequiredForWindow = boolean;
export type Satisfied = boolean;
export type Status15 = 'SATISFIED' | 'UNMET' | 'UNKNOWN';
export type VisibilityBasis = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type Prerequisites3 = MonitorPrerequisite[];
export type ReadyDeadlineMs = number | null;
export type RecommendationLifecycle = 'ACTIVE' | 'REVOKED' | 'SUPERSEDED' | 'EXPIRED';
export type Status16 = 'NOT_STARTED' | 'OPEN' | 'CLOSED' | 'INVALIDATED' | 'UNKNOWN';
export type StatusReason1 = string;
export type VisibilityBasis1 = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type WindowId1 = string;
export type AsOfSeconds = number;
export type AvailabilityBasis1 = string;
export type BranchId7 = string;
export type ContextHash8 = string;
export type DetailStepSeconds = 2;
export type GameNo16 = number;
export type IncludeCorrection = boolean;
export type Limitations5 = string[];
export type Estimate2 = null;
export type Message2 = string;
export type ReasonCode2 = 'M08_MODEL_NOT_ADMITTED';
export type ServingAdmission2 = 'MODEL_NOT_ADMITTED';
export type Status17 = 'ABSTAIN';
export type MapId3 = string;
export type AlternativeId2 = string;
export type EvidenceBasis10 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type EvidenceIds11 = string[];
export type Label13 = string;
export type ProposedFallback = string;
export type ProposedObjectiveFocus = string;
export type ProposedPrerequisiteThreshold = string;
export type Rationale = string;
export type AdaptationAlternatives = AdaptationAlternative[];
export type AvailabilityBasis2 = string;
export type ChangedPrerequisite1 = string;
export type Consequence1 = string;
export type EvidenceBasis11 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type Fallback8 = string;
export type GameClockSeconds = number;
export type ArrivedAtSeconds = number;
export type CorrectedPrerequisiteStatus = 'SATISFIED' | 'UNMET' | 'UNKNOWN';
export type CorrectionId1 = string;
export type ImpactSummary = string;
export type ReasonCode3 = string;
export type RevertedEventId = string;
export type SourceCursor = number;
export type ViewKind = 'CORRECTED_RECONSTRUCTION';
export type LatestFeasibleStartMs1 = number | null;
export type MarkId2 = string;
export type ChangedPrerequisite2 = string;
export type EvidenceBasis12 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type EvidenceIds12 = string[];
export type GameClockSeconds1 = number;
export type PrerequisiteStatus = 'SATISFIED' | 'UNMET' | 'UNKNOWN';
export type SourceCursor1 = number;
export type Summary5 = string;
export type ViewKind1 = 'AS_KNOWN_THEN';
export type VisibilityBasis2 = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type WindowStatus = 'NOT_STARTED' | 'OPEN' | 'CLOSED' | 'INVALIDATED' | 'UNKNOWN';
export type PlanId7 = string | null;
export type PlanVersion7 = number | null;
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
export type EvidenceBasis13 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type Reason7 = string | null;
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
export type SchemaVersion34 = '1.0';
export type ScrimAdmissionStatus = 'SCRIM_FEED_NOT_PROVISIONED';
export type SourceMode4 = 'SYNTHETIC_FIXTURE' | 'LOCAL_GRID_ARCHIVE' | 'MANUAL_NO_TELEMETRY';
export type Synthetic6 = boolean;
export type WorkspaceId28 = string;
export type ContextHash9 = string;
export type EndSeconds = number;
export type EvidenceBasis14 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
export type FrameCount = number;
export type EvidenceBasis15 = 'OBSERVED_OBJECTIVE' | 'OBSERVER_SPATIAL_PROXY';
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
export type Role8 = string | null;
export type Sector = string | null;
export type TeamSide = 'ALLY' | 'ENEMY';
export type VisionScore = number | null;
export type X1 = number | null;
export type Y1 = number | null;
export type Players3 = MonitorDetailPlayer[];
export type Reason8 = string | null;
export type Seconds1 = number;
export type VisibilityBasis5 = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type Frames = MonitorDetailFrame[];
export type GameNo17 = number;
export type MapId4 = string;
export type MaxSpanSeconds = 120;
export type RedactedObserverFields1 = string[];
export type SchemaVersion35 = '1.0';
export type SourceMode5 = 'SYNTHETIC_FIXTURE' | 'LOCAL_GRID_ARCHIVE' | 'MANUAL_NO_TELEMETRY';
export type StartSeconds = number;
export type StepSeconds = 2;
export type Synthetic7 = boolean;
export type VisibilityBasis6 = 'TEAM_VISION_UNKNOWN' | 'OBSERVER_ONLY_REDACTED';
export type WorkspaceId29 = string;
export type Token = string;
export type AllowedOperations = string[];
export type AuthMode = 'LOCAL_LOOPBACK' | 'SHARED_STAFF' | 'ACCOUNTS_OIDC_EMAIL' | 'HOSTED_TEAM';
export type Authenticated = boolean;
export type Email = string | null;
export type EmailRegistrationEnabled = boolean;
export type AsOf4 = string;
export type FirstTurnK1 = number;
export type KPicked2 = number;
export type Maps2 = number;
export type NOpen2 = number;
export type Picked = number;
export type GoogleOidcEnabled = boolean;
export type Grants = string[];
export type Role9 = 'COACH' | 'ANALYST' | 'VIEWER';
export type TeamId7 = string;
export type Memberships = TeamMembershipView[];
export type ActorId2 = string;
export type DisplayName1 = string;
export type Role10 = ('COACH' | 'ANALYST' | 'VIEWER') | null;
export type TeamId8 = string | null;
export type PublicFreeTierEnabled = boolean;
export type SchemaVersion36 = '1.0';
export type UserId = string | null;
export type Email1 = string;
export type Password = string;
export type DisplayName2 = string | null;
export type Email2 = string;
export type Password1 = string;
export type TeamId9 = string | null;
export type DisplayName3 = string | null;
export type Password2 = string;
export type Ticket = string;
export type Email3 = string;
export type AllSessions = boolean;
export type SessionId3 = string | null;
export type Ok = boolean;
export type CreatedAt = string;
export type Current = boolean;
export type ExpiresAt = string;
export type Role11 = ('COACH' | 'ANALYST' | 'VIEWER') | null;
export type SessionId4 = string;
export type TeamId10 = string;
export type Sessions = HostedSessionView[];
export type Email4 = string;
export type Grants1 = ('EXPORT_STAFF' | 'EXPORT_PLAYERS' | 'MEMBERSHIP_ADMIN')[];
export type Role12 = ('COACH' | 'ANALYST' | 'VIEWER') | null;
export type Email5 = string;
export type ExpiresAt1 = string;
export type Grants2 = ('EXPORT_STAFF' | 'EXPORT_PLAYERS' | 'MEMBERSHIP_ADMIN')[];
export type Role13 = ('COACH' | 'ANALYST' | 'VIEWER') | null;
export type Status18 = 'PENDING' | 'ACCEPTED' | 'EXPIRED' | 'REPLACED' | 'CANCELLED';
export type TeamId11 = string;
export type TicketId = string;
export type ExpectedRevision = number;
export type Grants3 = ('EXPORT_STAFF' | 'EXPORT_PLAYERS' | 'MEMBERSHIP_ADMIN')[] | null;
export type Role14 = ('COACH' | 'ANALYST' | 'VIEWER') | null;
export type Status19 = ('ACTIVE' | 'SUSPENDED' | 'REMOVED') | null;
export type DisplayName4 = string;
export type Email6 = string;
export type Grants4 = ('EXPORT_STAFF' | 'EXPORT_PLAYERS' | 'MEMBERSHIP_ADMIN')[];
export type MemberId = string;
export type Revision4 = number;
export type Role15 = ('COACH' | 'ANALYST' | 'VIEWER') | null;
export type Status20 = 'ACTIVE' | 'SUSPENDED' | 'REMOVED';
export type TeamId12 = string;
export type UserId1 = string;
export type Members = HostedMemberView[];
export type TeamId13 = string;
export type AuthorizationUrl = string;
export type State = string;
/**
 * @maxItems 5
 */
export type AllySlots1 =
  | []
  | [BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot];
export type AuthorDisplayName = string;
export type AuthorUserId = string;
export type BlueprintId1 = string;
export type CreatedAtUtc = string;
export type EraId1 = string | null;
export type FallbackPlan2 = string;
export type FromPatch2 = string | null;
export type LeagueCohort1 = 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS' | 'ALL_TIER1';
export type LinkedWorkspaceId = string | null;
export type OwnerTeamId = string | null;
export type OwnerUserId = string;
export type PatchId9 = string;
export type Scope3 = 'PERSONAL' | 'TEAM';
export type SourceBlueprintId1 = string | null;
export type SourceVersion1 = number | null;
export type Status21 = 'DRAFT' | 'PROPOSED' | 'APPROVED' | 'ARCHIVED';
export type Title3 = string;
export type UpdatedAtUtc = string;
export type Version3 = number;
export type WinCondition3 = string;
export type Blueprints = PlaybookBlueprintView[];
/**
 * @maxItems 5
 */
export type AllySlots2 =
  | []
  | [BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot];
export type Approve = boolean;
export type EraId2 = string | null;
export type FallbackPlan3 = string;
export type FromPatch3 = string | null;
export type LeagueCohort2 = 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS' | 'ALL_TIER1';
export type PatchId10 = string;
export type Scope4 = 'PERSONAL' | 'TEAM';
export type Title4 = string;
export type WinCondition4 = string;
export type AllySlots3 =
  | []
  | [BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | null;
export type EraId3 = string | null;
export type ExpectedVersion1 = number;
export type FallbackPlan4 = string | null;
export type FromPatch4 = string | null;
export type LeagueCohort3 = ('LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS' | 'ALL_TIER1') | null;
export type PatchId11 = string | null;
export type Title5 = string | null;
export type WinCondition5 = string | null;
export type ExpectedVersion2 = number;
export type ExpectedVersion3 = number | null;
export type Approve1 = boolean;
export type ExpectedVersion4 = number | null;
export type ExpectedStateVersion19 = number | null;
export type ExpectedVersion5 = number;
export type PickOrder2 = 'FIRST' | 'SECOND';
export type ReservePick1 = string | null;
export type WorkspaceId30 = string;
export type AsOfSeconds1 = number | null;
export type ExpectedStateVersion20 = number;
export type Focus = 'AUTO' | 'DRAFT_BRANCH' | 'TIMING_WINDOW' | 'SCOUTING' | 'REVIEW_ADAPTATION';
export type IncludeCorrection1 = boolean;
export type Question = string;
export type SchemaVersion37 = '1.0';
export type AbstainReasonCodes = string[];
export type ActionBasis2 = 'PLAN_DERIVED' | 'DETERMINISTIC_RULE' | 'NONE';
export type AnswerId = string;
export type BranchId8 = string;
export type AsOf5 = string;
export type CitationId = string;
export type EvidenceBasis16 =
  | 'OBSERVED_OBJECTIVE'
  | 'OBSERVED_DRAFT'
  | 'OBSERVER_SPATIAL_PROXY'
  | 'MODEL_ESTIMATE'
  | 'PLAN_FACT';
export type EvidenceId1 = string;
export type PoolBasis3 = ('OFFICIAL_VERIFIED' | 'PATCH_POOL_MINUS_FEARLESS') | null;
export type SourceModule = 'DRAFT_RANGE' | 'SCOUTING' | 'PLAN_MONITOR' | 'ASSESSMENT' | 'WORKSPACE';
export type Summary6 = string;
export type VisibilityBasis7 = string;
export type Citations = AgentCitation[];
export type CoachAuthorityNotice = string;
export type EvidenceIds13 = string[];
export type GameNo18 = number;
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
export type SchemaVersion38 = '1.0';
export type Alternative = string;
export type AvailableOption = string;
export type ConditionOrDeadline = string;
export type PlanImpact = string;
export type UnknownsAndLimitations = string;
export type WhatChanged = string;
export type ServingAdmission3 = 'MODEL_NOT_ADMITTED';
export type Stage4 = 'DRAFT' | 'PLAN' | 'REPLAY' | 'REVIEW' | 'COMPLETE';
export type StateVersion3 = number;
export type Status22 =
  'ANSWERED' | 'ABSTAIN_UNSUPPORTED' | 'ABSTAIN_STALE_CONTEXT' | 'ABSTAIN_MISSING_EVIDENCE';
export type Summary7 = string;
export type FallbackUsed = boolean;
export type LanguageMode =
  'DETERMINISTIC_TEMPLATE' | 'REPHRASED_VERIFIED' | 'DETERMINISTIC_FALLBACK';
export type Passed = boolean;
export type RejectionReasons = string[];
export type VerifiedNumbers = string[];
export type WorkspaceId31 = string;
/**
 * @maxItems 5
 */
export type AllySlots4 =
  | []
  | [BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot]
  | [BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot, BlueprintSlot];
export type FromPatch5 = string | null;
export type League = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type Limit = number;
export type NextRole = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
export type OverrideScope = 'ALL' | 'PERSONAL' | 'TEAM' | 'NONE';
export type PoolWorkspaceId = string | null;
export type Search = string;
export type SortBy =
  'PRESENCE' | 'WIN_RATE' | 'BLIND_PICK' | 'SYNERGY' | 'STRUCTURAL_FIT' | 'COACH_COMFORT';
export type ToPatch1 = string | null;
/**
 * @maxItems 500
 */
export type UnavailableChampions = string[];
export type ActiveRole = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
export type AdmittedLeagues = string[];
export type Bans3 = number;
export type BlindPicks1 = number;
export type BlindRate = number | null;
export type ChampionId12 = string;
export type AuthorDisplayName1 = string;
export type AuthorUserId1 = string;
export type ChampionId13 = string;
export type CoachWeightDelta = number;
export type ComfortTier = 'SIGNATURE' | 'COMFORT' | 'PRACTICING' | 'AVOID';
export type Note1 = string;
export type OverrideId = string;
export type OwnerTeamId1 = string | null;
export type OwnerUserId1 = string;
export type PlayerLabel1 = string;
export type PlayerSlot = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type Scope5 = 'PERSONAL' | 'TEAM';
export type Source5 = 'COACH_OVERRIDE';
export type UpdatedAtUtc1 = string;
export type Games3 = number;
export type GapsClosed = string[];
export type GapsIntroduced = string[];
export type LaneDelta15MAvg = number | null;
export type LaneDelta15MN = number;
export type AllyId = string;
export type AllyRole = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type ChampionId14 = string;
export type Games4 = number;
export type LaneDelta15MAvg1 = number | null;
export type LaneDelta15MN1 = number;
export type OtherRole = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
export type PriorWeightM = number;
export type ShrunkWinRate = number | null;
export type SparseSupport1 = boolean;
export type Wilson952 = number[] | null;
export type Wins = number;
export type Matchups = ForgePair[];
export type ObjectiveScoreBasis = string;
export type PresenceRate = number | null;
export type PriorWeightM1 = number;
export type ResponsePicks1 = number;
export type ShrunkWinRate1 = number | null;
export type SparseSupport2 = boolean;
export type StructuralFit = number | null;
export type ChampionId15 = string;
export type DamageAdPct = number | null;
export type DamageApPct = number | null;
export type DdragonBuild1 = string;
export type DisengageScore = number;
export type EngageScore = number;
export type PatchId12 = string;
export type ProfileBasis = 'DDRAGON_DETERMINISTIC_STRUCTURAL';
export type RangeBand = 'MELEE' | 'SHORT' | 'MEDIUM' | 'LONG';
export type ScalingProfile = 'EARLY' | 'MID' | 'LATE' | 'BALANCED';
export type Tags = string[];
export type WaveclearBand = 'LOW' | 'MEDIUM' | 'HIGH';
export type Synergies = ForgePair[];
export type Wilson953 = number[] | null;
export type Wins1 = number;
export type Candidates1 = ForgeCandidate[];
export type CohortExclusionPolicy = 'TIER1_MAJOR_ONLY';
export type EvidenceBasis17 = 'DESCRIPTIVE_PRO_COHORT';
export type ExcludedScope = 'NON_TIER1_AND_ACADEMY_EXCLUDED';
export type AnchorReasons = string[];
export type ChampionId16 = string;
export type SinglePointOfFailure = boolean;
export type ChampionId17 = string;
export type Role16 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type Substitutes = ForgePick[];
export type FearlessResilience = FearlessResilience1[];
export type ActiveEraMatches = number;
export type ActiveResetPatch1 = string | null;
export type CrossesRegimeResetBoundary1 = boolean;
export type EffectiveFromPatch1 = string | null;
export type PreResetExcludedMatches = number;
export type PreResetMatches = number;
export type ToPatch2 = string | null;
export type Warnings2 = string[];
export type KbConfigured = boolean;
export type LicenseTags = string[];
export type Locked2 = ForgePick[];
export type AdmissionStatus = 'MODEL_NOT_ADMITTED' | 'MODEL_NOT_ADMITTED_NEW_REGIME';
export type Estimate3 = null;
export type ModelId2 = 'M04_factorized_comp';
export type Reason9 = string;
export type Matchups1 = ForgePair[];
export type PoolBasis5 = 'KB_EDITION' | 'LOCAL_CATALOG' | 'WORKSPACE_POOL' | 'SYNTHETIC_FIXTURE';
export type ScoutingPicks = string[];
export type SelectedCohort = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type SqliteSha256 = string | null;
export type Synergies1 = ForgePair[];
export type Synthetic8 = boolean;
export type TotalMatches = number;
export type UnavailableChampions1 = string[];
export type Universe = string[];
export type ChampionId18 = string;
export type CoachWeightDelta1 = number;
export type ComfortTier1 = 'SIGNATURE' | 'COMFORT' | 'PRACTICING' | 'AVOID';
export type Note2 = string;
export type PlayerLabel2 = string;
export type PlayerSlot1 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type Scope6 = 'PERSONAL' | 'TEAM';
export type Overrides = RosterComfortOverrideView[];
export type ActiveResetPatch2 = string | null;
export type AdmittedLeagues1 = string[];
export type AvailablePatches = string[];
export type BuiltAtUtc = string | null;
export type CohortExclusionPolicy1 = 'TIER1_MAJOR_ONLY';
export type Configured = boolean;
export type EvidenceBasis18 = 'DESCRIPTIVE_PRO_COHORT';
export type ExcludedScope1 = 'NON_TIER1_AND_ACADEMY_EXCLUDED';
export type LatestMatchUtc = string | null;
export type LicenseTags1 = string[];
export type SelectedCohort1 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type SqliteSha2561 = string | null;
export type StructuralChampionsCount = number;
export type Synthetic9 = boolean;
export type TotalMatches1 = number;
export type AdmittedLeagues2 = string[];
export type Bans4 = number;
export type BlindPicks2 = number;
export type BlindRate1 = number | null;
export type ChampionId19 = string;
export type Games5 = number;
export type LaneDelta15MAvg2 = number | null;
export type LaneDelta15MN2 = number;
export type PresenceRate1 = number | null;
export type PriorWeightM2 = number;
export type ResponsePicks2 = number;
export type ShrunkWinRate2 = number | null;
export type SparseSupport3 = boolean;
export type Wilson954 = number[] | null;
export type Wins2 = number;
export type Champions2 = KbChampion[];
export type CohortExclusionPolicy2 = 'TIER1_MAJOR_ONLY';
export type EvidenceBasis19 = 'DESCRIPTIVE_PRO_COHORT';
export type ExcludedScope2 = 'NON_TIER1_AND_ACADEMY_EXCLUDED';
export type LicenseTags2 = string[];
export type Role17 = 'ALL' | 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type SelectedCohort2 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type SqliteSha2562 = string | null;
export type Synthetic10 = boolean;
export type TotalMatches2 = number;
export type AdmittedLeagues3 = string[];
export type ChampionId20 = string;
export type CohortExclusionPolicy3 = 'TIER1_MAJOR_ONLY';
export type EvidenceBasis20 = 'DESCRIPTIVE_PRO_COHORT';
export type ExcludedScope3 = 'NON_TIER1_AND_ACADEMY_EXCLUDED';
export type LicenseTags3 = string[];
export type ChampionId21 = string;
export type Games6 = number;
export type LaneDelta15MAvg3 = number | null;
export type LaneDelta15MN3 = number;
export type PriorWeightM3 = number;
export type Role18 = 'ALL' | 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type ShrunkWinRate3 = number | null;
export type SparseSupport4 = boolean;
export type Wilson955 = number[] | null;
export type Wins3 = number;
export type Matchups2 = KbRelation[];
export type Role19 = 'ALL' | 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type SelectedCohort3 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type SqliteSha2563 = string | null;
export type Synergies2 = KbRelation[];
export type Synthetic11 = boolean;
export type TotalMatches3 = number;
export type AdmittedLeagues4 = string[];
export type CohortExclusionPolicy4 = 'TIER1_MAJOR_ONLY';
export type Configured1 = boolean;
export type LaneDelta15M = 'AVAILABLE_WHEN_OBSERVED';
export type LaneDelta7M = 'NOT_AVAILABLE_IN_KB';
export type ProStageBuildsRunes = 'NOT_AVAILABLE_IN_KB';
export type ScoreboardComp = 'AVAILABLE';
export type SoloqTopItemsRunes = 'SEPARATE_SOLOQ_COHORT';
export type EvidenceBasis21 = 'DESCRIPTIVE_PRO_COHORT';
export type ExcludedScope4 = 'NON_TIER1_AND_ACADEMY_EXCLUDED';
export type Lane = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT' | 'BOT_2V2' | 'MID_JGL_2V2';
export type LicenseTags4 = string[];
export type AllyChampions = string[];
export type EnemyChampions = string[];
export type EvidenceBasis22 = 'DESCRIPTIVE_PRO_COHORT';
export type Games7 = number;
export type LaneDelta15MAvg4 = number | null;
export type LaneDelta15MN4 = number;
export type PriorWeightM4 = number;
export type AllyComp = string[];
export type AllySide = 'BLUE' | 'RED';
export type BlueTeam = string | null;
export type EnemyComp = string[];
export type GameDateUtc = string;
export type LaneDelta15M1 = number | null;
export type League1 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type MatchId = string;
export type PatchId13 = string;
export type RedTeam = string | null;
export type Win = boolean;
export type SampleMatches = KbMatchupSampleMatch[];
export type ShrunkWinRate4 = number | null;
export type ChampionId22 = string;
export type EvidenceBasis23 = 'SOLOQ_EARLY_SIGNAL';
export type Games8 = number;
export type SourceCohort = 'PRO_PLAYER_SOLOQ';
export type TopItems = number[];
export type TopRunes = number[];
export type SoloqReference = KbMatchupSoloqReference[];
export type SourceCohort1 = 'PRO_STAGE';
export type SparseSupport5 = boolean;
export type Wilson956 = number[] | null;
export type Wins4 = number;
export type Matchups3 = KbMatchupEntry[];
export type Mode6 = '1v1' | '2v2';
export type SelectedCohort4 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type SourceCohort2 = 'PRO_STAGE';
export type SqliteSha2564 = string | null;
export type Synthetic12 = boolean;
export type TotalMatches4 = number;
export type AdmittedLeagues5 = string[];
export type AsOfReferenceUtc = string | null;
export type ChampionId23 = string;
export type DistinctPros = number;
export type FirstSeenOnPatch = string;
export type Games9 = number;
export type Last7DGames = number;
export type PriorWeightM5 = number;
export type ShrunkWinRate5 = number;
export type SparseSupport6 = boolean;
export type TopItems1 = number[];
export type TopRunes1 = number[];
export type UnverifiedAliasGames = number;
export type VerifiedGames = number;
export type Wilson957 = number[];
export type Wins5 = number;
export type Champions3 = SoloqChampion[];
export type CohortExclusionPolicy5 = 'TIER1_MAJOR_ONLY';
export type Configured2 = boolean;
export type EvidenceBasis24 = 'SOLOQ_EARLY_SIGNAL';
export type ExcludedRetiredGames = number;
export type ExcludedScope5 = 'NON_TIER1_AND_ACADEMY_EXCLUDED';
export type ExcludedUnverifiedAliasGames = number;
export type IncludeUnverifiedAliases = boolean;
export type ChampionId24 = string;
export type FirstSeenOnPatch1 = string;
export type Games10 = number;
export type Last7DGames1 = number;
export type League2 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type LinkStatus = 'VERIFIED_PRO_ACCOUNT' | 'UNVERIFIED_ALIAS';
export type PlayerName = string;
export type ProPlayerId = string;
export type Role20 = 'ALL' | 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type TeamId14 = string;
export type TopItems2 = number[];
export type TopRunes2 = number[];
export type VerificationSource = string;
export type VerifiedAtUtc = string | null;
export type Wins6 = number;
export type PocketPickAlerts = PocketPickAlert[];
export type RiotProductRegistrationStatus = 'NOT_VERIFIED_PRODUCTION_KEY_REQUIRED';
export type SelectedCohort5 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type SourceCohort3 = 'PRO_PLAYER_SOLOQ';
export type SqliteSha2565 = string | null;
export type Synthetic13 = boolean;
export type TotalSoloqGames = number;
export type TrackedUnverifiedAccounts = number;
export type TrackedVerifiedAccounts = number;
export type AllySide1 = 'BLUE' | 'RED';
export type Note3 = string;
export type OpponentLabel = string;
export type Payload = {
  [k: string]: unknown;
} | null;
export type RoflHeaderBase64 = string | null;
export type SourceFormat = 'ROFL_HEADER' | 'LCU_JSON' | 'GRID_SCRIM' | 'ORACLES_ELIXIR_CSV';
export type AllyTeamName = string;
export type ColumnMapping = {
  [k: string]: string;
} | null;
export type CsvText = string;
export type Note4 = string;
export type OpponentLabel1 = string;
export type PreviewOnly = boolean;
export type DetectedHeaders = string[];
export type DuplicateCount = number;
export type ImportedCount = number;
export type ChampionId25 = string;
export type Role21 = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
export type AllyPicks = ScrimPick[];
export type AllySide2 = 'BLUE' | 'RED';
export type AuthorDisplayName2 = string;
export type DraftId3 = string | null;
export type DraftOrderKnown = boolean;
export type DurationS = number | null;
export type EnemyPicks = ScrimPick[];
export type FileSha256 = string;
export type IngestedByUserId = string;
export type LiveScrimTelemetryStatus = 'SCRIM_FEED_NOT_PROVISIONED';
export type Note5 = string;
export type OpponentLabel2 = string;
export type Outcome = 'WIN' | 'LOSS';
export type OwnerTeamId2 = string;
export type PatchId14 = string;
export type PlayedAtUtc = string | null;
export type ScrimId = string;
export type SourceCohort4 = 'PRIVATE_CLUB_SCRIM';
export type SourceFormat1 = 'ROFL_HEADER' | 'LCU_JSON' | 'GRID_SCRIM' | 'ORACLES_ELIXIR_CSV';
export type Visibility3 = 'TEAM_PRIVATE';
export type ImportedScrims = ScrimMetadata[];
export type LiveScrimTelemetryStatus1 = 'SCRIM_FEED_NOT_PROVISIONED';
export type PreviewOnly1 = boolean;
export type QuarantinedCount = number;
export type Field2 = string;
export type GameId2 = string;
export type Reason10 = string;
export type RowNo = number;
export type QuarantinedRows = ScrimCsvQuarantineRow[];
export type SourceCohort5 = 'PRIVATE_CLUB_SCRIM';
export type TotalGamesSeen = number;
export type Visibility4 = 'TEAM_PRIVATE';
export type ChampionId26 = string;
export type Games11 = number;
export type PriorWeightM6 = number;
export type ShrunkWinRate6 = number;
export type SparseSupport7 = boolean;
export type Wilson958 = number[];
export type Wins7 = number;
export type ChampionSummary = PracticeSummary[];
export type LiveScrimTelemetryStatus2 = 'SCRIM_FEED_NOT_PROVISIONED';
export type OwnerTeamId3 = string | null;
export type PickOrderEligibleCount = number;
export type Scrims = ScrimMetadata[];
export type SourceCohort6 = 'PRIVATE_CLUB_SCRIM';
export type TeamRequired = boolean;
export type Visibility5 = 'TEAM_PRIVATE';
export type Deleted = boolean;
export type LiveScrimTelemetryStatus3 = 'SCRIM_FEED_NOT_PROVISIONED';
export type ScrimId1 = string;
export type SourceCohort7 = 'PRIVATE_CLUB_SCRIM';
export type Visibility6 = 'TEAM_PRIVATE';
export type EpistemicBoundary = string;
export type AdmissibleCutoff = string;
export type CaseId = string;
export type DecisionQuestion = string;
export type HumanCoachValidation = 'NOT_RUN';
export type Choice = string;
export type Evidence = string;
export type Limitation = string;
export type PacketSha256 = string;
export type ProtocolVersion = 'h06-kit-v1.0';
export type GuardrailCounters = string[];
export type ScenarioContext = string;
export type StudyMode = 'AI_SIMULATED_H06_DRY_RUN';
export type Title6 = string;
export type Packets = H06Packet[];
export type CaseCutoff = string;
export type CaseId1 = string;
export type EpisodeLocationVerified = boolean;
export type LatencyMs = number;
export type SearchSteps = number;
export type PacketSha2561 = string;
export type PairedOutcome = 'MATERIAL_IMPROVEMENT' | 'EQUIVALENT';
export type PreferredOption = ('Option A' | 'Option B' | 'NONE' | 'TIE') | null;
export type Rationale1 = string;
export type Cases = H06CaseReview[];
export type HumanCoachValidation1 = 'NOT_RUN';
export type ProtocolVersion1 = 'h06-kit-v1.0';
export type ReviewerRole = 'COACH' | 'ANALYST' | 'DOMAIN_REVIEWER';
export type StudyMode1 = 'AI_SIMULATED_H06_DRY_RUN';
export type EpistemicBoundary1 = string;
export type EvaluatedCases = 4;
export type SubmissionSha256 = string;
export type Valid = true;
export type ActingSide = ('BLUE' | 'RED') | null;
export type ActingTeamId5 = string | null;
export type ActionKind1 = ('PICK' | 'BAN') | null;
export type AsOf6 = string | null;
export type B0OtherMass = number | null;
export type B0ProbabilitySum = number | null;
export type BaselineAlpha = 50;
export type BaselineStatus = 'AVAILABLE' | 'UNAVAILABLE';
export type Basis4 = 'WORKSPACE_SNAPSHOT' | 'HYPOTHETICAL_PREFIX';
export type B0Probability = number | null;
export type B0Rank = number | null;
export type ChampionId27 = string;
export type ChampionName6 = string;
export type DeltaVsB0 = number | null;
export type M02Probability = number | null;
export type Rank1 = number;
export type RankShift = number | null;
export type RiotCatalogImageUrl1 = string | null;
export type Candidates2 = ResearchCandidate[];
export type ContextSha256 = string;
export type EligibleActions = number | null;
export type EligibleMaps = number | null;
export type GateSummary = 'G4 failed on bans · G8 open';
export type LatestReceipt = string | null;
export type LegalPoolSize1 = number;
export type Limitations7 = string[];
export type M02OtherMass = number | null;
export type M02ProbabilitySum = number | null;
export type M02Status = 'AVAILABLE' | 'UNMATCHED_SOURCE' | 'UNAVAILABLE';
export type OtherCount1 = number;
export type PatchId15 = string | null;
export type Phase6 = string | null;
export type PoolBasis6 = 'PATCH_POOL_MINUS_FEARLESS';
export type PoolBasisCaveats4 = 'DISABLEMENTS_UNVERIFIED'[];
export type ServingAdmission4 = 'MODEL_NOT_ADMITTED';
export type ShadowStatus1 = 'OFFLINE_PROSPECTIVE_CANDIDATE_PENDING_G0_G8';
export type SourceMode6 = 'LOCAL_GRID_ARCHIVE' | 'LEAGUEPEDIA_ARCHIVE' | 'SYNTHETIC_FIXTURE';
export type Status23 =
  'ACTIVE_TURN' | 'DRAFT_COMPLETE' | 'PRIORITY_UNRESOLVED' | 'EMPTY_LEGAL_POOL' | 'REGIME_WITHHELD';
export type Synthetic14 = boolean;
export type Turn1 = number | null;
/**
 * @maxItems 20
 */
export type Actions3 =
  | []
  | [ResearchDraftAction]
  | [ResearchDraftAction, ResearchDraftAction]
  | [ResearchDraftAction, ResearchDraftAction, ResearchDraftAction]
  | [ResearchDraftAction, ResearchDraftAction, ResearchDraftAction, ResearchDraftAction]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ]
  | [
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction,
      ResearchDraftAction
    ];
export type ChampionId28 = string;
export type Kind13 = 'BAN' | 'PICK';
export type Side5 = 'BLUE' | 'RED';
export type BlueTeamId5 = string;
export type FirstPickSide = 'BLUE' | 'RED';
export type Mode7 = 'PREFIX';
export type PatchId16 = string;
export type PriorMapChampions = string[];
export type RedTeamId1 = string;
export type Ruleset = 'STANDARD' | 'FEARLESS';
export type TopK1 = number;
export type ExpectedContextHash = string | null;
export type Mode8 = 'WORKSPACE';
export type TopK2 = number;
export type WorkspaceId32 = string;
export type Exhausted = number;
export type PendingRetry = number;
export type Recovered = number;
export type AlertId = string;
export type Code1 =
  | 'RATE_LIMITED_429'
  | 'AUTH_EXPIRED_401'
  | 'NETWORK_DROP'
  | 'STALE_STATE'
  | 'QUARANTINED_INPUT'
  | 'UNKNOWN_TOURNAMENT_PATCH'
  | 'LATE_DATA_DRAGON_RELEASE'
  | 'GATE_REJECTED'
  | 'MAJOR_REGIME_RESET_OPENED';
export type CreatedAtUtc1 = string;
export type Message3 = string;
export type Resolved = boolean;
export type Severity1 = 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL';
export type SourceName = string;
export type ActiveAlerts = OpsAlert[];
export type AppliesAsDefaultFloor = boolean;
export type DdragonBuild2 = string | null;
export type DetectedAtUtc = string;
export type EraId4 = string;
export type Notes = string;
export type RegimeClass = 'MINOR_BALANCE' | 'MID_SEASON_SHIFT' | 'MAJOR_REGIME_RESET';
export type ResetPatch = string;
export type Status24 = 'ACTIVE' | 'ARCHIVED' | 'RECORDED';
export type AdmittedCount = number;
export type Cursor3 = string | null;
export type DuplicateSkippedCount = number;
export type EntitlementStatus = string;
export type FeedKind =
  'GRID_CENTRAL_DATA' | 'GRID_SERIES_STATE' | 'RIOT_DATA_DRAGON' | 'SYNTHETIC_FEED';
export type FreshnessAgeSeconds = number | null;
export type LastAcceptedAtUtc = string | null;
export type LastErrorCode = string | null;
export type LastPollAtUtc = string | null;
export type LastSuccessAtUtc = string | null;
export type QuarantinedCount1 = number;
export type SourceName1 = string;
export type Status25 =
  'HEALTHY' | 'NO_DATA' | 'DEGRADED' | 'STALE' | 'UNCONFIGURED' | 'AUTH_BLOCKED';
export type Feeds = OpsFeedStatus[];
export type FileDownloadEntitlementStatus =
  'HTTP_403_UNPROVISIONED' | 'SYNTHETIC_LOCAL' | 'PROVISIONED';
export type GeneratedAtUtc = string;
export type M08ServingAdmission = 'M08_MODEL_NOT_ADMITTED';
export type Mode9 = 'SYNTHETIC' | 'CONFIGURED' | 'UNCONFIGURED';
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
export type ModelId3 = string;
export type PatchDomain = string;
export type PrequentialLastRefreshUtc = string | null;
export type PrequentialUpdatesCount = number;
export type PromotedAtUtc = string | null;
export type RegisteredAtUtc = string;
export type RetiredAtUtc = string | null;
export type Status26 = 'PROPOSED' | 'EXPERIMENTAL' | 'VALIDATED_FOR_SPECIFIC_USE' | 'RETIRED';
export type TargetDomain = string;
export type Version4 = string;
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
export type SchemaVersion39 = '1.0';
export type ScrimAdmissionStatus1 = 'SCRIM_FEED_NOT_PROVISIONED';
export type ServingAdmissionSummary = 'MODEL_NOT_ADMITTED' | 'PARTIALLY_ADMITTED';
export type Status27 = 'HEALTHY' | 'DEGRADED' | 'UNCONFIGURED';
export type Unattended24HSoakStatus = 'PENDING_DEPLOYMENT';
export type Configured3 = boolean;
export type DefaultFloorPolicy = 'LATEST_MAJOR_REGIME_RESET';
export type DefaultFromPatch = string | null;
export type PreResetStatus = 'PRE_RESET_ARCHIVAL';
export type Regimes = PatchRegimeRecord[];
export type SchemaVersion40 = '1.0';
export type ServingAdmission5 = 'MODEL_NOT_ADMITTED';
export type BuiltAtUtc1 = string | null;
export type Kind14 = 'PICK' | 'BAN';
export type Priority1 = 'FIRST' | 'SECOND';
export type DraftOrder = PriorityDraftStep[];
export type LatestMatchUtc1 = string | null;
export type LatestReceiptUtc = string | null;
export type FrozenM02Matched = boolean;
export type GridArchiveAdmitted = boolean;
export type GridOpenAccessKeyPresent = boolean;
export type ScoutingMode = 'LOCAL_GRID_ARCHIVE' | 'LEAGUEPEDIA_ARCHIVE' | 'SYNTHETIC_FIXTURE';
export type ScoutingSchemaV2 = boolean;
export type ActiveVersion = string | null;
export type CandidateVersion = string;
export type DecidedAtUtc = string;
export type Decision = 'ADMITTED' | 'BLOCKED' | 'ROLLED_BACK';
export type DecisionId = string;
export type DiagnosticArtifactId = string;
export type FailedGates = string[];
export type FallbackMode = 'PRIOR_ADMITTED_VERSION' | 'DESCRIPTIVE_PLAN_ONLY';
export type GateResults1 = ModelGateCheck[];
export type ModelId4 = string;
export type Reason11 = string;
export type ResultingStatus =
  'PROPOSED' | 'EXPERIMENTAL' | 'VALIDATED_FOR_SPECIFIC_USE' | 'RETIRED';
export type ServingAdmission6 = 'ADMITTED_FOR_DOMAIN' | 'MODEL_NOT_ADMITTED';
export type PromotionDecisions = ModelPromotionDecision[];
export type BlueTeamId6 = string;
export type BlueTeamName = string;
export type PatchId17 = string;
export type RedTeamId2 = string;
export type RedTeamName = string;
export type RegistryModels = ModelRegistryEntry[];
export type RegistryStatus = 'CONFIGURED' | 'UNCONFIGURED';
export type BaselineComparison = string;
export type CalibrationSummary = string;
export type Checklist = 'SHADOW' | 'PROTOCOL';
export type CoverageSummary = string;
export type DatasetScope = string;
export type FeatureSummary = string;
export type GateId1 = 'G0' | 'G1' | 'G2' | 'G3' | 'G4' | 'G5' | 'G6' | 'G7' | 'G8';
export type Name8 = string;
export type Status28 = 'OPEN' | 'PASS_OFFLINE' | 'FAIL_OFFLINE' | 'NOT_REPORTED';
export type GateResults2 = ResearchGate[];
export type LifecycleStatus =
  'PROPOSED' | 'EXPERIMENTAL' | 'VALIDATED_FOR_SPECIFIC_USE' | 'RETIRED';
export type Limitations8 = string[];
export type ModelId5 = string;
export type ProtocolId = string;
export type RejectionReason = string | null;
export type RunId = string;
export type ServingAdmission7 =
  'MODEL_NOT_ADMITTED' | 'M08_MODEL_NOT_ADMITTED' | 'ADMITTED_FOR_DOMAIN';
export type SourceAuditDoc = string;
export type SplitDescription = string;
export type Runs = ResearchRun[];
export type SchemaVersion41 = '1.0';
export type AsOfSeconds2 = number | null;
export type Format1 = 'MARKDOWN' | 'PRINT_HTML';
export type IncludeCorrection2 = boolean;
export type IncludeMonitor = boolean;
export type IncludeObserverOnlyTelemetry = boolean;
export type IncludeRawPayload = boolean;
export type PerspectiveKind = 'TEAM' | 'OBSERVER';
export type SchemaVersion42 = '1.0';
export type Scope7 = 'PLAN' | 'DECISION_REVIEW' | 'FULL_BRIEF';
export type Content1 = string;
export type ContextHash10 = string;
export type ExportId1 = string;
export type Format2 = 'MARKDOWN' | 'PRINT_HTML';
export type SchemaVersion43 = '1.0';
/**
 * @maxItems 5
 */
export type EnemyTargetBans =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string];
export type Format3 = 'CLASH_3_STANDARD' | 'AMATEUR_BO3_STANDARD' | 'AMATEUR_BO3_FEARLESS';
export type FromPatch6 = string | null;
export type League3 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
/**
 * @maxItems 10
 */
export type PlannedBans =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string]
  | [string, string, string, string, string, string]
  | [string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string];
/**
 * @minItems 1
 * @maxItems 5
 */
export type Roster1 =
  | [ClashRolePoolInput]
  | [ClashRolePoolInput, ClashRolePoolInput]
  | [ClashRolePoolInput, ClashRolePoolInput, ClashRolePoolInput]
  | [ClashRolePoolInput, ClashRolePoolInput, ClashRolePoolInput, ClashRolePoolInput]
  | [
      ClashRolePoolInput,
      ClashRolePoolInput,
      ClashRolePoolInput,
      ClashRolePoolInput,
      ClashRolePoolInput
    ];
/**
 * @maxItems 12
 */
export type Champions4 =
  | []
  | [ClashChampionEntry]
  | [ClashChampionEntry, ClashChampionEntry]
  | [ClashChampionEntry, ClashChampionEntry, ClashChampionEntry]
  | [ClashChampionEntry, ClashChampionEntry, ClashChampionEntry, ClashChampionEntry]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ];
export type ChampionId29 = string;
export type Tier = 'SIGNATURE' | 'COMFORT' | 'PRACTICING';
export type PlayerLabel3 = string;
export type Role22 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type SchemaVersion44 = '1.0';
export type TeamName3 = string;
export type ToPatch3 = string | null;
export type DataBasis = 'DDRAGON_STRUCTURAL_AND_TIER1_REFERENCE';
export type DeficientRoles = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT')[];
export type DraftChecklist = string[];
export type Estimate4 = null;
export type AtRiskRoles = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT')[];
export type ChampionId30 = string;
export type Roles1 = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT')[];
export type FlexCollisions = ClashFlexCollision[];
export type Format4 = 'CLASH_3_STANDARD' | 'AMATEUR_BO3_STANDARD' | 'AMATEUR_BO3_FEARLESS';
export type MapsCovered = number;
export type MaxDistinctFill = number;
export type BackupPicks = string[];
export type BanRiskNote = string;
export type PlayerLabel4 = string;
export type PriorityPicks = string[];
export type Role23 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type PlayerBriefs = ClashPlayerBriefPayload[];
export type PoolBasis7 = 'KB_EDITION' | 'LOCAL_CATALOG' | 'SYNTHETIC_FIXTURE';
export type PostBanComp = BlueprintSlot[];
export type PredictiveModelStatus = 'MODEL_NOT_ADMITTED';
export type PrimaryComp = BlueprintSlot[];
export type AdmittedLeagues6 = string[];
export type CohortExclusionPolicy6 = 'TIER1_MAJOR_ONLY';
export type EvidenceBasis25 = 'DESCRIPTIVE_PRO_COHORT';
export type ExcludedScope6 = 'NON_TIER1_AND_ACADEMY_EXCLUDED';
export type LicenseTags5 = string[];
export type SelectedCohort6 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type SqliteSha2566 = string | null;
export type Synthetic15 = boolean;
export type TotalMatches5 = number;
export type PracticingCount = number;
export type ChampionId31 = string;
export type CiHigh = number | null;
export type CiLow = number | null;
export type Games12 = number;
export type PresenceRate2 = number | null;
export type ShrunkWinRate7 = number | null;
export type ProReference = ClashProReference[];
export type ReadyCount = number;
export type RequiredDepth = 3 | 5;
export type Role24 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type Status29 = 'CRITICAL_GAP' | 'BAN_VULNERABLE' | 'READY';
export type TargetBanSurvivors = string[];
export type TargetBans = string[];
export type Roles2 = ClashRoleReadiness[];
export type SchemaVersion45 = '1.0';
export type SquadStatus = 'READY' | 'GAP';
export type TeamName4 = string;
export type UnresolvedChampions = string[];
export type CacheTtlDays = 30;
export type OwnTeamConsentRequired = true;
export type RsoStatus = 'PLANNED_ON_PRODUCTION_APPROVAL';
export type Status30 = 'ACTIVE' | 'RIOT_KEY_PENDING_PRODUCTION' | 'DISABLED';
export type SupportedQueues = (420 | 440 | 700)[];
export type SyncEnabled = boolean;
export type ConsentRecordedAtUtc = string;
export type ExpiresAtUtc = string;
export type LinkId = string;
export type Platform =
  | 'na1'
  | 'br1'
  | 'la1'
  | 'la2'
  | 'euw1'
  | 'eun1'
  | 'tr1'
  | 'ru'
  | 'kr'
  | 'jp1'
  | 'oc1'
  | 'ph2'
  | 'sg2'
  | 'th2'
  | 'tw2'
  | 'vn2';
export type RiotIdDisplay = string;
export type Role25 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type MemberCount = number;
export type Name9 = string;
export type Position = string;
export type Tier1 = number;
export type CatalogVersion = string | null;
export type ChampionId32 = string;
export type LastPlayTimeMs = number | null;
export type MasteryLevel = number | null;
export type MasteryPoints = number | null;
export type MasteryRank = number | null;
export type RecentGames = number;
export type Tier2 = 'SIGNATURE' | 'COMFORT' | 'PRACTICING';
export type Champions5 = RiotPoolPick[];
export type ExpiresAtUtc1 = string;
export type MatchesSampled = number;
export type PredictiveModelStatus1 = 'MODEL_NOT_ADMITTED';
export type QueuesIncluded = (420 | 440 | 700)[];
export type Source6 = 'RIOT_OWN_TEAM_OPT_IN';
export type SyncedAtUtc = string;
export type StartTimeMs = number;
export type Theme = string;
export type Tournaments = RiotClashTournament[];
export type UnresolvedChampions1 = number;
export type WindowDays = 30;
export type SyncedAtUtc1 = string;
export type Links = RiotClashLinkView[];
export type ConsentConfirmed = boolean;
export type ConsentScope = 'OWN_TEAM_PREP';
export type ForceRefresh = boolean;
export type GameName = string;
export type Platform1 =
  | 'na1'
  | 'br1'
  | 'la1'
  | 'la2'
  | 'euw1'
  | 'eun1'
  | 'tr1'
  | 'ru'
  | 'kr'
  | 'jp1'
  | 'oc1'
  | 'ph2'
  | 'sg2'
  | 'th2'
  | 'tw2'
  | 'vn2';
export type Role26 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type TagLine = string;
export type DeletedAtUtc = string;
export type DeletedCount = number;
export type CatalogStatus = 'ready' | 'stale' | 'unavailable' | 'unknown_patch';
export type CheckedAt1 = string | null;
export type ChampionId33 = string;
export type Key1 = string;
export type Name10 = string;
export type Partype = string;
export type Description3 = string;
export type ImageUrl1 = string | null;
export type Name11 = string;
export type RangeBand1 = 'MELEE' | 'MID_RANGE' | 'LONG_RANGE';
export type Resource = string;
export type UltimateCooldown = string;
/**
 * @minItems 4
 * @maxItems 4
 */
export type Spells = [ChampionSpellView, ChampionSpellView, ChampionSpellView, ChampionSpellView];
export type CooldownBurn = string;
export type CostBurn = string;
export type Description4 = string;
export type Id1 = string;
export type ImageUrl2 = string | null;
export type Maxrank = number;
export type Name12 = string;
export type RangeBurn = string;
export type Slot = 'Q' | 'W' | 'E' | 'R';
export type Armor = number;
export type ArmorPerLevel = number;
export type Attackdamage = number;
export type AttackdamagePerLevel = number;
export type Attackrange = number;
export type Attackspeed = number;
export type AttackspeedPerLevel = number;
export type Hp = number;
export type HpPerLevel = number;
export type Movespeed = number;
export type Mp = number;
export type MpPerLevel = number;
export type Spellblock = number;
export type SpellblockPerLevel = number;
export type Tags1 = string[];
export type Title7 = string;
export type Locale1 = string;
export type Status31 = 'ready' | 'kit_unavailable';
export type Version5 = string | null;
export type CachedVersions = string[];
export type ChampionId34 = string;
export type After2 = number | string;
export type Before2 = number | string;
export type Category = 'STAT' | 'SPELL_COOLDOWN' | 'SPELL_COST' | 'SPELL_RANGE';
export type Field3 = string;
export type Changes1 = MechanicalChangeItem[];
export type Name13 = string;
export type Champions6 = ChampionPatchDiffItem[];
export type FromVersion = string | null;
export type Locale2 = string;
export type Status32 = 'ready' | 'insufficient_editions' | 'champion_unavailable' | 'unavailable';
export type ToVersion = string | null;
export type Patch1 = string | null;
export type Focus1 = string;
export type Phase7 = 'EARLY_GAME' | 'MID_GAME' | 'LATE_GAME' | 'OBJECTIVE_SETUP';
export type Timing = string;
export type Phases = TacticalPhaseAnchor[];
export type Provenance1 = 'curated_competitive_reference';
export type VerificationNote = string;
export type Version6 = string;
export type Event = string;
export type Note6 = string;
export type Timing1 = string;
export type Windows = TacticalWindowItem[];
export type Operation1 = 'issue' | 'check' | 'revoke' | 'discard';
export type ProjectionId = string;
export type Digest = string | null;
export type Audience5 = 'STAFF_DRAFT' | 'PLAYER_SAFE';
/**
 * @maxItems 4
 */
export type Caveats =
  [] | [string] | [string, string] | [string, string, string] | [string, string, string, string];
/**
 * @maxItems 12
 */
export type Citations1 =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string]
  | [string, string, string, string, string, string]
  | [string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string, string]
  | [
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string
    ];
export type FormatHint = string;
/**
 * @maxItems 5
 */
export type RoleIds =
  | []
  | ['TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT']
  | [
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT'
    ]
  | [
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT'
    ]
  | [
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT'
    ]
  | [
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT'
    ];
/**
 * @minItems 1
 * @maxItems 12
 */
export type Sections =
  | [CustomBriefSection]
  | [CustomBriefSection, CustomBriefSection]
  | [CustomBriefSection, CustomBriefSection, CustomBriefSection]
  | [CustomBriefSection, CustomBriefSection, CustomBriefSection, CustomBriefSection]
  | [
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection
    ]
  | [
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection
    ]
  | [
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection
    ]
  | [
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection
    ]
  | [
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection
    ]
  | [
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection
    ]
  | [
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection
    ]
  | [
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection,
      CustomBriefSection
    ];
/**
 * @minItems 1
 * @maxItems 12
 */
export type Blocks =
  | [ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock | GroupBlock
    ];
export type Kind15 = 'paragraph';
/**
 * @minItems 1
 * @maxItems 12
 */
export type Lines =
  | [BriefTextNode]
  | [BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ];
export type Fallback9 = string | null;
export type Kind16 = 'fact' | 'conditional_option' | 'coach_instruction' | 'label';
export type Prerequisites4 = string | null;
/**
 * @maxItems 4
 */
export type Refs =
  [] | [string] | [string, string] | [string, string, string] | [string, string, string, string];
export type Text2 = string;
/**
 * @minItems 1
 * @maxItems 12
 */
export type Items =
  | [BriefTextNode]
  | [BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ];
export type Kind17 = 'bullets';
/**
 * @minItems 1
 * @maxItems 12
 */
export type Items1 =
  | [BriefTextNode]
  | [BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode]
  | [BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode, BriefTextNode]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ]
  | [
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode,
      BriefTextNode
    ];
export type Kind18 = 'checklist';
export type Ordered = boolean;
/**
 * @minItems 2
 * @maxItems 5
 */
export type Columns =
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string];
export type Kind19 = 'table';
/**
 * @minItems 1
 * @maxItems 10
 */
export type RowLabels =
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string]
  | [string, string, string, string, string, string]
  | [string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string];
/**
 * @minItems 1
 * @maxItems 10
 */
export type Rows =
  | [
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ]
    ]
  | [
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ]
    ]
  | [
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ]
    ]
  | [
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ]
    ]
  | [
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ]
    ]
  | [
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ]
    ]
  | [
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ]
    ]
  | [
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ]
    ]
  | [
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ]
    ]
  | [
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ],
      [
        BriefTextNode | BriefUnavailableCell,
        BriefTextNode | BriefUnavailableCell,
        ...(BriefTextNode | BriefUnavailableCell)[]
      ]
    ];
export type UnavailableReason = string;
/**
 * @minItems 1
 * @maxItems 4
 */
export type Blocks1 =
  | [ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock
    ]
  | [
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock,
      ParagraphBlock | BulletsBlock | ChecklistBlock | TableBlock
    ];
export type Kind20 = 'group';
export type Label14 = string;
export type Heading = string | null;
export type SnapshotRef = string | null;
export type Template = 'custom';
export type Title8 = string;
export type ActiveView = string | null;
export type Audience6 = 'STAFF_DRAFT' | 'PLAYER_SAFE';
/**
 * @maxItems 12
 */
export type Constraints2 =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string]
  | [string, string, string, string, string, string]
  | [string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string, string]
  | [
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string
    ];
export type ExactItemCount = number | null;
export type ExactLineCount = number | null;
export type FormatHint1 = string | null;
/**
 * @maxItems 5
 */
export type RoleIds1 =
  | []
  | ['TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT']
  | [
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT'
    ]
  | [
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT'
    ]
  | [
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT'
    ]
  | [
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT',
      'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT'
    ];
export type Template1 = ('default_tactical' | 'custom') | null;
/**
 * @maxItems 5
 */
export type EnemyTargetBans1 =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string];
export type Format5 = 'CLASH_3_STANDARD' | 'AMATEUR_BO3_STANDARD' | 'AMATEUR_BO3_FEARLESS';
/**
 * @maxItems 10
 */
export type PlannedBans1 =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string]
  | [string, string, string, string, string, string]
  | [string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string];
/**
 * @minItems 1
 * @maxItems 5
 */
export type Roles3 =
  | [CopilotClashRole]
  | [CopilotClashRole, CopilotClashRole]
  | [CopilotClashRole, CopilotClashRole, CopilotClashRole]
  | [CopilotClashRole, CopilotClashRole, CopilotClashRole, CopilotClashRole]
  | [CopilotClashRole, CopilotClashRole, CopilotClashRole, CopilotClashRole, CopilotClashRole];
/**
 * @maxItems 12
 */
export type Champions7 =
  | []
  | [ClashChampionEntry]
  | [ClashChampionEntry, ClashChampionEntry]
  | [ClashChampionEntry, ClashChampionEntry, ClashChampionEntry]
  | [ClashChampionEntry, ClashChampionEntry, ClashChampionEntry, ClashChampionEntry]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ]
  | [
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry,
      ClashChampionEntry
    ];
export type Role27 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type ContextId = string | null;
/**
 * @maxItems 5
 */
export type AllySlots5 =
  | []
  | [CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot];
export type ChampionId35 = string;
export type ChampionName7 = string;
export type Role28 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type Branch = ('A' | 'B') | null;
export type BranchRevision = number | null;
export type CanUndo = boolean;
export type CandidateId = string | null;
export type ClonedFrom = ('A' | 'B') | null;
/**
 * @maxItems 5
 */
export type EnemySlots =
  | []
  | [CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot];
export type EvaluationId = string | null;
export type FromPatch7 = string | null;
export type IsEmptyBranch = boolean;
export type League4 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type PoolRole = ('ALL' | 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
/**
 * @maxItems 5
 */
export type PriorityBans =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string];
export type Role29 = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
export type SelectedRole = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
export type SortBy1 =
  ('PRESENCE' | 'WIN_RATE' | 'BLIND_PICK' | 'SYNERGY' | 'STRUCTURAL_FIT' | 'COACH_COMFORT') | null;
export type ToPatch4 = string | null;
export type ChampionId36 = string;
export type FromVersion1 = string | null;
export type Locale3 = 'en_US';
export type ToVersion1 = string | null;
export type AllyPartnerId = string | null;
export type ChampionId37 = string | null;
export type FromPatch8 = string | null;
export type Lane1 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT' | 'BOT_2V2' | 'MID_JGL_2V2';
export type League5 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type Mode10 = '1v1' | '2v2';
export type OpponentId = string | null;
export type OpponentPartnerId = string | null;
export type ToPatch5 = string | null;
/**
 * @minItems 1
 * @maxItems 12
 */
export type Messages =
  | [CopilotMessage]
  | [CopilotMessage, CopilotMessage]
  | [CopilotMessage, CopilotMessage, CopilotMessage]
  | [CopilotMessage, CopilotMessage, CopilotMessage, CopilotMessage]
  | [CopilotMessage, CopilotMessage, CopilotMessage, CopilotMessage, CopilotMessage]
  | [CopilotMessage, CopilotMessage, CopilotMessage, CopilotMessage, CopilotMessage, CopilotMessage]
  | [
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage
    ]
  | [
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage
    ]
  | [
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage
    ]
  | [
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage
    ]
  | [
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage
    ]
  | [
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage,
      CopilotMessage
    ];
export type Content2 = string;
export type Role30 = 'user' | 'assistant';
export type FromPatch9 = string | null;
export type League6 = 'ALL_TIER1' | 'LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS';
export type Role31 = 'ALL' | 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type Search1 = string;
export type SortBy2 = 'PRESENCE' | 'WIN_RATE';
export type ToPatch6 = string | null;
export type Mode11 = 'auto' | 'byok' | 'demo' | 'deterministic';
export type Model = string | null;
export type Provider = ('openai' | 'anthropic' | 'gemini') | null;
export type RequestedIntent = 'auto' | 'tactical_brief' | 'draft_plan' | 'role_tasks' | 'navigate';
export type ActiveSubjectView =
  | (
      | 'meta'
      | 'matchups'
      | 'scouting'
      | 'signals'
      | 'clash'
      | 'forge'
      | 'playbook'
      | 'draft'
      | 'strategy'
      | 'replay'
      | 'review'
      | 'research'
    )
  | null;
export type ActorScope = string | null;
/**
 * @maxItems 5
 */
export type ChampionIds1 =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string];
export type ContextId1 = string | null;
export type OpponentTeam = string | null;
export type Role32 = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
export type TurnScope = string | null;
export type WorkspaceId33 = string | null;
export type WorkspaceId34 = string | null;
export type BriefDraft = (DefaultTacticalBriefDraft | CustomBriefDraft) | null;
export type Audience7 = 'STAFF_DRAFT';
/**
 * @maxItems 4
 */
export type Caveats1 =
  [] | [string] | [string, string] | [string, string, string] | [string, string, string, string];
export type CoachDirective = string;
/**
 * @minItems 1
 * @maxItems 4
 */
export type DraftPlan =
  [string] | [string, string] | [string, string, string] | [string, string, string, string];
/**
 * @minItems 1
 * @maxItems 3
 */
export type EarlyGame = [string] | [string, string] | [string, string, string];
/**
 * @minItems 1
 * @maxItems 3
 */
export type LateGame = [string] | [string, string] | [string, string, string];
/**
 * @minItems 1
 * @maxItems 3
 */
export type MacroAndMicro = [string] | [string, string] | [string, string, string];
/**
 * @minItems 1
 * @maxItems 3
 */
export type MidGame = [string] | [string, string] | [string, string, string];
export type Title9 = string;
/**
 * @minItems 1
 * @maxItems 3
 */
export type VisionAndRiver = [string] | [string, string] | [string, string, string];
export type Template2 = 'default_tactical';
export type Citations2 = string[];
export type ContextId2 = string | null;
export type DemoRemainingToday = number;
export type FallbackCode =
  | (
      | 'REPLY_TOO_LONG'
      | 'REPLY_UNVERIFIED'
      | 'BRIEF_UNVERIFIED'
      | 'TURN_CONFLICT'
      | 'DEMO_UNAVAILABLE'
      | 'UNAVAILABLE_SCOPE'
      | 'UNSUPPORTED_FORMAT'
      | 'INVALID_PROPOSAL'
      | 'CLARIFICATION'
    )
  | (
      | 'PROVIDER_UNAVAILABLE'
      | 'PROVIDER_OVERLOADED'
      | 'PROVIDER_TIMEOUT'
      | 'PROVIDER_NETWORK_ERROR'
      | 'PROVIDER_RESPONSE_TOO_LARGE'
      | 'PROVIDER_EMPTY_RESPONSE'
      | 'PROVIDER_SAFETY_BLOCKED'
      | 'PROVIDER_REDACTED'
    )
  | null;
export type FallbackReason = string | null;
export type GroundingStatus = 'VERIFIED' | 'FALLBACK_DETERMINISTIC';
export type ModeUsed = 'byok' | 'demo' | 'deterministic';
export type ProjectionId1 = string | null;
/**
 * @maxItems 4
 */
export type ProposedActions =
  | []
  | [
      | CopilotNavigateAction
      | CopilotForgeLineupAction
      | CopilotDraftUndoAction
      | CopilotDraftStepAction
      | CopilotPlanDraftAction
      | CopilotRoleTasksAction
    ]
  | [
      (
        | CopilotNavigateAction
        | CopilotForgeLineupAction
        | CopilotDraftUndoAction
        | CopilotDraftStepAction
        | CopilotPlanDraftAction
        | CopilotRoleTasksAction
      ),
      (
        | CopilotNavigateAction
        | CopilotForgeLineupAction
        | CopilotDraftUndoAction
        | CopilotDraftStepAction
        | CopilotPlanDraftAction
        | CopilotRoleTasksAction
      )
    ]
  | [
      (
        | CopilotNavigateAction
        | CopilotForgeLineupAction
        | CopilotDraftUndoAction
        | CopilotDraftStepAction
        | CopilotPlanDraftAction
        | CopilotRoleTasksAction
      ),
      (
        | CopilotNavigateAction
        | CopilotForgeLineupAction
        | CopilotDraftUndoAction
        | CopilotDraftStepAction
        | CopilotPlanDraftAction
        | CopilotRoleTasksAction
      ),
      (
        | CopilotNavigateAction
        | CopilotForgeLineupAction
        | CopilotDraftUndoAction
        | CopilotDraftStepAction
        | CopilotPlanDraftAction
        | CopilotRoleTasksAction
      )
    ]
  | [
      (
        | CopilotNavigateAction
        | CopilotForgeLineupAction
        | CopilotDraftUndoAction
        | CopilotDraftStepAction
        | CopilotPlanDraftAction
        | CopilotRoleTasksAction
      ),
      (
        | CopilotNavigateAction
        | CopilotForgeLineupAction
        | CopilotDraftUndoAction
        | CopilotDraftStepAction
        | CopilotPlanDraftAction
        | CopilotRoleTasksAction
      ),
      (
        | CopilotNavigateAction
        | CopilotForgeLineupAction
        | CopilotDraftUndoAction
        | CopilotDraftStepAction
        | CopilotPlanDraftAction
        | CopilotRoleTasksAction
      ),
      (
        | CopilotNavigateAction
        | CopilotForgeLineupAction
        | CopilotDraftUndoAction
        | CopilotDraftStepAction
        | CopilotPlanDraftAction
        | CopilotRoleTasksAction
      )
    ];
export type AllyPartnerChampion = string | null;
export type AutoApply = boolean;
export type ChampionSearch = string | null;
export type FromPatch10 = string | null;
export type Kind21 = 'navigate_ui';
export type KitChampionId = string | null;
export type KitCompareFrom = string | null;
export type KitCompareTo = string | null;
export type Label15 = string;
export type LeagueFilter = ('LCK' | 'LPL' | 'LEC' | 'LCP' | 'LCS' | 'ALL_TIER1') | null;
export type MatchupLane =
  ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT' | 'BOT_2V2' | 'MID_JGL_2V2') | null;
export type MatchupMode = ('1v1' | '2v2') | null;
export type ObserverTarget = ('timed-replay' | 'delayed-analysis' | 'retrospective') | null;
export type OpponentChampion = string | null;
export type OpponentFilter = string | null;
export type OpponentPartnerChampion = string | null;
export type PatchFilter1 = string | null;
export type Rationale2 = string;
export type RoleFilter = ('TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT') | null;
export type SeriesRevision = number | null;
export type SeriesTarget = string | null;
export type SortBy3 =
  ('PRESENCE' | 'WIN_RATE' | 'BLIND_PICK' | 'SYNERGY' | 'STRUCTURAL_FIT' | 'COACH_COMFORT') | null;
export type ToPatch7 = string | null;
export type View =
  | 'meta'
  | 'matchups'
  | 'scouting'
  | 'signals'
  | 'clash'
  | 'forge'
  | 'playbook'
  | 'draft'
  | 'strategy'
  | 'replay'
  | 'review'
  | 'research';
/**
 * @maxItems 5
 */
export type AllySlots6 =
  | []
  | [CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot];
export type BaseRevision = number | null;
export type CopyAfterStage = boolean;
/**
 * @maxItems 5
 */
export type EnemySlots1 =
  | []
  | [CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot]
  | [CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot, CopilotForgeSlot];
export type Kind22 = 'propose_forge_lineup';
export type Label16 = string;
export type Operation2 = 'stage' | 'copy_to_branch' | 'replace' | 'remove' | 'undo';
/**
 * @maxItems 5
 */
export type PriorityBans1 =
  | []
  | [CopilotChampionRef]
  | [CopilotChampionRef, CopilotChampionRef]
  | [CopilotChampionRef, CopilotChampionRef, CopilotChampionRef]
  | [CopilotChampionRef, CopilotChampionRef, CopilotChampionRef, CopilotChampionRef]
  | [
      CopilotChampionRef,
      CopilotChampionRef,
      CopilotChampionRef,
      CopilotChampionRef,
      CopilotChampionRef
    ];
export type ChampionId38 = string;
export type ChampionName8 = string;
export type Rationale3 = string;
export type TargetBranch = ('A' | 'B') | null;
export type ActionType = 'BAN' | 'PICK';
export type ChampionName9 = string;
export type DraftVersion3 = number;
export type Kind23 = 'propose_draft_undo';
export type Rationale4 = string;
export type Turn2 = number;
export type ActionType1 = 'BAN' | 'PICK';
export type ChampionId39 = string;
export type ChampionName10 = string;
export type Kind24 = 'propose_draft_step';
export type Rationale5 = string;
export type TeamId15 = string;
export type TeamName5 = string;
export type FallbackPlan5 = string;
export type Kind25 = 'propose_plan_draft';
export type Label17 = string;
/**
 * @minItems 1
 * @maxItems 5
 */
export type MapObjectives3 =
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string];
export type Rationale6 = string;
export type SeriesIntent3 = string;
export type WinCondition6 = string;
export type Kind26 = 'propose_role_tasks';
export type Label18 = string;
export type Rationale7 = string;
/**
 * @minItems 1
 * @maxItems 5
 */
export type Tasks1 =
  | [CopilotProposedRoleTask]
  | [CopilotProposedRoleTask, CopilotProposedRoleTask]
  | [CopilotProposedRoleTask, CopilotProposedRoleTask, CopilotProposedRoleTask]
  | [
      CopilotProposedRoleTask,
      CopilotProposedRoleTask,
      CopilotProposedRoleTask,
      CopilotProposedRoleTask
    ]
  | [
      CopilotProposedRoleTask,
      CopilotProposedRoleTask,
      CopilotProposedRoleTask,
      CopilotProposedRoleTask,
      CopilotProposedRoleTask
    ];
export type Audience8 = 'PLAYER_VISIBLE' | 'STAFF_ONLY';
export type Fallback10 = string;
export type Phase8 = string;
export type Role33 = 'TOP' | 'JUNGLE' | 'MIDDLE' | 'BOTTOM' | 'SUPPORT';
export type Trigger4 = string;
export type Provider1 = ('openai' | 'anthropic' | 'gemini') | null;
export type Reply = string;
export type VerifierRuleFamily =
  | (
      | 'numeric_binding'
      | 'mechanic_support'
      | 'scope_or_horizon'
      | 'vision_or_perspective'
      | 'forecast_or_execution'
      | 'forbidden_or_format'
      | 'brief_validation'
    )
  | null;
export type DemoDailyLimit = number;
export type DemoEnabled = boolean;
export type DemoModel = string | null;
export type DemoProvider = ('openai' | 'anthropic' | 'gemini') | null;
export type DemoRemainingToday1 = number;
export type DeterministicAvailable = true;
export type DefaultModel = string;
export type Provider2 = 'openai' | 'anthropic' | 'gemini';
export type SuggestedModels = string[];
export type SupportsStt = boolean;
export type SupportedProviders = CopilotProvider[];
export type Model1 = string | null;
export type Provider3 = 'openai' | 'anthropic' | 'gemini';
export type CredentialsOk = boolean;
export type Detail2 = string;
export type FailureCode =
  | (
      | 'PROVIDER_UNAVAILABLE'
      | 'PROVIDER_OVERLOADED'
      | 'PROVIDER_TIMEOUT'
      | 'PROVIDER_NETWORK_ERROR'
      | 'PROVIDER_RESPONSE_TOO_LARGE'
      | 'PROVIDER_EMPTY_RESPONSE'
      | 'PROVIDER_SAFETY_BLOCKED'
      | 'PROVIDER_REDACTED'
    )
  | ('PROVIDER_AUTH_FAILED' | 'INVALID_MODEL' | 'PROVIDER_BAD_REQUEST' | 'PROVIDER_RATE_LIMITED')
  | null;
export type GenerationOk = boolean;
export type LatencyMs1 = number;
export type Model2 = string;
export type Ok1 = boolean;
export type Provider4 = 'openai' | 'anthropic' | 'gemini';
export type SttSupported = boolean;
export type SupportsStt1 = boolean;
export type AudioBase64 = string;
export type MimeType = 'audio/webm' | 'audio/mp4' | 'audio/ogg' | 'audio/wav' | 'audio/mpeg';
export type Mode12 = 'byok' | 'demo';
export type Model3 = string | null;
export type Provider5 = ('openai' | 'anthropic' | 'gemini') | null;
export type ActiveView1 =
  | 'meta'
  | 'matchups'
  | 'scouting'
  | 'signals'
  | 'clash'
  | 'forge'
  | 'playbook'
  | 'draft'
  | 'strategy'
  | 'replay'
  | 'review'
  | 'research';
/**
 * @maxItems 10
 */
export type Bans5 =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string]
  | [string, string, string, string, string, string]
  | [string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string];
/**
 * @maxItems 5
 */
export type BluePicks =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string];
export type Build1 = string | null;
/**
 * @maxItems 12
 */
export type Entities =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string]
  | [string, string, string, string, string, string]
  | [string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string]
  | [string, string, string, string, string, string, string, string, string, string, string]
  | [
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string,
      string
    ];
export type LanguageHint =
  | ('auto' | 'en' | 'ru' | 'ko' | 'es' | 'pt' | 'fr' | 'de' | 'pl' | 'tr' | 'vi' | 'ja' | 'zh')
  | null;
export type Patch2 = string | null;
/**
 * @maxItems 5
 */
export type RedPicks =
  | []
  | [string]
  | [string, string]
  | [string, string, string]
  | [string, string, string, string]
  | [string, string, string, string, string];
/**
 * @maxItems 4
 */
export type SelectedPair =
  [] | [string] | [string, string] | [string, string, string] | [string, string, string, string];
export type WorkspaceId35 = string | null;
export type DurationMs = number;
export type Provider6 = 'openai' | 'anthropic' | 'gemini';
export type SttMode = 'byok' | 'demo';
export type Transcript = string;

export interface ManualSeriesSetup {
  away_team_id: AwayTeamId;
  away_team_name: AwayTeamName;
  blue_team_id?: BlueTeamId;
  champion_pool?: ChampionPool;
  first_pick_team_id?: FirstPickTeamId;
  home_team_id: HomeTeamId;
  home_team_name: HomeTeamName;
  patch_id: PatchId;
  prior_maps?: PriorMaps;
  roster?: Roster;
  ruleset_id?: RulesetId;
  series_format?: SeriesFormat;
  staff_team_id: StaffTeamId;
  starter_ids?: StarterIds;
}
export interface PriorMapInput {
  away_picks: AwayPicks;
  blue_team_id?: BlueTeamId1;
  game_no: GameNo;
  home_picks: HomePicks;
  winner_team_id: WinnerTeamId;
}
export interface RosterPlayer {
  champion_ids: ChampionIds;
  display_name?: DisplayName;
  player_id: PlayerId;
  role: Role;
}
export interface CreateWorkspaceRequest {
  fixture_id?: FixtureId;
  idempotency_key: IdempotencyKey;
  manual_setup?: ManualSeriesSetup | null;
  origin?: Origin;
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
export interface ConfirmLineupRequest {
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion1;
  game_no: GameNo1;
  idempotency_key: IdempotencyKey2;
  players?: Players;
  schema_version: SchemaVersion2;
  starter_ids: StarterIds1;
  workspace_id: WorkspaceId1;
}
export interface PatchMapLineupRequest {
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion2;
  idempotency_key: IdempotencyKey3;
  players?: Players1;
  schema_version: SchemaVersion3;
  starter_ids?: StarterIds2;
  substitutions?: Substitutions;
  workspace_id: WorkspaceId2;
}
export interface NextMapRequest {
  blue_team_id?: BlueTeamId2;
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion3;
  first_pick_team_id?: FirstPickTeamId1;
  idempotency_key: IdempotencyKey4;
  reserve_pick?: ReservePick;
  schema_version: SchemaVersion4;
  workspace_id: WorkspaceId3;
}
export interface AssessPlanRequest {
  attached_scouting_findings?: AttachedScoutingFindings;
  branch_id?: BranchId;
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion4;
  idempotency_key: IdempotencyKey5;
  intent?: CoachIntent | null;
  operation: Operation;
  schema_version: SchemaVersion5;
  scouting_finding?: AttachedScoutingFinding | null;
  workspace_id: WorkspaceId4;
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
  expected_state_version: ExpectedStateVersion5;
  idempotency_key: IdempotencyKey6;
  mark_id: MarkId;
  schema_version: SchemaVersion6;
  workspace_id: WorkspaceId5;
}
export interface DraftActionRequest {
  action: DraftActionInput;
  context_ref: ContextReference;
  expected_draft_version: ExpectedDraftVersion;
  expected_state_version: ExpectedStateVersion6;
  idempotency_key: IdempotencyKey7;
  schema_version: SchemaVersion7;
  workspace_id: WorkspaceId6;
}
export interface DraftActionInput {
  acting_team_id: ActingTeamId;
  champion_id: ChampionId;
  kind: Kind;
}
export interface DraftLockRequest {
  context_ref: ContextReference;
  expected_draft_version: ExpectedDraftVersion1;
  expected_state_version: ExpectedStateVersion7;
  idempotency_key: IdempotencyKey8;
  schema_version: SchemaVersion8;
  workspace_id: WorkspaceId7;
}
export interface PracticeCopyRequest {
  context_ref: ContextReference;
  expected_draft_version: ExpectedDraftVersion2;
  expected_state_version: ExpectedStateVersion8;
  idempotency_key: IdempotencyKey9;
  preview_hash?: PreviewHash;
  schema_version: SchemaVersion9;
  workspace_id: WorkspaceId8;
}
export interface PracticePreview {
  actions: Actions;
  assignments: Assignments;
  bans: Bans;
  complete: Complete;
  draft_id: DraftId;
  draft_version: DraftVersion;
  locked: Locked;
  next_action: DraftNextAction | null;
  picks: Picks;
  pool: Pool;
  preview_hash: PreviewHash1;
  selection?: MapSelection | null;
}
export interface DraftActionView {
  acting_team_id: ActingTeamId1;
  action_id: ActionId;
  champion_id: ChampionId1;
  kind: Kind1;
}
export interface Assignments {
  [k: string]: PracticeSlot[];
}
export interface PracticeSlot {
  basis: Basis;
  champion_id: ChampionId2;
  count: Count;
  fixed: Fixed;
  outside_pool: OutsidePool;
  role: Role1;
  total: Total;
}
export interface DraftNextAction {
  acting_team_id: ActingTeamId2;
  kind: Kind2;
}
export interface Picks {
  [k: string]: string[];
}
export interface ChampionView {
  available: Available;
  champion_id: ChampionId3;
  name: Name;
  reasons: Reasons;
}
export interface MapSelection {
  basis: Basis1;
  blue_team_id: BlueTeamId3;
  first_pick_team_id: FirstPickTeamId2;
  missing_reason: MissingReason;
  red_team_id: RedTeamId;
  second_pick_team_id: SecondPickTeamId;
  selection_right_team_id: SelectionRightTeamId;
  side_missing_reason?: SideMissingReason;
  source_id: SourceId;
}
export interface MapNote {
  carry_to_next?: CarryToNext;
  created_by: CreatedBy;
  game_ms?: GameMs;
  map_no: MapNo;
  note_id: NoteId;
  source: Source;
  text: Text;
  updated_at: UpdatedAt;
}
export interface MapNoteRequest {
  carry_to_next?: CarryToNext1;
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion9;
  game_ms?: GameMs1;
  idempotency_key: IdempotencyKey10;
  note_id?: NoteId1;
  schema_version: SchemaVersion10;
  source?: Source1;
  text: Text1;
  workspace_id: WorkspaceId9;
}
export interface RoleTask {
  audience?: Audience;
  fallback: Fallback1;
  phase: Phase;
  revoked_at?: RevokedAt;
  role: Role2;
  source_note_id?: SourceNoteId;
  task_id: TaskId;
  trigger: Trigger;
  updated_at: UpdatedAt1;
  updated_by: UpdatedBy;
}
export interface RoleTaskInput {
  audience?: Audience1;
  fallback: Fallback2;
  phase: Phase1;
  revoke?: Revoke;
  role: Role3;
  source_note_id?: SourceNoteId1;
  task_id?: TaskId1;
  trigger: Trigger1;
}
export interface RoleTaskRequest {
  audience?: Audience2;
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion10;
  fallback: Fallback3;
  idempotency_key: IdempotencyKey11;
  phase: Phase2;
  revoke?: Revoke1;
  role: Role4;
  schema_version: SchemaVersion11;
  source_note_id?: SourceNoteId2;
  task_id?: TaskId2;
  trigger: Trigger2;
  workspace_id: WorkspaceId10;
}
export interface RoleTaskBatchRequest {
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion11;
  idempotency_key: IdempotencyKey12;
  revoke_active_brief?: RevokeActiveBrief;
  schema_version: SchemaVersion12;
  tasks: Tasks;
  workspace_id: WorkspaceId11;
}
export interface ReviewedRoleTask {
  audience?: Audience3;
  fallback: Fallback4;
  phase: Phase3;
  revoke?: Revoke2;
  role: Role5;
  source_note_id?: SourceNoteId3;
  task_id?: TaskId3;
  trigger: Trigger3;
}
export interface ResultCorrection {
  correction_id: CorrectionId;
  map_no: MapNo1;
  new_winner_team_id: NewWinnerTeamId;
  previous_winner_team_id: PreviousWinnerTeamId;
  reason: Reason;
  recorded_at: RecordedAt;
  recorded_by: RecordedBy;
}
export interface RecordMapResultRequest {
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion12;
  idempotency_key: IdempotencyKey13;
  reason?: Reason1;
  schema_version: SchemaVersion13;
  winner_team_id: WinnerTeamId1;
  workspace_id: WorkspaceId12;
}
export interface BriefSnapshot {
  brief_id: BriefId;
  brief_version: BriefVersion;
  context_hash: ContextHash1;
  issued_at: IssuedAt;
  issued_by: IssuedBy;
  map_no: MapNo2;
  plan_version: PlanVersion;
  revoked_at?: RevokedAt1;
  revoked_reason?: RevokedReason;
  status: Status;
}
export interface IssueBriefRequest {
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion13;
  idempotency_key: IdempotencyKey14;
  schema_version: SchemaVersion14;
  workspace_id: WorkspaceId13;
}
export interface RevokeBriefRequest {
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion14;
  idempotency_key: IdempotencyKey15;
  reason?: Reason2;
  schema_version: SchemaVersion15;
  workspace_id: WorkspaceId14;
}
export interface DualBriefExportResponse {
  audience: Audience4;
  brief_id: BriefId1;
  brief_version: BriefVersion1;
  content: Content;
  context_hash: ContextHash2;
  export_id: ExportId;
  format: Format;
  map_no: MapNo3;
}
export interface ActivatePlanRequest {
  context_ref: ContextReference;
  edits?: CoachPlanEdits | null;
  expected_plan_version: ExpectedPlanVersion;
  expected_state_version: ExpectedStateVersion15;
  idempotency_key: IdempotencyKey16;
  originating_context_hash: OriginatingContextHash;
  record_only?: RecordOnly;
  schema_version: SchemaVersion16;
  selected_revision: SelectedRevision;
  workspace_id: WorkspaceId15;
}
export interface CoachPlanEdits {
  fallback_plan: FallbackPlan;
  map_objectives: MapObjectives;
  series_intent: SeriesIntent;
  win_condition: WinCondition1;
}
export interface ReplayCommandRequest {
  command: Command;
  context_ref: ContextReference;
  cursor_game_ms?: CursorGameMs;
  expected_state_version: ExpectedStateVersion16;
  idempotency_key: IdempotencyKey17;
  schema_version: SchemaVersion17;
  workspace_id: WorkspaceId16;
}
export interface CoachResponseRequest {
  context_ref: ContextReference;
  expected_response_id?: ExpectedResponseId;
  expected_state_version: ExpectedStateVersion17;
  idempotency_key: IdempotencyKey18;
  response: Response;
  schema_version: SchemaVersion18;
  workspace_id: WorkspaceId17;
}
/**
 * A coach attests to seeing this specific action at the current replay cursor.
 */
export interface ExecutionObservationRequest {
  context_ref: ContextReference;
  expected_response_id: ExpectedResponseId1;
  expected_state_version: ExpectedStateVersion18;
  game_ms: GameMs2;
  idempotency_key: IdempotencyKey19;
  observed_action_id: ObservedActionId;
  schema_version: SchemaVersion19;
  source: Source2;
  workspace_id: WorkspaceId18;
}
export interface WorkspaceSnapshot {
  active_brief?: BriefSnapshot | null;
  active_series_plan?: PlanRevision | null;
  assessment?: AssessmentView | null;
  attached_scouting_findings?: AttachedScoutingFindings2;
  briefs?: Briefs;
  carried_adaptation?: ReviewAdaptationView | null;
  carried_notes?: CarriedNotes;
  context: DecisionContext;
  context_ref: ContextReference;
  draft: DraftView;
  later_map_meta?: LaterMapMeta | null;
  map_notes?: MapNotes;
  model_result: ModelResultView;
  notice: Notice;
  plan: PlanView | null;
  readiness?: Readiness | null;
  recommendations: Recommendations;
  replay: ReplayView | null;
  review: ReviewView | null;
  review_adaptation?: ReviewAdaptationView | null;
  revision_comparison?: RevisionComparison | null;
  roster?: RosterView | null;
  ruleset: RulesetView;
  schema_version: SchemaVersion25;
  series: SeriesView;
  series_projection?: SeriesProjection | null;
  staff_action_history?: StaffActionHistory;
  stage: Stage;
  synthetic: Synthetic1;
  timing_window: ReplayWindow | null;
  workspace_id: WorkspaceId23;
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
  map_objectives: MapObjectives1;
  originating_context_ref: ContextReference;
  parent_version: ParentVersion;
  plan_id: PlanId;
  plan_version: PlanVersion1;
  role_tasks?: RoleTasks;
  scenario_options: ScenarioOptions;
  schema_version: SchemaVersion20;
  series_intent: SeriesIntent1;
  timing_window_ids: TimingWindowIds;
  workspace_id: WorkspaceId19;
}
export interface ActivationRecord {
  activated_at: ActivatedAt;
  actor_id: ActorId;
  context_hash: ContextHash3;
}
export interface AssessmentView {
  assessment_stale?: AssessmentStale;
  attached_scouting_findings?: AttachedScoutingFindings1;
  author_kind: AuthorKind1;
  branches: Branches;
  cutoff: Cutoff1;
  game_no: GameNo2;
  intent: CoachIntent;
  limitations: Limitations;
  lineup_confirmed_at?: LineupConfirmedAt1;
  manual_draft?: ManualDraft;
  patch: PatchDependency;
  patch_id: PatchId1;
  playbook_review?: PlaybookReview | null;
  pool_basis?: PoolBasis;
  pool_basis_caveats?: PoolBasisCaveats;
  ruleset_id: RulesetId1;
  selected_branch_id: SelectedBranchId;
  side: Side;
  tendency: OpponentTendency;
}
export interface AssessedBranch {
  actions: Actions1;
  assignments?: Assignments1;
  assumption: Assumption;
  branch_id: BranchId2;
  evidence_ids: EvidenceIds1;
  label: Label;
  next_pool: NextPool;
  patch_effect: PatchEffect;
  pick_id: PickId;
  readiness?: Readiness | null;
}
export interface AssessedDraftAction {
  acting_team_id: ActingTeamId3;
  champion_id: ChampionId4;
  kind: Kind3;
}
export interface Readiness {
  assignments: Assignments2;
  fallback: Fallback5;
  lineup_confirmed_at: LineupConfirmedAt;
  reason: Reason3;
  stale: Stale;
  status: Status1;
}
export interface Assignments2 {
  [k: string]: string;
}
export interface PatchDependency {
  available_at: AvailableAt;
  champion_id: ChampionId5;
  change: Change;
  current_ready_ms: CurrentReadyMs;
  from_patch: FromPatch;
  previous_ready_ms: PreviousReadyMs;
  source_id: SourceId1;
  to_patch: ToPatch;
}
/**
 * Immutable proposal input, never authoritative proof of league or roster eligibility.
 */
export interface PlaybookReview {
  ally_slots?: AllySlots;
  blueprint_id: BlueprintId;
  era_id?: EraId;
  fallback_plan: FallbackPlan1;
  from_patch?: FromPatch1;
  league_cohort?: LeagueCohort;
  lineup_confirmed_at: LineupConfirmedAt2;
  opponent_frame?: OpponentFrame | null;
  passport_basis?: PassportBasis;
  patch_id: PatchId2;
  pick_order: PickOrder1;
  reserve_basis: ReserveBasis;
  reserve_fit?: ReserveFit;
  roster_fit?: RosterFit;
  scope: Scope;
  source_blueprint_id: SourceBlueprintId;
  source_version: SourceVersion;
  structural_passport?: StructuralPassport | null;
  title: Title;
  version: Version;
  win_condition: WinCondition2;
}
export interface BlueprintSlot {
  champion_id: ChampionId6;
  note?: Note;
  role: Role6;
}
export interface OpponentFrame {
  mode?: Mode;
  preparation_exclusions?: PreparationExclusions;
  scouting_team_id?: ScoutingTeamId;
  slots?: Slots;
  workspace_id?: WorkspaceId20;
}
export interface StructuralPassport {
  damage_ad_avg_pct: DamageAdAvgPct;
  damage_ap_avg_pct: DamageApAvgPct;
  damage_profile_label: DamageProfileLabel;
  ddragon_build: DdragonBuild;
  disengage_max: DisengageMax;
  engage_avg: EngageAvg;
  engage_max: EngageMax;
  evaluated_slots: EvaluatedSlots;
  gaps: Gaps;
  passport_basis: PassportBasis1;
  range_counts: RangeCounts;
  scaling_counts: ScalingCounts;
  structural_coverage_count: StructuralCoverageCount;
  waveclear_counts: WaveclearCounts;
}
export interface StructuralGap {
  code: Code;
  remediation_hint: RemediationHint;
  severity: Severity;
  summary: Summary1;
}
export interface RangeCounts {
  [k: string]: number;
}
export interface ScalingCounts {
  [k: string]: number;
}
export interface WaveclearCounts {
  [k: string]: number;
}
export interface OpponentTendency {
  cutoff: Cutoff2;
  denominator: Denominator1;
  filters: Filters;
  finding: Finding;
  game_ids: GameIds;
  games: Games;
  numerator: Numerator;
  source_id: SourceId2;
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
  status: Status2;
  target_game_no: TargetGameNo;
}
export interface PlanDiffEntry {
  after: After;
  before: Before;
  evidence_basis: EvidenceBasis1;
  evidence_ids: EvidenceIds3;
  field: Field;
  label: Label1;
  reason: Reason4;
}
export interface DecisionContext {
  as_of: AsOf1;
  availability_basis: AvailabilityBasis;
  branch_id: BranchId3;
  context_missing_reasons: ContextMissingReasons;
  cursor_game_ms: CursorGameMs1;
  dataset_version: DatasetVersion;
  feature_set_version: FeatureSetVersion;
  game_no: GameNo3;
  generation_id: GenerationId;
  history_cutoff: HistoryCutoff;
  map_id: MapId;
  mode: Mode1;
  model_bundle_version: ModelBundleVersion;
  opponent_belief_version: OpponentBeliefVersion;
  patch_id: PatchId3;
  perspective: Perspective;
  plan_id: PlanId2;
  plan_version: PlanVersion2;
  policy_id: PolicyId;
  policy_version: PolicyVersion;
  replay_session_id: ReplaySessionId;
  ruleset_id: RulesetId2;
  schema_version: SchemaVersion21;
  series_context_id: SeriesContextId;
  series_context_version: SeriesContextVersion;
  series_id: SeriesId;
  snapshot_hash: SnapshotHash;
  state_id: StateId;
  state_version: StateVersion;
  visibility_scope: VisibilityScope;
  workspace_id: WorkspaceId21;
}
export interface ContextMissingReasons {
  [k: string]: string;
}
export interface Perspective {
  kind: Kind4;
  team_id: TeamId1;
}
export interface DraftView {
  actions: Actions2;
  bans: Bans1;
  complete: Complete1;
  draft_id: DraftId1;
  draft_version: DraftVersion1;
  locked: Locked1;
  next_action: DraftNextAction | null;
  picks: Picks1;
  pool: Pool1;
  selection?: MapSelection | null;
}
export interface Picks1 {
  [k: string]: string[];
}
export interface LaterMapMeta {
  champion_id: ChampionId7;
  cohorts: Cohorts;
  cutoff: Cutoff3;
  max_games: MaxGames;
  patch_id: PatchId4;
  ruleset_id: RulesetId3;
  source_id: SourceId3;
}
export interface MapCohort {
  available_games: AvailableGames;
  eligible_games: EligibleGames;
  game_ids: GameIds1;
  game_no: GameNo4;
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
  schema_version: SchemaVersion22;
  status: Status3;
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
  map_objectives: MapObjectives2;
  originating_context_ref: ContextReference;
  parent_version: ParentVersion1;
  plan_id: PlanId3;
  plan_version: PlanVersion3;
  role_tasks?: RoleTasks1;
  scenario_options: ScenarioOptions1;
  schema_version: SchemaVersion23;
  series_intent: SeriesIntent2;
  timing_window_ids: TimingWindowIds1;
  title: Title1;
  workspace_id: WorkspaceId22;
}
export interface RecommendationView {
  action_basis: ActionBasis;
  action_text: ActionText;
  coach_response: CoachResponse;
  context_ref: ContextReference;
  created_cursor_game_ms?: CreatedCursorGameMs;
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
  plan_version: PlanVersion4;
  prerequisites: Prerequisites1;
  recommendation_id: RecommendationId1;
  revision: Revision;
  schema_version: SchemaVersion24;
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
  at_end?: AtEnd;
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
  game_ms: GameMs3;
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
  game_no: GameNo5;
  projected_scores: ProjectedScores;
  winner_team_id: WinnerTeamId2;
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
  game_ms: GameMs4;
  label: Label5;
}
export interface ReviewView {
  accepted_options: AcceptedOptions;
  game_no: GameNo6;
  lessons: Lessons;
  map_id: MapId1;
  next_pool?: NextPool1;
  observed_executions: ObservedExecutions;
  summary: Summary2;
  winner_team_id: WinnerTeamId3;
}
export interface RevisionComparison {
  changes: Changes;
  game_no: GameNo7;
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
  basis: Basis2;
  before: Before1;
  evidence_ids: EvidenceIds8;
  field: Field1;
  reason: Reason5;
}
export interface RosterView {
  lineups: Lineups;
  map_lineups?: MapLineups;
  options_by_player: OptionsByPlayer;
  players: Players2;
  status: Status4;
}
export interface LineupRecord {
  confirmed_at: ConfirmedAt;
  confirmed_by: ConfirmedBy;
  game_no: GameNo8;
  starter_ids: StarterIds3;
}
export interface MapLineups {
  [k: string]: {
    [k: string]: string;
  };
}
export interface OptionsByPlayer {
  [k: string]: string[];
}
export interface RulesetView {
  history_ban_restriction: HistoryBanRestriction;
  history_pick_restriction: HistoryPickRestriction;
  label: Label6;
  provenance: Provenance;
  ruleset_id: RulesetId4;
}
export interface SeriesView {
  backup?: SeriesBackup | null;
  completed_maps: CompletedMaps;
  fixture_id?: FixtureId1;
  game_no: GameNo10;
  label: Label7;
  max_games?: MaxGames1;
  origin?: Origin1;
  practice_source_id?: PracticeSourceId;
  reachable_games?: ReachableGames;
  reset_from?: ResetFrom;
  result_corrections?: ResultCorrections;
  series_id: SeriesId1;
  teams: Teams;
  wins_required: WinsRequired;
}
export interface SeriesBackup {
  restored_at?: RestoredAt;
  saved_at: SavedAt;
  successor_id: SuccessorId;
}
export interface CompletedMapView {
  bans: Bans2;
  blue_team_id?: BlueTeamId4;
  confirmed_at: ConfirmedAt1;
  corrections?: Corrections;
  game_no: GameNo9;
  history_basis?: HistoryBasis;
  map_id: MapId2;
  picks: Picks2;
  selection?: MapSelection | null;
  winner_team_id: WinnerTeamId4;
}
export interface Picks2 {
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
  ruleset_id?: RulesetId5;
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
  game_no: GameNo11;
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
export interface StaffActionHistoryEntry {
  action_id: ActionId2;
  actor_id: ActorId1;
  context_hash: ContextHash4;
  decision_state: DecisionState;
  kind: Kind11;
  map_no: MapNo4;
  parent_action_id?: ParentActionId;
  recorded_at: RecordedAt1;
  source_revision: SourceRevision;
  summary: Summary3;
}
export interface ReplayWindow {
  clock_basis: ClockBasis1;
  closing_conditions: ClosingConditions;
  earliest_game_ms: EarliestGameMs1;
  evidence_ids: EvidenceIds9;
  expiry_condition: ExpiryCondition;
  fallback: Fallback6;
  goal: Goal2;
  latest_game_ms: LatestGameMs1;
  latest_start_game_ms?: LatestStartGameMs;
  missing_reasons: MissingReasons1;
  next_check: NextCheck;
  opening_conditions: OpeningConditions;
  origin_context_ref: ContextReference;
  plan_id: PlanId5;
  plan_version: PlanVersion5;
  preparation_lead_time: PreparationLeadTime;
  prerequisites: Prerequisites2;
  schema_version: SchemaVersion26;
  status: Status5;
  status_reason?: StatusReason;
  window_id: WindowId;
}
export interface MissingReasons1 {
  [k: string]: string;
}
export interface NextCheck {
  clock_basis: ClockBasis2;
  condition: Condition2;
  game_ms: GameMs5;
}
export interface SeriesHistory {
  entries: Entries;
  has_more: HasMore;
}
export interface SeriesHistoryItem {
  game_no: GameNo12;
  label: Label8;
  patch_id: PatchId5;
  saved_at: SavedAt1;
  score: Score1;
  stage: Stage1;
  status: Status6;
  workspace_id: WorkspaceId24;
}
export interface PracticeSeriesListResponse {
  entries: Entries1;
}
export interface PracticeSeriesItem {
  game_no: GameNo13;
  label: Label9;
  patch_id: PatchId6;
  saved_at: SavedAt2;
  score: Score2;
  stage: Stage2;
  state_version: StateVersion1;
  workspace_id: WorkspaceId25;
}
export interface SavedSeriesListResponse {
  entries: Entries2;
  has_more: HasMore1;
}
export interface SavedSeriesItem {
  fixture_id: FixtureId2;
  game_no: GameNo14;
  is_practice: IsPractice;
  label: Label10;
  max_games: MaxGames3;
  origin: Origin2;
  patch_id: PatchId7;
  restored: Restored;
  saved_at: SavedAt3;
  score: Score3;
  stage: Stage3;
  state_version: StateVersion2;
  workspace_id: WorkspaceId26;
}
export interface FixtureMetadata {
  champions: Champions;
  description: Description2;
  draft_steps: DraftSteps;
  fixture_id: FixtureId3;
  label: Label11;
  schema_version: SchemaVersion27;
  synthetic: Synthetic2;
  teams: Teams1;
}
export interface FixtureChampion {
  champion_id: ChampionId8;
  name: Name2;
}
export interface CatalogView {
  champions: Champions1;
  checked_at: CheckedAt;
  locale: Locale;
  scope: Scope1;
  status: Status7;
  version: Version1;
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
  reason?: Reason6;
  status: Status8;
}
export interface PatchQuery {
  cutoff: Cutoff6;
  mode: Mode2;
  notes_revision?: NotesRevision;
  official_label: OfficialLabel;
  scope: Scope2;
  source_build: SourceBuild;
  stage_id?: StageId;
  tournament_id?: TournamentId;
}
export interface PatchEvidence {
  after: SpellSnapshot;
  available_at: AvailableAt2;
  before: SpellSnapshot;
  champion_id: ChampionId9;
  champion_key: ChampionKey;
  evidence_id: EvidenceId;
  mode: Mode3;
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
  context_hash: ContextHash5;
  cursor: Cursor;
  frame: RetrospectiveFrame;
  generation: Generation;
  official_pool: OfficialPool;
  perspective: Perspective1;
  schema_version: SchemaVersion28;
  session_id: SessionId1;
  source_file_sha256: SourceFileSha256;
  source_revision: SourceRevision1;
  team_visibility: TeamVisibility;
  version: Version2;
}
export interface RetrospectiveFrame {
  checkpoint: Checkpoint;
  clock_seconds: ClockSeconds;
  draft: Draft;
  dragon_observation?: DragonObservation;
  file_line: FileLine;
  map_number: MapNumber;
  phase: Phase4;
  previous_map_draft: PreviousMapDraft;
  teams: Teams2;
  winner: Winner;
}
export interface ObservedDraftAction {
  champion: Champion;
  kind: Kind12;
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
  context_hash: ContextHash6;
  cursor: Cursor1;
  expected_version: ExpectedVersion;
  idempotency_key: IdempotencyKey20;
  schema_version: SchemaVersion29;
}
export interface DelayedSeriesView {
  declared_source_delay_seconds: DeclaredSourceDelaySeconds;
  failure: Failure;
  last_successful_fetch_age_seconds: LastSuccessfulFetchAgeSeconds;
  last_successful_fetch_at: LastSuccessfulFetchAt;
  mode: Mode4;
  revision: Revision3;
  schema_version: SchemaVersion30;
  series_id: SeriesId2;
  snapshot: DelayedSeriesSnapshot | null;
  status: Status9;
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
  score: Score4;
  team_id: TeamId3;
}
export interface StartTimedReplay {
  source: Source3;
}
export interface ControlTimedReplay {
  command: Command2;
}
export interface TimedReplayView {
  availability: Availability1;
  cursor: Cursor2;
  error: Error;
  frame: RetrospectiveFrame | null;
  mode: Mode5;
  objective_review?: ObjectiveReview;
  perspective: Perspective2;
  replay_warnings?: ReplayWarnings;
  session_id: SessionId2;
  source: Source4;
  source_file_sha256: SourceFileSha2561;
  source_revision: SourceRevision2;
  speed: Speed;
  status: Status10;
}
export interface ScoutingTeamsResponse {
  default_as_of: DefaultAsOf;
  earliest_release: EarliestRelease;
  embargo_hours: EmbargoHours;
  latest_release: LatestRelease;
  model_admission: ModelAdmission;
  patches: Patches;
  schema_version: SchemaVersion31;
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
  access_findings?: AccessFindings;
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
  schema_version: SchemaVersion32;
  series_adaptation: SeriesAdaptationSummary;
  source_mode: SourceMode2;
  spatial: SpatialProxySummary;
  synthetic: Synthetic4;
  team_id: TeamId5;
  team_name: TeamName1;
}
export interface AccessFindings {
  [k: string]: ScoutingFindingCandidate;
}
export interface ScoutingFindingCandidate {
  adjusted_p_value?: AdjustedPValue;
  axis: Axis1;
  caveat: Caveat;
  cutoff: Cutoff7;
  denominator: Denominator2;
  evidence_basis: EvidenceBasis3;
  finding_id: FindingId1;
  suggested_assumption: SuggestedAssumption;
  summary: Summary4;
  title: Title2;
  visibility: Visibility1;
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
  role: Role7;
  top_champions: TopChampions;
}
export interface ChampionFrequency {
  champion_name: ChampionName;
  count: Count1;
  share: Share;
}
export interface SeriesAdaptationSummary {
  after_ban?: AfterBan;
  champions_tested?: ChampionsTested;
  comparisons?: Comparisons;
  complete_draft_maps: CompleteDraftMaps;
  complete_draft_series: CompleteDraftSeries;
  evidence_basis: EvidenceBasis6;
  games: Games2;
  paired_series_count?: PairedSeriesCount;
}
export interface BanFollowUp {
  ban: Ban;
  count: Count2;
  maps: Maps;
  pick: Pick;
}
export interface AccessComparison {
  champion_name: ChampionName1;
  game_one: OpenSample;
  game_three_plus: OpenSample;
}
export interface OpenSample {
  k_picked: KPicked;
  n_open: NOpen;
  unknown_count: UnknownCount;
  wilson_95: Wilson951;
}
export interface SeriesGameDraftSummary {
  ban_actions: BanActions;
  game_number: GameNumber1;
  maps: Maps1;
  opening_access?: OpeningAccess;
  pick_actions: PickActions;
  recall?: DraftRecall | null;
  series: Series;
  top_bans: TopBans;
  top_picks: TopPicks;
}
export interface OpeningAccess1 {
  b1_first?: B1First;
  b1_open?: B1Open;
  b1_picked?: B1Picked;
  banned: Banned;
  champion_name: ChampionName2;
  first_team_pick?: FirstTeamPick;
  open_maps: OpenMaps;
  picked_when_open: PickedWhenOpen;
  prior_pick: PriorPick;
  taken: Taken;
  unknown: Unknown1;
}
export interface DraftRecall {
  actual_picks: ActualPicks;
  earlier_maps: EarlierMaps;
  frequent_picks: FrequentPicks;
  missed_access?: MissedAccess;
  released_at: ReleasedAt1;
}
export interface MissedAccess {
  [k: string]: string;
}
export interface ChampionPriority {
  access_exclusions?: AccessExclusions;
  champion_name: ChampionName3;
  count: Count3;
  first_turn_k?: FirstTurnK;
  k_picked?: KPicked1;
  n_open?: NOpen1;
  n_total?: NTotal;
  pick_when_open_rate?: PickWhenOpenRate;
  share: Share1;
  unknown_count?: UnknownCount1;
}
export interface AccessExclusions {
  banned: Banned1;
  prior_pick: PriorPick1;
  taken: Taken1;
}
export interface SpatialProxySummary {
  caveat: Caveat1;
  evidence_basis: EvidenceBasis7;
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
  context_hash: ContextHash7;
  draft_id: DraftId2;
  draft_version: DraftVersion2;
  effective_release_cutoff: EffectiveReleaseCutoff1;
  embargo_hours: EmbargoHours2;
  flex_by_team: FlexByTeam;
  game_no: GameNo15;
  legal_pool_size: LegalPoolSize;
  limitations: Limitations4;
  m01_map_win: M01MapWinAbstention;
  model_id: ModelId1;
  model_weights_sha256: ModelWeightsSha256;
  other_count: OtherCount;
  other_mass: OtherMass;
  patch_id: PatchId8;
  phase: Phase5;
  pool_basis: PoolBasis2;
  pool_basis_caveats: PoolBasisCaveats2;
  probability_sum: ProbabilitySum;
  regime_admission_status?: RegimeAdmissionStatus;
  schema_version: SchemaVersion33;
  serving_admission: ServingAdmission1;
  shadow_status: ShadowStatus;
  source_mode: SourceMode3;
  status: Status14;
  synthetic: Synthetic5;
  top_k: TopK;
  turn: Turn;
  workspace_id: WorkspaceId27;
}
export interface DraftRangeCandidate {
  champion_id: ChampionId10;
  champion_name: ChampionName4;
  probability: Probability1;
  rank: Rank;
  riot_catalog_image_url?: RiotCatalogImageUrl;
}
export interface TeamFlexAssignment {
  assignment_count: AssignmentCount;
  entropy_bits: EntropyBits;
  picks: Picks3;
  side: Side4;
  status: Status12;
  team_id: TeamId6;
  team_name: TeamName2;
  top_assignment_probability?: TopAssignmentProbability;
  unassigned_mass: UnassignedMass;
}
export interface FlexPickMarginal {
  basis: Basis3;
  champion_id: ChampionId11;
  champion_name: ChampionName5;
  resolved_role?: ResolvedRole;
  role_marginals: RoleMarginals;
  status: Status11;
}
export interface RoleMarginals {
  [k: string]: number;
}
export interface M01MapWinAbstention {
  estimate?: Estimate1;
  message?: Message1;
  reason_code?: ReasonCode;
  serving_admission?: ServingAdmission;
  status?: Status13;
}
export interface PlanMonitorResponse {
  active_window: MacroTimingWindow;
  as_of_seconds: AsOfSeconds;
  availability_basis: AvailabilityBasis1;
  branch_id: BranchId7;
  context_hash: ContextHash8;
  detail_step_seconds?: DetailStepSeconds;
  game_no: GameNo16;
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
  schema_version: SchemaVersion34;
  scrim_admission_status?: ScrimAdmissionStatus;
  source_mode: SourceMode4;
  synthetic: Synthetic6;
  workspace_id: WorkspaceId28;
}
export interface MacroTimingWindow {
  changed_prerequisite: ChangedPrerequisite;
  consequence: Consequence;
  earliest_game_ms: EarliestGameMs2;
  evidence_basis: EvidenceBasis8;
  fallback: Fallback7;
  latest_feasible_start_ms: LatestFeasibleStartMs;
  objective_name: ObjectiveName;
  plan_id: PlanId6;
  plan_version: PlanVersion6;
  preparation_lead_time_ms: PreparationLeadTimeMs;
  prerequisites: Prerequisites3;
  ready_deadline_ms: ReadyDeadlineMs;
  recommendation_lifecycle: RecommendationLifecycle;
  status: Status16;
  status_reason: StatusReason1;
  visibility_basis: VisibilityBasis1;
  window_id: WindowId1;
}
export interface MonitorPrerequisite {
  detail: Detail;
  evidence_basis: EvidenceBasis9;
  evidence_ids?: EvidenceIds10;
  label: Label12;
  observed_at_seconds?: ObservedAtSeconds;
  prerequisite_id: PrerequisiteId;
  reason_code?: ReasonCode1;
  required_for_window: RequiredForWindow;
  satisfied: Satisfied;
  status: Status15;
  visibility_basis: VisibilityBasis;
}
export interface M08DynamicWinAbstention {
  estimate?: Estimate2;
  message?: Message2;
  reason_code?: ReasonCode2;
  serving_admission?: ServingAdmission2;
  status?: Status17;
}
export interface MonitorEpisodeMark {
  adaptation_alternatives?: AdaptationAlternatives;
  availability_basis: AvailabilityBasis2;
  changed_prerequisite: ChangedPrerequisite1;
  consequence: Consequence1;
  evidence_basis: EvidenceBasis11;
  fallback: Fallback8;
  game_clock_seconds: GameClockSeconds;
  later_correction?: MonitorLaterCorrection | null;
  latest_feasible_start_ms: LatestFeasibleStartMs1;
  mark_id: MarkId2;
  original_evidence: MonitorMarkEvidence;
  perspective: Perspective;
  plan_id: PlanId7;
  plan_version: PlanVersion7;
  source_cursor: SourceCursor2;
  visibility_basis: VisibilityBasis3;
}
export interface AdaptationAlternative {
  alternative_id: AlternativeId2;
  evidence_basis: EvidenceBasis10;
  evidence_ids: EvidenceIds11;
  label: Label13;
  proposed_fallback: ProposedFallback;
  proposed_objective_focus: ProposedObjectiveFocus;
  proposed_prerequisite_threshold: ProposedPrerequisiteThreshold;
  rationale: Rationale;
}
export interface MonitorLaterCorrection {
  arrived_at_seconds: ArrivedAtSeconds;
  corrected_prerequisite_status: CorrectedPrerequisiteStatus;
  correction_id: CorrectionId1;
  impact_summary: ImpactSummary;
  reason_code: ReasonCode3;
  reverted_event_id: RevertedEventId;
  source_cursor: SourceCursor;
  view_kind?: ViewKind;
}
export interface MonitorMarkEvidence {
  changed_prerequisite: ChangedPrerequisite2;
  evidence_basis: EvidenceBasis12;
  evidence_ids: EvidenceIds12;
  game_clock_seconds: GameClockSeconds1;
  prerequisite_status: PrerequisiteStatus;
  source_cursor: SourceCursor1;
  summary: Summary5;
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
  evidence_basis: EvidenceBasis13;
  reason?: Reason7;
  seconds: Seconds;
  ultimate_casts_observed: UltimateCastsObserved;
  visibility_basis: VisibilityBasis4;
  void_grubs_allied?: VoidGrubsAllied;
  void_grubs_enemy?: VoidGrubsEnemy;
  window_status: WindowStatus1;
}
export interface MonitorWindowDetailResponse {
  context_hash: ContextHash9;
  end_seconds: EndSeconds;
  evidence_basis: EvidenceBasis14;
  frame_count: FrameCount;
  frames: Frames;
  game_no: GameNo17;
  map_id: MapId4;
  max_span_seconds?: MaxSpanSeconds;
  perspective: Perspective;
  redacted_observer_fields?: RedactedObserverFields1;
  schema_version: SchemaVersion35;
  source_mode: SourceMode5;
  start_seconds: StartSeconds;
  step_seconds?: StepSeconds;
  synthetic: Synthetic7;
  visibility_basis: VisibilityBasis6;
  workspace_id: WorkspaceId29;
}
export interface MonitorDetailFrame {
  evidence_basis: EvidenceBasis15;
  npcs: Npcs;
  players: Players3;
  reason?: Reason8;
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
  role?: Role8;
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
  email?: Email;
  email_registration_enabled?: EmailRegistrationEnabled;
  flyquest_jayce?: PublicGameTwoSample | null;
  google_oidc_enabled?: GoogleOidcEnabled;
  grants?: Grants;
  memberships?: Memberships;
  principal: StaffPrincipalView | null;
  public_free_tier_enabled?: PublicFreeTierEnabled;
  schema_version: SchemaVersion36;
  user_id?: UserId;
}
export interface PublicGameTwoSample {
  as_of: AsOf4;
  first_turn_k: FirstTurnK1;
  k_picked: KPicked2;
  maps: Maps2;
  n_open: NOpen2;
  picked: Picked;
}
export interface TeamMembershipView {
  role: Role9;
  team_id: TeamId7;
}
export interface StaffPrincipalView {
  actor_id: ActorId2;
  display_name: DisplayName1;
  role: Role10;
  team_id: TeamId8;
}
export interface EmailLoginRequest {
  email: Email1;
  password: Password;
}
export interface EmailRegisterRequest {
  display_name?: DisplayName2;
  email: Email2;
  password: Password1;
}
export interface TeamSwitchRequest {
  team_id: TeamId9;
}
export interface HostedRedeemTicketRequest {
  display_name?: DisplayName3;
  password: Password2;
  ticket: Ticket;
}
export interface HostedRecoverRequest {
  email: Email3;
}
export interface HostedEndSessionRequest {
  all_sessions?: AllSessions;
  session_id?: SessionId3;
}
export interface HostedOkResponse {
  ok?: Ok;
}
export interface HostedSessionView {
  created_at: CreatedAt;
  current: Current;
  expires_at: ExpiresAt;
  role: Role11;
  session_id: SessionId4;
  team_id: TeamId10;
}
export interface HostedSessionsResponse {
  sessions: Sessions;
}
export interface HostedTeamInviteRequest {
  email: Email4;
  grants?: Grants1;
  role?: Role12;
}
export interface HostedInviteResponse {
  email: Email5;
  expires_at: ExpiresAt1;
  grants: Grants2;
  role: Role13;
  status: Status18;
  team_id: TeamId11;
  ticket_id: TicketId;
}
export interface HostedMemberUpdateRequest {
  expected_revision: ExpectedRevision;
  grants?: Grants3;
  role?: Role14;
  status?: Status19;
}
export interface HostedMemberView {
  display_name: DisplayName4;
  email: Email6;
  grants: Grants4;
  member_id: MemberId;
  revision: Revision4;
  role: Role15;
  status: Status20;
  team_id: TeamId12;
  user_id: UserId1;
}
export interface HostedMembersResponse {
  members: Members;
  team_id: TeamId13;
}
export interface OidcStartResponse {
  authorization_url: AuthorizationUrl;
  state: State;
}
export interface BlueprintListResponse {
  blueprints: Blueprints;
}
export interface PlaybookBlueprintView {
  ally_slots?: AllySlots1;
  author_display_name: AuthorDisplayName;
  author_user_id: AuthorUserId;
  blueprint_id: BlueprintId1;
  created_at_utc: CreatedAtUtc;
  era_id?: EraId1;
  fallback_plan: FallbackPlan2;
  from_patch?: FromPatch2;
  league_cohort?: LeagueCohort1;
  linked_workspace_id: LinkedWorkspaceId;
  opponent_frame?: OpponentFrame | null;
  owner_team_id: OwnerTeamId;
  owner_user_id: OwnerUserId;
  patch_id: PatchId9;
  scope: Scope3;
  source_blueprint_id: SourceBlueprintId1;
  source_version: SourceVersion1;
  status: Status21;
  structural_passport?: StructuralPassport | null;
  title: Title3;
  updated_at_utc: UpdatedAtUtc;
  version: Version3;
  win_condition: WinCondition3;
}
export interface CreateBlueprintRequest {
  ally_slots?: AllySlots2;
  approve?: Approve;
  era_id?: EraId2;
  fallback_plan: FallbackPlan3;
  from_patch?: FromPatch3;
  league_cohort?: LeagueCohort2;
  opponent_frame?: OpponentFrame | null;
  patch_id: PatchId10;
  scope?: Scope4;
  structural_passport?: StructuralPassport | null;
  title: Title4;
  win_condition: WinCondition4;
}
export interface UpdateBlueprintRequest {
  ally_slots?: AllySlots3;
  era_id?: EraId3;
  expected_version: ExpectedVersion1;
  fallback_plan?: FallbackPlan4;
  from_patch?: FromPatch4;
  league_cohort?: LeagueCohort3;
  opponent_frame?: OpponentFrame | null;
  patch_id?: PatchId11;
  structural_passport?: StructuralPassport | null;
  title?: Title5;
  win_condition?: WinCondition5;
}
export interface BlueprintVersion {
  expected_version: ExpectedVersion2;
}
export interface ForkBlueprintRequest {
  expected_version?: ExpectedVersion3;
}
export interface PublishBlueprintRequest {
  approve?: Approve1;
  expected_version?: ExpectedVersion4;
}
export interface SendToWorkspaceRequest {
  context_ref?: ContextReference | null;
  expected_state_version?: ExpectedStateVersion19;
  expected_version: ExpectedVersion5;
  pick_order?: PickOrder2;
  reserve_pick?: ReservePick1;
  workspace_id: WorkspaceId30;
}
export interface SendToWorkspaceResponse {
  blueprint: PlaybookBlueprintView;
  workspace: WorkspaceSnapshot;
}
export interface AgentAskRequest {
  as_of_seconds?: AsOfSeconds1;
  context_ref: ContextReference;
  expected_state_version: ExpectedStateVersion20;
  focus?: Focus;
  include_correction?: IncludeCorrection1;
  perspective?: Perspective | null;
  question: Question;
  schema_version?: SchemaVersion37;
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
  game_no: GameNo18;
  generation_id: GenerationId1;
  intent: Intent;
  limitations?: Limitations6;
  pool_basis: PoolBasis4;
  pool_basis_caveats: PoolBasisCaveats3;
  question: Question1;
  schema_version?: SchemaVersion38;
  sections: AgentAnswerSections;
  serving_admission?: ServingAdmission3;
  stage: Stage4;
  state_version: StateVersion3;
  status: Status22;
  summary: Summary7;
  verification: ClaimVerificationResult;
  workspace_id: WorkspaceId31;
}
export interface AgentCitation {
  as_of: AsOf5;
  citation_id: CitationId;
  evidence_basis: EvidenceBasis16;
  evidence_id: EvidenceId1;
  immutable_values?: ImmutableValues;
  pool_basis?: PoolBasis3;
  source_module: SourceModule;
  summary: Summary6;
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
export interface DraftForgeEvaluateRequest {
  ally_slots?: AllySlots4;
  from_patch?: FromPatch5;
  league?: League;
  limit?: Limit;
  next_role?: NextRole;
  opponent_frame?: OpponentFrame | null;
  override_scope?: OverrideScope;
  pool_workspace_id?: PoolWorkspaceId;
  search?: Search;
  sort_by?: SortBy;
  to_patch?: ToPatch1;
  unavailable_champions?: UnavailableChampions;
}
export interface DraftForgeEvaluateResponse {
  active_role?: ActiveRole;
  admitted_leagues: AdmittedLeagues;
  candidates: Candidates1;
  cohort_exclusion_policy: CohortExclusionPolicy;
  evidence_basis: EvidenceBasis17;
  excluded_scope: ExcludedScope;
  fearless_resilience: FearlessResilience;
  horizon: KbHorizon;
  kb_configured: KbConfigured;
  league_counts: LeagueCounts;
  license_tags: LicenseTags;
  locked: Locked2;
  m04_composition_model: CompositionAdmission;
  matchups: Matchups1;
  pool_basis: PoolBasis5;
  quarantine_summary: QuarantineSummary;
  scouting_picks: ScoutingPicks;
  selected_cohort: SelectedCohort;
  sqlite_sha256: SqliteSha256;
  structural_passport: StructuralPassport;
  synergies: Synergies1;
  synthetic: Synthetic8;
  total_matches: TotalMatches;
  unavailable_champions: UnavailableChampions1;
  universe: Universe;
  workspace_range: DraftRangeResponse | null;
}
export interface ForgeCandidate {
  bans: Bans3;
  blind_picks: BlindPicks1;
  blind_rate: BlindRate;
  champion_id: ChampionId12;
  coach_override: RosterComfortOverrideView | null;
  games: Games3;
  gaps_closed: GapsClosed;
  gaps_introduced: GapsIntroduced;
  lane_delta_15m_avg: LaneDelta15MAvg;
  lane_delta_15m_n: LaneDelta15MN;
  matchups: Matchups;
  objective_score_basis: ObjectiveScoreBasis;
  presence_rate: PresenceRate;
  prior_weight_m: PriorWeightM1;
  response_picks: ResponsePicks1;
  shrunk_win_rate: ShrunkWinRate1;
  sparse_support: SparseSupport2;
  structural_fit: StructuralFit;
  structural_profile: KbStructural | null;
  synergies: Synergies;
  wilson_95: Wilson953;
  wins: Wins1;
}
export interface RosterComfortOverrideView {
  author_display_name: AuthorDisplayName1;
  author_user_id: AuthorUserId1;
  champion_id: ChampionId13;
  coach_weight_delta?: CoachWeightDelta;
  comfort_tier: ComfortTier;
  note?: Note1;
  override_id: OverrideId;
  owner_team_id: OwnerTeamId1;
  owner_user_id: OwnerUserId1;
  player_label?: PlayerLabel1;
  player_slot: PlayerSlot;
  scope?: Scope5;
  source: Source5;
  updated_at_utc: UpdatedAtUtc1;
}
export interface ForgePair {
  ally_id: AllyId;
  ally_role: AllyRole;
  champion_id: ChampionId14;
  games: Games4;
  lane_delta_15m_avg: LaneDelta15MAvg1;
  lane_delta_15m_n: LaneDelta15MN1;
  other_role: OtherRole;
  prior_weight_m: PriorWeightM;
  shrunk_win_rate: ShrunkWinRate;
  sparse_support: SparseSupport1;
  wilson_95: Wilson952;
  wins: Wins;
}
export interface KbStructural {
  champion_id: ChampionId15;
  damage_ad_pct: DamageAdPct;
  damage_ap_pct: DamageApPct;
  ddragon_build: DdragonBuild1;
  disengage_score: DisengageScore;
  engage_score: EngageScore;
  patch_id: PatchId12;
  profile_basis: ProfileBasis;
  range_band: RangeBand;
  scaling_profile: ScalingProfile;
  tags: Tags;
  waveclear_band: WaveclearBand;
}
export interface FearlessResilience1 {
  anchor_reasons: AnchorReasons;
  champion_id: ChampionId16;
  single_point_of_failure: SinglePointOfFailure;
  substitutes: Substitutes;
}
export interface ForgePick {
  champion_id: ChampionId17;
  coach_override: RosterComfortOverrideView | null;
  role: Role16;
  structural_profile: KbStructural | null;
}
export interface KbHorizon {
  active_era_matches: ActiveEraMatches;
  active_reset_patch: ActiveResetPatch1;
  crosses_regime_reset_boundary: CrossesRegimeResetBoundary1;
  effective_from_patch: EffectiveFromPatch1;
  pre_reset_excluded_matches: PreResetExcludedMatches;
  pre_reset_matches: PreResetMatches;
  to_patch: ToPatch2;
  warnings: Warnings2;
}
export interface LeagueCounts {
  [k: string]: number;
}
export interface CompositionAdmission {
  admission_status: AdmissionStatus;
  estimate: Estimate3;
  model_id: ModelId2;
  reason: Reason9;
}
export interface QuarantineSummary {
  [k: string]: number;
}
export interface RosterComfortOverrideRequest {
  champion_id: ChampionId18;
  coach_weight_delta?: CoachWeightDelta1;
  comfort_tier: ComfortTier1;
  note?: Note2;
  player_label?: PlayerLabel2;
  player_slot: PlayerSlot1;
  scope?: Scope6;
}
export interface RosterComfortOverrides {
  overrides: Overrides;
}
export interface KbStatusResponse {
  active_reset_patch: ActiveResetPatch2;
  admitted_leagues: AdmittedLeagues1;
  available_patches: AvailablePatches;
  built_at_utc?: BuiltAtUtc;
  cohort_exclusion_policy: CohortExclusionPolicy1;
  configured: Configured;
  evidence_basis: EvidenceBasis18;
  excluded_scope: ExcludedScope1;
  latest_match_utc?: LatestMatchUtc;
  league_counts: LeagueCounts1;
  license_tags: LicenseTags1;
  quarantine_summary: QuarantineSummary1;
  selected_cohort: SelectedCohort1;
  sqlite_sha256: SqliteSha2561;
  structural_champions_count: StructuralChampionsCount;
  synthetic: Synthetic9;
  total_matches: TotalMatches1;
}
export interface LeagueCounts1 {
  [k: string]: number;
}
export interface QuarantineSummary1 {
  [k: string]: number;
}
export interface KbChampionsResponse {
  admitted_leagues: AdmittedLeagues2;
  champions: Champions2;
  cohort_exclusion_policy: CohortExclusionPolicy2;
  evidence_basis: EvidenceBasis19;
  excluded_scope: ExcludedScope2;
  horizon: KbHorizon;
  league_counts: LeagueCounts2;
  license_tags: LicenseTags2;
  quarantine_summary: QuarantineSummary2;
  role: Role17;
  selected_cohort: SelectedCohort2;
  sqlite_sha256: SqliteSha2562;
  synthetic: Synthetic10;
  total_matches: TotalMatches2;
}
export interface KbChampion {
  bans: Bans4;
  blind_picks: BlindPicks2;
  blind_rate: BlindRate1;
  champion_id: ChampionId19;
  games: Games5;
  lane_delta_15m_avg: LaneDelta15MAvg2;
  lane_delta_15m_n: LaneDelta15MN2;
  presence_rate: PresenceRate1;
  prior_weight_m: PriorWeightM2;
  response_picks: ResponsePicks2;
  shrunk_win_rate: ShrunkWinRate2;
  sparse_support: SparseSupport3;
  structural_profile: KbStructural | null;
  wilson_95: Wilson954;
  wins: Wins2;
}
export interface LeagueCounts2 {
  [k: string]: number;
}
export interface QuarantineSummary2 {
  [k: string]: number;
}
export interface KbChampionRelationsResponse {
  admitted_leagues: AdmittedLeagues3;
  champion_id: ChampionId20;
  cohort_exclusion_policy: CohortExclusionPolicy3;
  evidence_basis: EvidenceBasis20;
  excluded_scope: ExcludedScope3;
  horizon: KbHorizon;
  league_counts: LeagueCounts3;
  license_tags: LicenseTags3;
  matchups: Matchups2;
  quarantine_summary: QuarantineSummary3;
  role: Role19;
  selected_cohort: SelectedCohort3;
  sqlite_sha256: SqliteSha2563;
  structural_profile: KbStructural | null;
  synergies: Synergies2;
  synthetic: Synthetic11;
  total_matches: TotalMatches3;
}
export interface LeagueCounts3 {
  [k: string]: number;
}
export interface KbRelation {
  champion_id: ChampionId21;
  games: Games6;
  lane_delta_15m_avg: LaneDelta15MAvg3;
  lane_delta_15m_n: LaneDelta15MN3;
  prior_weight_m: PriorWeightM3;
  role: Role18;
  shrunk_win_rate: ShrunkWinRate3;
  sparse_support: SparseSupport4;
  wilson_95: Wilson955;
  wins: Wins3;
}
export interface QuarantineSummary3 {
  [k: string]: number;
}
export interface KbMatchupsResponse {
  admitted_leagues: AdmittedLeagues4;
  cohort_exclusion_policy: CohortExclusionPolicy4;
  configured: Configured1;
  detail_availability: KbMatchupDetailAvailability;
  evidence_basis: EvidenceBasis21;
  excluded_scope: ExcludedScope4;
  horizon: KbHorizon;
  lane: Lane;
  league_counts: LeagueCounts4;
  license_tags: LicenseTags4;
  matchups: Matchups3;
  mode: Mode6;
  quarantine_summary: QuarantineSummary4;
  selected_cohort: SelectedCohort4;
  source_cohort?: SourceCohort2;
  sqlite_sha256: SqliteSha2564;
  synthetic: Synthetic12;
  total_matches: TotalMatches4;
}
export interface KbMatchupDetailAvailability {
  lane_delta_15m?: LaneDelta15M;
  lane_delta_7m?: LaneDelta7M;
  pro_stage_builds_runes?: ProStageBuildsRunes;
  scoreboard_comp?: ScoreboardComp;
  soloq_top_items_runes?: SoloqTopItemsRunes;
}
export interface LeagueCounts4 {
  [k: string]: number;
}
export interface KbMatchupEntry {
  ally_champions: AllyChampions;
  enemy_champions: EnemyChampions;
  evidence_basis?: EvidenceBasis22;
  games: Games7;
  lane_delta_15m_avg: LaneDelta15MAvg4;
  lane_delta_15m_n: LaneDelta15MN4;
  prior_weight_m: PriorWeightM4;
  sample_matches: SampleMatches;
  shrunk_win_rate: ShrunkWinRate4;
  soloq_reference?: SoloqReference;
  source_cohort?: SourceCohort1;
  sparse_support: SparseSupport5;
  wilson_95: Wilson956;
  wins: Wins4;
}
export interface KbMatchupSampleMatch {
  ally_comp: AllyComp;
  ally_side: AllySide;
  blue_team: BlueTeam;
  enemy_comp: EnemyComp;
  game_date_utc: GameDateUtc;
  lane_delta_15m: LaneDelta15M1;
  league: League1;
  match_id: MatchId;
  patch_id: PatchId13;
  red_team: RedTeam;
  win: Win;
}
export interface KbMatchupSoloqReference {
  champion_id: ChampionId22;
  evidence_basis?: EvidenceBasis23;
  games: Games8;
  source_cohort?: SourceCohort;
  top_items: TopItems;
  top_runes: TopRunes;
}
export interface QuarantineSummary4 {
  [k: string]: number;
}
export interface SoloqSignalsResponse {
  admitted_leagues: AdmittedLeagues5;
  as_of_reference_utc: AsOfReferenceUtc;
  champions: Champions3;
  cohort_exclusion_policy: CohortExclusionPolicy5;
  configured: Configured2;
  evidence_basis: EvidenceBasis24;
  excluded_retired_games: ExcludedRetiredGames;
  excluded_scope: ExcludedScope5;
  excluded_unverified_alias_games: ExcludedUnverifiedAliasGames;
  horizon: KbHorizon;
  include_unverified_aliases: IncludeUnverifiedAliases;
  pocket_pick_alerts: PocketPickAlerts;
  riot_product_registration_status: RiotProductRegistrationStatus;
  selected_cohort: SelectedCohort5;
  source_cohort: SourceCohort3;
  sqlite_sha256: SqliteSha2565;
  synthetic: Synthetic13;
  total_soloq_games: TotalSoloqGames;
  tracked_unverified_accounts: TrackedUnverifiedAccounts;
  tracked_verified_accounts: TrackedVerifiedAccounts;
}
export interface SoloqChampion {
  champion_id: ChampionId23;
  distinct_pros: DistinctPros;
  first_seen_on_patch: FirstSeenOnPatch;
  games: Games9;
  last_7d_games: Last7DGames;
  prior_weight_m: PriorWeightM5;
  shrunk_win_rate: ShrunkWinRate5;
  sparse_support: SparseSupport6;
  top_items: TopItems1;
  top_runes: TopRunes1;
  unverified_alias_games: UnverifiedAliasGames;
  verified_games: VerifiedGames;
  wilson_95: Wilson957;
  wins: Wins5;
}
export interface PocketPickAlert {
  champion_id: ChampionId24;
  first_seen_on_patch: FirstSeenOnPatch1;
  games: Games10;
  last_7d_games: Last7DGames1;
  league: League2;
  link_status: LinkStatus;
  player_name: PlayerName;
  pro_player_id: ProPlayerId;
  role: Role20;
  team_id: TeamId14;
  top_items: TopItems2;
  top_runes: TopRunes2;
  verification_source: VerificationSource;
  verified_at_utc: VerifiedAtUtc;
  wins: Wins6;
}
export interface ScrimImportRequest {
  ally_side: AllySide1;
  note?: Note3;
  opponent_label?: OpponentLabel;
  payload?: Payload;
  rofl_header_base64?: RoflHeaderBase64;
  source_format: SourceFormat;
}
export interface ScrimCsvImportRequest {
  ally_team_name: AllyTeamName;
  column_mapping?: ColumnMapping;
  csv_text: CsvText;
  note?: Note4;
  opponent_label?: OpponentLabel1;
  preview_only?: PreviewOnly;
}
export interface ScrimCsvImportResponse {
  detected_headers: DetectedHeaders;
  duplicate_count: DuplicateCount;
  imported_count: ImportedCount;
  imported_scrims: ImportedScrims;
  live_scrim_telemetry_status: LiveScrimTelemetryStatus1;
  preview_only: PreviewOnly1;
  quarantined_count: QuarantinedCount;
  quarantined_rows: QuarantinedRows;
  resolved_mapping: ResolvedMapping;
  source_cohort: SourceCohort5;
  total_games_seen: TotalGamesSeen;
  visibility: Visibility4;
}
export interface ScrimMetadata {
  ally_picks: AllyPicks;
  ally_side: AllySide2;
  author_display_name: AuthorDisplayName2;
  draft_id?: DraftId3;
  draft_order_known?: DraftOrderKnown;
  duration_s: DurationS;
  enemy_picks: EnemyPicks;
  file_sha256: FileSha256;
  ingested_by_user_id: IngestedByUserId;
  live_scrim_telemetry_status: LiveScrimTelemetryStatus;
  note: Note5;
  opponent_label: OpponentLabel2;
  outcome: Outcome;
  owner_team_id: OwnerTeamId2;
  patch_id: PatchId14;
  played_at_utc: PlayedAtUtc;
  scrim_id: ScrimId;
  source_cohort: SourceCohort4;
  source_format: SourceFormat1;
  visibility: Visibility3;
}
export interface ScrimPick {
  champion_id: ChampionId25;
  role: Role21;
}
export interface ScrimCsvQuarantineRow {
  field: Field2;
  game_id: GameId2;
  reason: Reason10;
  row_no: RowNo;
}
export interface ResolvedMapping {
  [k: string]: string;
}
export interface ScrimListResponse {
  champion_summary: ChampionSummary;
  horizon: KbHorizon;
  live_scrim_telemetry_status: LiveScrimTelemetryStatus2;
  owner_team_id: OwnerTeamId3;
  pick_order_eligible_count?: PickOrderEligibleCount;
  scrims: Scrims;
  source_cohort: SourceCohort6;
  team_required: TeamRequired;
  visibility: Visibility5;
}
export interface PracticeSummary {
  champion_id: ChampionId26;
  games: Games11;
  prior_weight_m: PriorWeightM6;
  shrunk_win_rate: ShrunkWinRate6;
  sparse_support: SparseSupport7;
  wilson_95: Wilson958;
  wins: Wins7;
}
export interface ScrimDeleteResponse {
  deleted: Deleted;
  live_scrim_telemetry_status: LiveScrimTelemetryStatus3;
  scrim_id: ScrimId1;
  source_cohort: SourceCohort7;
  visibility: Visibility6;
}
export interface H06PacketsResponse {
  epistemic_boundary: EpistemicBoundary;
  packets: Packets;
}
export interface H06Packet {
  admissible_cutoff: AdmissibleCutoff;
  case_id: CaseId;
  decision_question: DecisionQuestion;
  human_coach_validation: HumanCoachValidation;
  option_a: H06Card;
  option_b: H06Card;
  packet_sha256: PacketSha256;
  protocol_version: ProtocolVersion;
  rubric: H06Rubric;
  scenario_context: ScenarioContext;
  study_mode: StudyMode;
  title: Title6;
}
export interface H06Card {
  choice: Choice;
  evidence: Evidence;
  limitation: Limitation;
}
export interface H06Rubric {
  dimensions: Dimensions;
  effort_metrics: EffortMetrics;
  guardrail_counters: GuardrailCounters;
  scale: Scale;
}
export interface Dimensions {
  [k: string]: string;
}
export interface EffortMetrics {
  [k: string]: string;
}
export interface Scale {
  [k: string]: string;
}
export interface H06Submission {
  cases: Cases;
  human_coach_validation?: HumanCoachValidation1;
  protocol_version: ProtocolVersion1;
  reviewer_role: ReviewerRole;
  study_mode?: StudyMode1;
}
export interface H06CaseReview {
  'Option A': H06OptionScore;
  'Option B': H06OptionScore;
  case_cutoff: CaseCutoff;
  case_id: CaseId1;
  effort_metrics: H06Effort;
  packet_sha256: PacketSha2561;
  paired_outcome: PairedOutcome;
  preferred_option: PreferredOption;
  rationale: Rationale1;
}
export interface H06OptionScore {
  dimensions: Dimensions1;
  guardrails: Guardrails;
}
export interface Dimensions1 {
  [k: string]: number;
}
export interface Guardrails {
  [k: string]: number;
}
export interface H06Effort {
  episode_location_verified: EpisodeLocationVerified;
  latency_ms: LatencyMs;
  search_steps: SearchSteps;
}
export interface H06ValidationResponse {
  epistemic_boundary: EpistemicBoundary1;
  evaluated_cases: EvaluatedCases;
  normalized_submission: H06Submission;
  submission_sha256: SubmissionSha256;
  valid: Valid;
}
export interface ResearchComparison {
  acting_side: ActingSide;
  acting_team_id: ActingTeamId5;
  action_kind: ActionKind1;
  as_of: AsOf6;
  b0_other_mass: B0OtherMass;
  b0_probability_sum: B0ProbabilitySum;
  baseline_alpha: BaselineAlpha;
  baseline_status: BaselineStatus;
  basis: Basis4;
  candidates: Candidates2;
  context_sha256: ContextSha256;
  eligible_actions: EligibleActions;
  eligible_maps: EligibleMaps;
  gate_summary: GateSummary;
  latest_receipt: LatestReceipt;
  legal_pool_size: LegalPoolSize1;
  limitations: Limitations7;
  m02_other_mass: M02OtherMass;
  m02_probability_sum: M02ProbabilitySum;
  m02_status: M02Status;
  other_count: OtherCount1;
  patch_id: PatchId15;
  phase: Phase6;
  pool_basis: PoolBasis6;
  pool_basis_caveats: PoolBasisCaveats4;
  serving_admission: ServingAdmission4;
  shadow_status: ShadowStatus1;
  source_mode: SourceMode6;
  status: Status23;
  synthetic: Synthetic14;
  turn: Turn1;
}
export interface ResearchCandidate {
  b0_probability: B0Probability;
  b0_rank: B0Rank;
  champion_id: ChampionId27;
  champion_name: ChampionName6;
  delta_vs_b0: DeltaVsB0;
  m02_probability: M02Probability;
  rank: Rank1;
  rank_shift: RankShift;
  riot_catalog_image_url: RiotCatalogImageUrl1;
}
export interface ResearchPrefixRequest {
  actions: Actions3;
  blue_team_id: BlueTeamId5;
  first_pick_side: FirstPickSide;
  mode: Mode7;
  patch_id: PatchId16;
  prior_map_champions: PriorMapChampions;
  red_team_id: RedTeamId1;
  ruleset: Ruleset;
  top_k: TopK1;
}
export interface ResearchDraftAction {
  champion_id: ChampionId28;
  kind: Kind13;
  side: Side5;
}
export interface ResearchWorkspaceRequest {
  expected_context_hash?: ExpectedContextHash;
  mode: Mode8;
  top_k: TopK2;
  workspace_id: WorkspaceId32;
}
export interface DiscardedGamesSummary {
  exhausted?: Exhausted;
  pending_retry?: PendingRetry;
  recovered?: Recovered;
}
export interface OpsHealthResponse {
  active_alerts?: ActiveAlerts;
  active_regime?: PatchRegimeRecord | null;
  discarded_games?: DiscardedGamesSummary | null;
  feeds?: Feeds;
  file_download_entitlement_status?: FileDownloadEntitlementStatus;
  generated_at_utc: GeneratedAtUtc;
  m08_serving_admission?: M08ServingAdmission;
  mode: Mode9;
  models?: Models;
  notes?: Notes1;
  patch_sync: PatchSyncStatus;
  schema_version?: SchemaVersion39;
  scrim_admission_status?: ScrimAdmissionStatus1;
  serving_admission_summary?: ServingAdmissionSummary;
  status: Status27;
  unattended_24h_soak_status?: Unattended24HSoakStatus;
}
export interface OpsAlert {
  alert_id: AlertId;
  code: Code1;
  created_at_utc: CreatedAtUtc1;
  message: Message3;
  metadata?: Metadata;
  resolved?: Resolved;
  severity: Severity1;
  source_name: SourceName;
}
export interface Metadata {
  [k: string]: unknown;
}
export interface PatchRegimeRecord {
  applies_as_default_floor: AppliesAsDefaultFloor;
  ddragon_build: DdragonBuild2;
  detected_at_utc: DetectedAtUtc;
  era_id: EraId4;
  notes: Notes;
  regime_class: RegimeClass;
  reset_patch: ResetPatch;
  status: Status24;
}
export interface OpsFeedStatus {
  admitted_count?: AdmittedCount;
  cursor?: Cursor3;
  duplicate_skipped_count?: DuplicateSkippedCount;
  entitlement_status?: EntitlementStatus;
  feed_kind: FeedKind;
  freshness_age_seconds?: FreshnessAgeSeconds;
  last_accepted_at_utc?: LastAcceptedAtUtc;
  last_error_code?: LastErrorCode;
  last_poll_at_utc?: LastPollAtUtc;
  last_success_at_utc?: LastSuccessAtUtc;
  quarantined_count?: QuarantinedCount1;
  source_name: SourceName1;
  status: Status25;
}
export interface ModelRegistryEntry {
  as_of_cutoff_utc: AsOfCutoffUtc;
  dataset_version: DatasetVersion1;
  feature_version: FeatureVersion;
  frozen_parameters?: FrozenParameters;
  gate_results?: GateResults;
  independent_review_completed?: IndependentReviewCompleted;
  model_id: ModelId3;
  patch_domain: PatchDomain;
  prequential_last_refresh_utc?: PrequentialLastRefreshUtc;
  prequential_updates_count?: PrequentialUpdatesCount;
  promoted_at_utc?: PromotedAtUtc;
  registered_at_utc: RegisteredAtUtc;
  retired_at_utc?: RetiredAtUtc;
  status: Status26;
  target_domain: TargetDomain;
  version: Version4;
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
  configured: Configured3;
  default_floor_policy?: DefaultFloorPolicy;
  default_from_patch: DefaultFromPatch;
  model_regime_status: ModelRegimeStatus;
  pre_reset_status?: PreResetStatus;
  regimes: Regimes;
  schema_version?: SchemaVersion40;
  serving_admission?: ServingAdmission5;
}
export interface ModelRegimeStatus {
  [k: string]: 'SAME_REGIME' | 'MODEL_NOT_ADMITTED_NEW_REGIME' | 'OUT_OF_DOMAIN';
}
export interface ResearchRunsResponse {
  built_at_utc?: BuiltAtUtc1;
  draft_order: DraftOrder;
  fixture_roster: FixtureRoster;
  latest_match_utc?: LatestMatchUtc1;
  latest_receipt_utc?: LatestReceiptUtc;
  local_preflight?: LocalPreflight | null;
  promotion_decisions: PromotionDecisions;
  public_matchup?: PublicMatchup | null;
  registry_models: RegistryModels;
  registry_status: RegistryStatus;
  runs: Runs;
  schema_version?: SchemaVersion41;
}
export interface PriorityDraftStep {
  kind: Kind14;
  priority: Priority1;
}
export interface FixtureRoster {
  [k: string]: string;
}
export interface LocalPreflight {
  frozen_m02_matched: FrozenM02Matched;
  grid_archive_admitted: GridArchiveAdmitted;
  grid_open_access_key_present: GridOpenAccessKeyPresent;
  scouting_mode: ScoutingMode;
  scouting_schema_v2: ScoutingSchemaV2;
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
  model_id: ModelId4;
  reason: Reason11;
  resulting_status: ResultingStatus;
  serving_admission: ServingAdmission6;
}
export interface PublicMatchup {
  blue_team_id: BlueTeamId6;
  blue_team_name: BlueTeamName;
  patch_id: PatchId17;
  red_team_id: RedTeamId2;
  red_team_name: RedTeamName;
}
export interface ResearchRun {
  baseline_comparison: BaselineComparison;
  calibration_summary: CalibrationSummary;
  checklist?: Checklist;
  coverage_summary: CoverageSummary;
  dataset_scope: DatasetScope;
  feature_summary: FeatureSummary;
  gate_results: GateResults2;
  lifecycle_status: LifecycleStatus;
  limitations: Limitations8;
  model_id: ModelId5;
  protocol_id: ProtocolId;
  rejection_reason: RejectionReason;
  run_id: RunId;
  serving_admission: ServingAdmission7;
  source_audit_doc: SourceAuditDoc;
  split_description: SplitDescription;
}
export interface ResearchGate {
  gate_id: GateId1;
  name: Name8;
  status: Status28;
}
export interface WorkspaceExportRequest {
  as_of_seconds?: AsOfSeconds2;
  format: Format1;
  include_correction?: IncludeCorrection2;
  include_monitor?: IncludeMonitor;
  include_observer_only_telemetry?: IncludeObserverOnlyTelemetry;
  include_raw_payload?: IncludeRawPayload;
  perspective_kind?: PerspectiveKind;
  schema_version?: SchemaVersion42;
  scope: Scope7;
}
export interface WorkspaceExportResponse {
  content: Content1;
  context_hash: ContextHash10;
  export_id: ExportId1;
  format: Format2;
  schema_version?: SchemaVersion43;
}
export interface ClashPoolEvaluateRequest {
  enemy_target_bans?: EnemyTargetBans;
  format?: Format3;
  from_patch?: FromPatch6;
  league?: League3;
  planned_bans?: PlannedBans;
  roster: Roster1;
  schema_version?: SchemaVersion44;
  team_name?: TeamName3;
  to_patch?: ToPatch3;
}
export interface ClashRolePoolInput {
  champions: Champions4;
  player_label?: PlayerLabel3;
  role: Role22;
}
export interface ClashChampionEntry {
  champion_id: ChampionId29;
  tier?: Tier;
}
export interface ClashPoolEvaluateResponse {
  data_basis: DataBasis;
  deficient_roles: DeficientRoles;
  draft_checklist: DraftChecklist;
  estimate: Estimate4;
  flex_collisions: FlexCollisions;
  format: Format4;
  horizon: KbHorizon;
  maps_covered: MapsCovered;
  max_distinct_fill: MaxDistinctFill;
  player_briefs: PlayerBriefs;
  pool_basis: PoolBasis7;
  post_ban_comp: PostBanComp;
  predictive_model_status: PredictiveModelStatus;
  primary_comp: PrimaryComp;
  reference_scope: KbScope;
  roles: Roles2;
  schema_version: SchemaVersion45;
  squad_status: SquadStatus;
  structural_passport: StructuralPassport;
  team_name: TeamName4;
  unresolved_champions: UnresolvedChampions;
}
export interface ClashFlexCollision {
  at_risk_roles: AtRiskRoles;
  champion_id: ChampionId30;
  roles: Roles1;
}
export interface ClashPlayerBriefPayload {
  backup_picks: BackupPicks;
  ban_risk_note: BanRiskNote;
  player_label: PlayerLabel4;
  priority_picks: PriorityPicks;
  role: Role23;
}
export interface KbScope {
  admitted_leagues: AdmittedLeagues6;
  cohort_exclusion_policy: CohortExclusionPolicy6;
  evidence_basis: EvidenceBasis25;
  excluded_scope: ExcludedScope6;
  league_counts: LeagueCounts5;
  license_tags: LicenseTags5;
  quarantine_summary: QuarantineSummary5;
  selected_cohort: SelectedCohort6;
  sqlite_sha256: SqliteSha2566;
  synthetic: Synthetic15;
  total_matches: TotalMatches5;
}
export interface LeagueCounts5 {
  [k: string]: number;
}
export interface QuarantineSummary5 {
  [k: string]: number;
}
export interface ClashRoleReadiness {
  practicing_count: PracticingCount;
  pro_reference: ProReference;
  ready_count: ReadyCount;
  required_depth: RequiredDepth;
  role: Role24;
  status: Status29;
  target_ban_survivors: TargetBanSurvivors;
  target_bans: TargetBans;
}
export interface ClashProReference {
  champion_id: ChampionId31;
  ci_high: CiHigh;
  ci_low: CiLow;
  games: Games12;
  presence_rate: PresenceRate2;
  shrunk_win_rate: ShrunkWinRate7;
}
export interface RiotClashSyncStatusResponse {
  cache_ttl_days: CacheTtlDays;
  own_team_consent_required: OwnTeamConsentRequired;
  rso_status: RsoStatus;
  status: Status30;
  supported_queues: SupportedQueues;
  sync_enabled: SyncEnabled;
}
export interface RiotClashLinksResponse {
  links: Links;
}
export interface RiotClashLinkView {
  consent_recorded_at_utc: ConsentRecordedAtUtc;
  expires_at_utc: ExpiresAtUtc;
  link_id: LinkId;
  platform: Platform;
  riot_id_display: RiotIdDisplay;
  role: Role25;
  summary: RiotPlayerPoolSummary;
  synced_at_utc: SyncedAtUtc1;
}
export interface RiotPlayerPoolSummary {
  active_clash_team: RiotClashTeam | null;
  catalog_version: CatalogVersion;
  champions: Champions5;
  expires_at_utc: ExpiresAtUtc1;
  matches_sampled: MatchesSampled;
  predictive_model_status: PredictiveModelStatus1;
  queues_included: QueuesIncluded;
  source: Source6;
  synced_at_utc: SyncedAtUtc;
  tournaments: Tournaments;
  unresolved_champions: UnresolvedChampions1;
  window_days: WindowDays;
}
export interface RiotClashTeam {
  member_count: MemberCount;
  name: Name9;
  position: Position;
  tier: Tier1;
}
export interface RiotPoolPick {
  champion_id: ChampionId32;
  last_play_time_ms: LastPlayTimeMs;
  mastery_level: MasteryLevel;
  mastery_points: MasteryPoints;
  mastery_rank: MasteryRank;
  recent_games: RecentGames;
  tier?: Tier2;
}
export interface RiotClashTournament {
  start_time_ms: StartTimeMs;
  theme: Theme;
}
export interface RiotClashLinkSyncRequest {
  consent_confirmed: ConsentConfirmed;
  consent_scope: ConsentScope;
  force_refresh?: ForceRefresh;
  game_name: GameName;
  platform: Platform1;
  role: Role26;
  tag_line: TagLine;
}
export interface RiotClashDeleteResponse {
  deleted_at_utc: DeletedAtUtc;
  deleted_count: DeletedCount;
}
export interface ChampionKitResponse {
  catalog_status: CatalogStatus;
  checked_at: CheckedAt1;
  kit: ChampionKitView | null;
  locale: Locale1;
  status: Status31;
  version: Version5;
}
export interface ChampionKitView {
  champion_id: ChampionId33;
  key: Key1;
  name: Name10;
  partype: Partype;
  passive: ChampionPassiveView;
  profile: ChampionMechanicalProfile;
  spells: Spells;
  stats: ChampionStatsView;
  tags: Tags1;
  title: Title7;
}
export interface ChampionPassiveView {
  description: Description3;
  image_url?: ImageUrl1;
  name: Name11;
}
export interface ChampionMechanicalProfile {
  basic_cooldowns: BasicCooldowns;
  range_band: RangeBand1;
  resource: Resource;
  ultimate_cooldown: UltimateCooldown;
}
export interface BasicCooldowns {
  [k: string]: string;
}
export interface ChampionSpellView {
  cooldown_burn: CooldownBurn;
  cost_burn: CostBurn;
  description: Description4;
  id: Id1;
  image_url?: ImageUrl2;
  maxrank: Maxrank;
  name: Name12;
  range_burn: RangeBurn;
  slot: Slot;
}
export interface ChampionStatsView {
  armor: Armor;
  armor_per_level: ArmorPerLevel;
  attackdamage: Attackdamage;
  attackdamage_per_level: AttackdamagePerLevel;
  attackrange: Attackrange;
  attackspeed: Attackspeed;
  attackspeed_per_level: AttackspeedPerLevel;
  hp: Hp;
  hp_per_level: HpPerLevel;
  movespeed: Movespeed;
  mp: Mp;
  mp_per_level: MpPerLevel;
  spellblock: Spellblock;
  spellblock_per_level: SpellblockPerLevel;
}
export interface CatalogPatchDiffResponse {
  cached_versions: CachedVersions;
  champions: Champions6;
  from_version: FromVersion;
  locale: Locale2;
  status: Status32;
  to_version: ToVersion;
}
export interface ChampionPatchDiffItem {
  champion_id: ChampionId34;
  changes: Changes1;
  name: Name13;
}
export interface MechanicalChangeItem {
  after: After2;
  before: Before2;
  category: Category;
  field: Field3;
}
export interface TacticalRulesetResponse {
  patch: Patch1;
  phases: Phases;
  provenance: Provenance1;
  verification_note: VerificationNote;
  version: Version6;
  windows: Windows;
}
export interface TacticalPhaseAnchor {
  focus: Focus1;
  phase: Phase7;
  timing: Timing;
}
export interface TacticalWindowItem {
  event: Event;
  note: Note6;
  timing: Timing1;
}
export interface BriefProjectionRequest {
  operation: Operation1;
  projection_id: ProjectionId;
}
export interface BriefProjectionResponse {
  digest: Digest;
  draft: CustomBriefDraft | null;
}
/**
 * At most 24 blocks including groups, 96 nodes and 32768 UTF-8 JSON bytes.
 */
export interface CustomBriefDraft {
  audience: Audience5;
  caveats: Caveats;
  citations: Citations1;
  format_hint: FormatHint;
  role_ids: RoleIds;
  sections: Sections;
  snapshot_ref: SnapshotRef;
  template: Template;
  title: Title8;
}
export interface CustomBriefSection {
  blocks: Blocks;
  heading?: Heading;
}
export interface ParagraphBlock {
  kind: Kind15;
  lines: Lines;
}
export interface BriefTextNode {
  fallback?: Fallback9;
  kind: Kind16;
  prerequisites?: Prerequisites4;
  refs?: Refs;
  text: Text2;
}
export interface BulletsBlock {
  items: Items;
  kind: Kind17;
}
export interface ChecklistBlock {
  items: Items1;
  kind: Kind18;
  ordered: Ordered;
}
export interface TableBlock {
  columns: Columns;
  kind: Kind19;
  row_labels: RowLabels;
  rows: Rows;
}
export interface BriefUnavailableCell {
  unavailable_reason: UnavailableReason;
}
export interface GroupBlock {
  blocks: Blocks1;
  kind: Kind20;
  label: Label14;
}
export interface CopilotChatRequest {
  active_view?: ActiveView;
  brief_request?: CopilotBriefRequest | null;
  clash_context?: CopilotClashContext | null;
  context_id?: ContextId;
  context_ref?: ContextReference | null;
  forge_context?: CopilotForgeContext | null;
  kit_context?: CopilotKitContext | null;
  matchup_context?: CopilotMatchupContext | null;
  messages: Messages;
  meta_context?: CopilotMetaContext | null;
  mode?: Mode11;
  model?: Model;
  provider?: Provider;
  requested_intent?: RequestedIntent;
  thread_context?: CopilotThreadContext | null;
  workspace_id?: WorkspaceId34;
}
export interface CopilotBriefRequest {
  audience?: Audience6;
  constraints?: Constraints2;
  exact_item_count?: ExactItemCount;
  exact_line_count?: ExactLineCount;
  format_hint?: FormatHint1;
  role_ids?: RoleIds1;
  template?: Template1;
}
export interface CopilotClashContext {
  enemy_target_bans?: EnemyTargetBans1;
  format: Format5;
  planned_bans?: PlannedBans1;
  roles: Roles3;
}
export interface CopilotClashRole {
  champions: Champions7;
  role: Role27;
}
export interface CopilotForgeContext {
  ally_slots?: AllySlots5;
  branch?: Branch;
  branch_revision?: BranchRevision;
  can_undo?: CanUndo;
  candidate_id?: CandidateId;
  cloned_from?: ClonedFrom;
  enemy_slots?: EnemySlots;
  evaluation_id?: EvaluationId;
  from_patch?: FromPatch7;
  is_empty_branch?: IsEmptyBranch;
  league?: League4;
  pool_role?: PoolRole;
  priority_bans?: PriorityBans;
  role?: Role29;
  selected_role?: SelectedRole;
  sort_by?: SortBy1;
  to_patch?: ToPatch4;
}
export interface CopilotForgeSlot {
  champion_id: ChampionId35;
  champion_name: ChampionName7;
  role: Role28;
}
export interface CopilotKitContext {
  champion_id: ChampionId36;
  from_version?: FromVersion1;
  locale?: Locale3;
  to_version?: ToVersion1;
}
export interface CopilotMatchupContext {
  ally_partner_id?: AllyPartnerId;
  champion_id?: ChampionId37;
  from_patch?: FromPatch8;
  lane: Lane1;
  league?: League5;
  mode: Mode10;
  opponent_id?: OpponentId;
  opponent_partner_id?: OpponentPartnerId;
  to_patch?: ToPatch5;
}
export interface CopilotMessage {
  content: Content2;
  role: Role30;
}
export interface CopilotMetaContext {
  from_patch?: FromPatch9;
  league?: League6;
  role?: Role31;
  search?: Search1;
  sort_by?: SortBy2;
  to_patch?: ToPatch6;
}
export interface CopilotThreadContext {
  active_subject_view?: ActiveSubjectView;
  actor_scope?: ActorScope;
  champion_ids?: ChampionIds1;
  context_id?: ContextId1;
  opponent_team?: OpponentTeam;
  role?: Role32;
  turn_scope?: TurnScope;
  workspace_id?: WorkspaceId33;
}
export interface CopilotChatResponse {
  brief_draft?: BriefDraft;
  citations: Citations2;
  context_id: ContextId2;
  demo_remaining_today: DemoRemainingToday;
  fallback_code?: FallbackCode;
  fallback_reason: FallbackReason;
  grounding_status: GroundingStatus;
  mode_used: ModeUsed;
  projection_id?: ProjectionId1;
  proposed_actions?: ProposedActions;
  provider: Provider1;
  reply: Reply;
  resolved_context?: CopilotThreadContext | null;
  tactical_brief?: TacticalBriefDraft | null;
  verifier_rule_family?: VerifierRuleFamily;
}
export interface DefaultTacticalBriefDraft {
  audience: Audience7;
  body: TacticalBriefDraft;
  template: Template2;
}
export interface TacticalBriefDraft {
  caveats: Caveats1;
  coach_directive: CoachDirective;
  draft_plan: DraftPlan;
  early_game: EarlyGame;
  late_game: LateGame;
  macro_and_micro: MacroAndMicro;
  mid_game: MidGame;
  title: Title9;
  vision_and_river: VisionAndRiver;
}
export interface CopilotNavigateAction {
  ally_partner_champion?: AllyPartnerChampion;
  auto_apply?: AutoApply;
  champion_search?: ChampionSearch;
  from_patch?: FromPatch10;
  kind: Kind21;
  kit_champion_id?: KitChampionId;
  kit_compare_from?: KitCompareFrom;
  kit_compare_to?: KitCompareTo;
  label: Label15;
  league_filter?: LeagueFilter;
  matchup_lane?: MatchupLane;
  matchup_mode?: MatchupMode;
  observer_target?: ObserverTarget;
  opponent_champion?: OpponentChampion;
  opponent_filter?: OpponentFilter;
  opponent_partner_champion?: OpponentPartnerChampion;
  patch_filter?: PatchFilter1;
  rationale: Rationale2;
  role_filter?: RoleFilter;
  series_revision?: SeriesRevision;
  series_target?: SeriesTarget;
  sort_by?: SortBy3;
  to_patch?: ToPatch7;
  view: View;
}
export interface CopilotForgeLineupAction {
  ally_slots: AllySlots6;
  base_revision?: BaseRevision;
  copy_after_stage?: CopyAfterStage;
  enemy_slots: EnemySlots1;
  kind: Kind22;
  label: Label16;
  operation?: Operation2;
  priority_bans?: PriorityBans1;
  rationale: Rationale3;
  target_branch?: TargetBranch;
}
export interface CopilotChampionRef {
  champion_id: ChampionId38;
  champion_name: ChampionName8;
}
export interface CopilotDraftUndoAction {
  action_type: ActionType;
  champion_name: ChampionName9;
  draft_version: DraftVersion3;
  kind: Kind23;
  rationale: Rationale4;
  turn: Turn2;
}
export interface CopilotDraftStepAction {
  action_type: ActionType1;
  champion_id: ChampionId39;
  champion_name: ChampionName10;
  kind: Kind24;
  rationale: Rationale5;
  team_id: TeamId15;
  team_name: TeamName5;
}
export interface CopilotPlanDraftAction {
  fallback_plan: FallbackPlan5;
  kind: Kind25;
  label: Label17;
  map_objectives: MapObjectives3;
  rationale: Rationale6;
  series_intent: SeriesIntent3;
  win_condition: WinCondition6;
}
export interface CopilotRoleTasksAction {
  kind: Kind26;
  label: Label18;
  rationale: Rationale7;
  tasks: Tasks1;
}
export interface CopilotProposedRoleTask {
  audience?: Audience8;
  fallback: Fallback10;
  phase: Phase8;
  role: Role33;
  trigger: Trigger4;
}
export interface CopilotStatusResponse {
  demo_daily_limit: DemoDailyLimit;
  demo_enabled: DemoEnabled;
  demo_model: DemoModel;
  demo_provider: DemoProvider;
  demo_remaining_today: DemoRemainingToday1;
  deterministic_available?: DeterministicAvailable;
  supported_providers: SupportedProviders;
}
export interface CopilotProvider {
  default_model: DefaultModel;
  provider: Provider2;
  suggested_models: SuggestedModels;
  supports_stt: SupportsStt;
}
export interface CopilotTestRequest {
  model?: Model1;
  provider: Provider3;
}
export interface CopilotTestResponse {
  credentials_ok: CredentialsOk;
  detail: Detail2;
  failure_code?: FailureCode;
  generation_ok: GenerationOk;
  latency_ms: LatencyMs1;
  model: Model2;
  ok: Ok1;
  provider: Provider4;
  stt_supported: SttSupported;
  supports_stt: SupportsStt1;
}
export interface CopilotTranscribeRequest {
  audio_base64: AudioBase64;
  mime_type: MimeType;
  mode: Mode12;
  model?: Model3;
  provider?: Provider5;
  screen_context?: CopilotSpeechContext | null;
  workspace_id?: WorkspaceId35;
}
export interface CopilotSpeechContext {
  active_view: ActiveView1;
  bans?: Bans5;
  blue_picks?: BluePicks;
  build?: Build1;
  entities?: Entities;
  language_hint?: LanguageHint;
  patch?: Patch2;
  red_picks?: RedPicks;
  selected_pair?: SelectedPair;
}
export interface CopilotTranscribeResponse {
  duration_ms: DurationMs;
  provider: Provider6;
  stt_mode: SttMode;
  transcript: Transcript;
}
