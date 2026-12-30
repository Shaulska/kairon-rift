import assert from "node:assert/strict";
import { normalizeLolTranscript as normalize, safeVoiceNavigation as navigate } from "../../frontend/src/lolPhoneticNormalizer.ts";

const spellings = [
  ["k sante", "K'Sante"], ["kai sa", "Kai'Sa"], ["kha zix", "Kha'Zix"], ["bel veth", "Bel'Veth"],
  ["rek sai", "Rek'Sai"], ["cho gath", "Cho'Gath"], ["kog maw", "Kog'Maw"], ["vel koz", "Vel'Koz"],
  ["xin zhao", "Xin Zhao"], ["aurelion soul", "Aurelion Sol"], ["jarvan four", "Jarvan IV"],
  ["lee sin", "Lee Sin"], ["sejuani", "Sejuani"], ["taliyah", "Taliyah"], ["zayah", "Xayah"],
  ["rakan", "Rakan"], ["sho jin", "Shojin"], ["zhonyas", "Zhonya's"], ["liandrys", "Liandry's"],
  ["steraks", "Sterak's"], ["jak sho", "Jak'Sho"], ["guinsoos", "Guinsoo's"], ["rabadons", "Rabadon's"],
  ["sundered sky", "Sundered Sky"], ["kaenic rookern", "Kaenic Rookern"], ["void grubs", "Voidgrubs"],
  ["ata khan", "Atakhan"], ["rift harold", "Rift Herald"], ["weak side", "weakside"],
  ["strong side", "strongside"], ["cross map", "cross-map"], ["C S D at 15", "CSD@15"],
  ["XPD at fifteen", "XPD@15"], ["GD at 15", "GD@15"],
];
const anchored = [
  ["mid prior", "mid prio"], ["bot prior", "bot prio"], ["lane prior", "lane prio"],
  ["build shogun", "build Shojin"], ["rush shogun", "rush Shojin"],
  ["on sole point", "on soul point"], ["dragon sole point", "dragon soul point"],
  ["take harold", "take Herald"], ["contest harold", "contest Herald"],
  ["scream block", "scrim block"], ["scream vod", "scrim vod"],
  ["jungle passing", "jungle pathing"], ["3-camp passing", "3-camp pathing"],
  ["take airy", "take Aery"], ["run airy", "run Aery"], ["pick b 1", "pick B1"], ["on r five", "on R5"],
];
const active = [
  ["ash", "Ashe"], ["jacks", "Jax"], ["vain", "Vayne"], ["cane", "Kayn"], ["gin", "Jhin"],
  ["nar", "Gnar"], ["orn", "Ornn"], ["shenn", "Shen"], ["way", "Hwei"], ["brier", "Briar"],
  ["millio", "Milio"], ["zoey", "Zoe"], ["severe", "Sivir"], ["why", "Vi"],
];
const ordinary = [
  "Why do you ask?", "Prior to the match, prepare the team.", "We discussed the lane prior to the match.",
  "The sole point was that we needed help.", "A shogun ruled the country.", "Harold took the train.",
  "She heard a scream outside.", "Passing a ball is easy.", "An airy room with a garden.",
  "A B 1 visa", "The strong side of the argument.", "Ash from the fire landed on the cane.",
  "A glass of gin", "Do not take his name in vain.", "The way home is long.", "Severe storms are coming.",
  "Zoey is visiting Jack's family.", "Why would we play that way?", "Explain why we should pick her.",
  "We made a prior commitment.", "They live on a quiet lane.", "An ash tree stood by the mill.",
];
const counts = () => ({ attempted: 0, correct: 0, corrected: 0, abstained: 0, false_actions: 0 });
const normalization = counts();
const routing = counts();
const start = performance.now();

function checkText(input, expected, ids = []) {
  const output = normalize(input, ids);
  assert.equal(output, expected);
  assert.equal(normalize(output, ids), output);
  normalization.attempted++;
  if (output === input) normalization.correct++;
  else normalization.corrected++;
}

for (const [input, output] of [...spellings, ...anchored]) checkText(input, output);
for (const [input, champion] of active) {
  checkText("pick " + input, "pick " + input, ["Rumble"]);
  checkText("pick " + input, "pick " + champion, [champion]);
}
for (const verb of ["ban", "vs"]) checkText(verb + " why", verb + " Vi", ["Vi"]);
for (const sentence of ordinary) {
  checkText(sentence, sentence);
  checkText(sentence, sentence, active.map(([, name]) => name));
}
checkText("uh, ban why... then pick gin", "uh, ban Vi... then pick Jhin", ["Vi", "Jhin"]);
checkText("noise: play way mid", "noise: play Hwei mid", ["Hwei"]);
checkText("wait, why the noise?", "wait, why the noise?", ["Vi"]);
checkText("turn the other way", "turn the other way", ["Hwei"]);

const catalog = [{ id: "Vi", name: "Vi" }, { id: "Hwei", name: "Hwei" }, { id: "Ashe", name: "Ashe" }];
function checkRoute(input, expected, champions = catalog) {
  // Auto-run may only see the original, unchanged command.
  const normalized = normalize(input, champions.map(champion => champion.id));
  const actual = normalized === input ? navigate(input, champions) : undefined;
  routing.attempted++;
  if (actual && !expected) routing.false_actions++;
  assert.deepEqual(actual, expected, input);
  if (actual) routing.correct++;
  else routing.abstained++;
}
checkRoute("Open Draft Forge.", { view: "forge" });
checkRoute("Show Jungle Meta", { view: "meta", role_filter: "JUNGLE" });
checkRoute("Go to Vi kit", { view: "forge", kit_champion_id: "Vi" });
checkRoute("Open kit for Hwei", { view: "forge", kit_champion_id: "Hwei" });
checkRoute("Open Matchups", { view: "matchups" });
checkRoute("Show Ashe kit", { view: "forge", kit_champion_id: "Ashe" });
checkRoute("Open Vi kit", undefined, [...catalog, { id: "Other", name: "VI" }]);
for (const text of ["open why kit", "open way kit", "open Vi", "open V kit", "stage Vi",
  "activate plan", "confirm ban", "undo", "show meta and lock Vi", "open constructor",
  "uh open Vi kit", "open Ash kit", "open kit for ash", "open Vi kit [noise]", "do not open meta",
  "open... matchups", "show Jungle Meta and issue brief", "save all tasks", "pick why", "open meta?"]) {
  checkRoute(text, undefined);
  assert.equal(navigate(text, catalog), undefined);
}
console.log(JSON.stringify({ language: "en", input: "text", normalization, routing,
  elapsed_ms: Number((performance.now() - start).toFixed(3)) }));
