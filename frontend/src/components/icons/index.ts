import { createElement, type FC } from "react";
import type { KaironIconName, KaironIconProps } from "./types";

import {
  FlexPickIcon,
  DraftPickIcon,
  FearlessLockIcon,
  DraftBanIcon,
} from "./draftPool";
import {
  ScoutingIcon,
  CoachDecisionIcon,
  PlanEditIcon,
  ReplayClipIcon,
} from "./scoutingReview";
import {
  ActionWindowIcon,
  PrepDeadlineIcon,
  FallbackRouteIcon,
  NexusGoalIcon,
} from "./planTiming";
import {
  WardAddIcon,
  WardRemoveIcon,
  CrossMapTradeIcon,
  RecallBaseIcon,
  RotationIcon,
} from "./macroActions";
import {
  RoleTopIcon,
  RoleJungleIcon,
  RoleMidIcon,
  RoleBotIcon,
  RoleSupportIcon,
} from "./roles";
import {
  ObjectiveDragonIcon,
  ObjectiveBaronIcon,
  ObjectiveTurretIcon,
  ObjectiveVoidGrubsIcon,
  ObjectiveRiftHeraldIcon,
  ObjectiveAtakhanIcon,
} from "./mapObjectives";
import {
  ContourIntelIcon,
  ContourDraftIcon,
  ContourSeriesIcon,
  ContourLabIcon,
} from "./contours";
import {
  PatchRegimeIcon,
  MatchupVersusIcon,
  SoloqSpikeIcon,
  ScrimPrivateIcon,
  JungleClearIcon,
  SupportFlowIcon,
} from "./metaIntel";
import {
  PlaybookTeamIcon,
  SandboxPersonalIcon,
  StructuralPassportIcon,
  CoachOverrideIcon,
} from "./draftPlaybooks";
import {
  FearlessLockDuotoneIcon,
  ReplayRoflIcon,
  AsKnownThenIcon,
  ByoStorageIcon,
} from "./seriesLab";

export * from "./types";
export * from "./IconBase";
export * from "./draftPool";
export * from "./scoutingReview";
export * from "./planTiming";
export * from "./macroActions";
export * from "./roles";
export * from "./mapObjectives";
export * from "./contours";
export * from "./metaIntel";
export * from "./draftPlaybooks";
export * from "./seriesLab";

export const KAIRON_ICONS: Record<KaironIconName, FC<KaironIconProps>> = {
  // 28 Domain Icons (Class A linear + Class B solid)
  "flex-pick": FlexPickIcon,
  "draft-pick": DraftPickIcon,
  "fearless-lock": FearlessLockIcon,
  "draft-ban": DraftBanIcon,
  "scouting": ScoutingIcon,
  "coach-decision": CoachDecisionIcon,
  "plan-edit": PlanEditIcon,
  "replay-clip": ReplayClipIcon,
  "action-window": ActionWindowIcon,
  "prep-deadline": PrepDeadlineIcon,
  "fallback-route": FallbackRouteIcon,
  "nexus-goal": NexusGoalIcon,
  "ward-add": WardAddIcon,
  "ward-remove": WardRemoveIcon,
  "cross-map-trade": CrossMapTradeIcon,
  "recall-base": RecallBaseIcon,
  "rotation": RotationIcon,
  "role-top": RoleTopIcon,
  "role-jungle": RoleJungleIcon,
  "role-mid": RoleMidIcon,
  "role-bot": RoleBotIcon,
  "role-support": RoleSupportIcon,
  "objective-dragon": ObjectiveDragonIcon,
  "objective-baron": ObjectiveBaronIcon,
  "objective-turret": ObjectiveTurretIcon,
  "objective-void-grubs": ObjectiveVoidGrubsIcon,
  "objective-rift-herald": ObjectiveRiftHeraldIcon,
  "objective-atakhan": ObjectiveAtakhanIcon,
  // 18 Navigation & Contour Icons (hairline + optional duotone)
  "contour-intel": ContourIntelIcon,
  "contour-draft": ContourDraftIcon,
  "contour-series": ContourSeriesIcon,
  "contour-lab": ContourLabIcon,
  "patch-regime": PatchRegimeIcon,
  "matchup-versus": MatchupVersusIcon,
  "soloq-spike": SoloqSpikeIcon,
  "scrim-private": ScrimPrivateIcon,
  "jungle-clear": JungleClearIcon,
  "support-flow": SupportFlowIcon,
  "playbook-team": PlaybookTeamIcon,
  "sandbox-personal": SandboxPersonalIcon,
  "structural-passport": StructuralPassportIcon,
  "coach-override": CoachOverrideIcon,
  "fearless-lock-duotone": FearlessLockDuotoneIcon,
  "replay-rofl": ReplayRoflIcon,
  "as-known-then": AsKnownThenIcon,
  "byo-storage": ByoStorageIcon,
};

export interface DynamicKaironIconProps extends KaironIconProps {
  name: KaironIconName;
}

export const KaironIcon: FC<DynamicKaironIconProps> = ({ name, ...props }) =>
  createElement(KAIRON_ICONS[name], props);
