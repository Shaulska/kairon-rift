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
for (const [input, output] of [...spellings, ...anchored]) {
  assert.equal(normalize(input), output);
  assert.equal(normalize(output), output);
}
for (const [input, champion] of active) {
  assert.equal(normalize("pick " + input, ["Rumble"]), "pick " + input);
  assert.equal(normalize("pick " + input, [champion]), "pick " + champion);
}
for (const verb of ["ban", "vs"]) assert.equal(normalize(verb + " why", ["Vi"]), verb + " Vi");
for (const sentence of ordinary) {
  assert.equal(normalize(sentence), sentence);
  assert.equal(normalize(sentence, active.map(([, name]) => name)), sentence);
}
console.log(JSON.stringify({ spellings: spellings.length, anchored: anchored.length, draft: active.length,
  ordinary: ordinary.length, ordinaryContexts: 2, falsePositives: 0 }));

const catalog = [{ id: "Vi", name: "Vi" }, { id: "Hwei", name: "Hwei" }];
assert.deepEqual(navigate("Open Draft Forge.", catalog), { view: "forge" });
assert.deepEqual(navigate("Show Jungle Meta", catalog), { view: "meta", role_filter: "JUNGLE" });
assert.deepEqual(navigate("Go to Vi kit", catalog), { view: "forge", kit_champion_id: "Vi" });
assert.deepEqual(navigate("Open kit for Hwei", catalog), { view: "forge", kit_champion_id: "Hwei" });
assert.equal(navigate("Open Vi kit", [...catalog, { id: "Other", name: "VI" }]), undefined);
for (const text of ["open why kit", "open way kit", "open Vi", "open V kit", "stage Vi",
  "activate plan", "confirm ban", "undo", "show meta and lock Vi", "open constructor"]) {
  assert.equal(navigate(text, catalog), undefined);
}
console.log("PASS exact voice navigation, filter, catalog match and ambiguous or unsafe commands");
