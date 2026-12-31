import assert from "node:assert/strict";
import { speechContext, subjectIds } from "../../frontend/src/speechContext.ts";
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
  "Prior to the match, that was the sole point of our review.",
  "Why did they listen when the team screams in voice comms?",
  "He was passing the notes about a shogun documentary to Harold.",
  "The room felt airy and we need to check the ash outside.",
  "Silas and Sonya met Mikael at the airport.", "Sonya's new phone arrived.",
  "on way to the airport", "pick why this failed", "on gin and tonic", "severe",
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

// High-error dictation from each champion, item and rune family.
for (const [input, output] of [
  ["case ante", "K'Sante"], ["kaiza", "Kai'Sa"], ["cazix", "Kha'Zix"],
  ["bell veth", "Bel'Veth"], ["wreck sai", "Rek'Sai"], ["show gath", "Cho'Gath"],
  ["cog maw", "Kog'Maw"], ["bell koz", "Vel'Koz"], ["shin-zhao", "Xin Zhao"],
  ["a relion soul", "Aurelion Sol"], ["jarvin four", "Jarvan IV"], ["jarvin", "Jarvan"],
  ["lee-sin", "Lee Sin"], ["tahm kench", "Tahm Kench"], ["doctor mundo", "Dr. Mundo"],
  ["a-trox", "Aatrox"], ["keeyana", "Qiyana"], ["aphelious", "Aphelios"],
  ["sage wani", "Sejuani"], ["talea", "Taliyah"], ["xaya", "Xayah"],
  ["ra khan", "Rakan"], ["ya suo", "Yasuo"], ["yo nay", "Yone"],
  ["illaoi", "Illaoi"], ["nah firi", "Naafiri"], ["am bessa", "Ambessa"],
  ["need a lee", "Nidalee"], ["malakai", "Maokai"], ["scarner", "Skarner"],
  ["reneckton", "Renekton"], ["syndrah", "Syndra"], ["ori ana", "Orianna"],
  ["la blanc", "LeBlanc"], ["vie go", "Viego"], ["sylas", "Sylas"],
  ["azeer", "Azir"], ["a kali", "Akali"], ["a relia", "Irelia"],
  ["shyvanna", "Shyvana"], ["malsahar", "Malzahar"], ["mordecaiser", "Mordekaiser"],
  ["trindamere", "Tryndamere"], ["heimer dinger", "Heimerdinger"], ["volley bear", "Volibear"],
  ["woo kong", "Wukong"], ["graggas", "Gragas"], ["allister", "Alistar"],
  ["ez real", "Ezreal"], ["kallista", "Kalista"], ["drayven", "Draven"],
  ["yu umi", "Yuumi"], ["zerri", "Zeri"], ["lillia", "Lillia"],
  ["neela", "Nilah"], ["zaira", "Zyra"], ["rengaur", "Rengar"],
  ["catarina", "Katarina"], ["feora", "Fiora"], ["cassiopeia", "Cassiopeia"],
  ["zanya's", "Zhonya's"], ["leandryies", "Liandry's"], ["spear of show gin", "Spear of Shojin"],
  ["showjin", "Shojin"], ["stair ax", "Sterak's"], ["jack show", "Jak'Sho"],
  ["ginsue's", "Guinsoo's"], ["rabaddon's", "Rabadon's"], ["morellonomicon", "Morellonomicon"],
  ["morello", "Morello"], ["thundered skies", "Sundered Sky"], ["lewden's", "Luden's"],
  ["rylai's", "Rylai's"], ["maw of mall mortius", "Maw of Malmortius"], ["na vori", "Navori"],
  ["ceraph's", "Seraph's"], ["mura mana", "Muramana"], ["mana moon", "Manamune"],
  ["rand win's", "Randuin's"], ["kaynic rookern", "Kaenic Rookern"], ["kaenic", "Kaenic"],
  ["rookern", "Rookern"], ["hallow radiance", "Hollow Radiance"], ["sun fire aegis", "Sunfire Aegis"],
  ["heart steel", "Heartsteel"], ["bammy's", "Bami's"], ["nasher's", "Nashor's"],
  ["leech bane", "Lich Bane"], ["shadow flame", "Shadowflame"], ["storm surge", "Stormsurge"],
  ["crypt bloom", "Cryptbloom"], ["hex tech", "Hextech"], ["rocket belt", "Rocketbelt"],
  ["sherelia's", "Shurelya's"], ["yoomuu's", "Youmuu's"], ["cerilda's", "Serylda's"],
  ["chem punk", "Chempunk"], ["cracken slayer", "Kraken Slayer"], ["black clever", "Black Cleaver"],
  ["stride breaker", "Stridebreaker"], ["tri force", "Tri-Force"], ["merc treads", "Merc Treads"],
  ["malignence", "Malignance"], ["conquerer", "Conqueror"], ["phase rush", "Phase Rush"],
  ["summon aery", "Summon Aery"], ["arcane comment", "Arcane Comet"], ["hail of blades", "Hail of Blades"],
  ["glacial argument", "Glacial Augment"], ["leathal tempo", "Lethal Tempo"], ["fleet foot work", "Fleet Footwork"],
  ["unsealed spell book", "Unsealed Spellbook"], ["coupe de grace", "Coup de Grace"], ["mana flow band", "Manaflow Band"],
  ["hex flash", "Hexflash"], ["pta", "PTA"], ["void grub", "Voidgrubs"],
  ["at a khan", "Atakhan"], ["rift herold", "Rift Herald"], ["baron nasher", "Baron Nashor"],
  ["skuttle", "Scuttle"], ["counter picking", "counterpicking"], ["slowpushing", "slow pushing"],
  ["pre-o", "prio"], ["v.o.d.s", "VODs"], ["kda", "KDA"],
  ["silas", "Sylas"], ["sonya", "Zhonya's"], ["sonya's", "Zhonya's"], ["sonyas", "Zhonya's"], ["sonya’s", "Zhonya's"],
  ["mikael", "Mikael's"], ["mikael's", "Mikael's"], ["mikaels", "Mikael's"], ["mikael’s", "Mikael's"],
  ["prior for atakhan", "prio for Atakhan"], ["prior for voidgrubs", "prio for Voidgrubs"],
  ["build sonya", "build Zhonya's"], ["buy mikael", "buy Mikael's"], ["pick silas", "pick Sylas"],
  ["buy show gin", "buy Shojin"], ["cleanse with michael's", "cleanse with Mikael's"],
  ["rush bork", "rush BotRK"], ["bork", "bork"], ["jungle passing", "jungle pathing"],
  ["screams partners", "scrims partners"], ["deny sole point", "deny soul point"],
  ["cs diff xp diff", "CS diff XP diff"], ["taking airy", "taking Aery"], ["trade herold", "trade Herald"],
  ["b 2 / b 3 and r4/r5", "B2/B3 and R4/R5"], ["prior for invade", "prio for invade"],
  ["If case ante builds jack show and spear of shogun while shin zhao has mid prior for void grubs on b1, we play weak side.",
    "If K'Sante builds Jak'Sho and Spear of Shojin while Xin Zhao has mid prio for Voidgrubs on B1, we play weakside."],
]) checkText(input, output);
for (const anchor of ["top", "mid", "bot", "jg", "river", "drake", "grubs", "baron", "herald", "atakhan", "invade"]) {
  const prefix = anchor === "atakhan" ? "Atakhan" : anchor;
  checkText(anchor + " prior", prefix + " prio");
}
for (const stat of ["csd", "xpd", "gd"]) for (const minute of [10, 14, 15]) {
  for (const sep of ["", "@", " @ ", " at "]) checkText(stat + sep + minute, stat.toUpperCase() + "@" + minute);
}
for (const side of ["b", "r"]) for (let n = 1; n <= 5; n++) {
  for (const sep of ["", "-", " "]) checkText("draft " + side + sep + n, "draft " + side.toUpperCase() + n);
}
for (const [word, id] of [["shin", "Shen"], ["hway", "Hwei"], ["huay", "Hwei"], ["whey", "Hwei"],
  ["bryer", "Briar"], ["emilio", "Milio"], ["melio", "Milio"], ["zowi", "Zoe"], ["syvir", "Sivir"],
  ["casio", "Cassiopeia"], ["vie", "Vi"]]) {
  checkText("ban " + word, "ban " + word);
  checkText("ban " + word, "ban " + id, [id]);
}
const challenge = "Can we blind ash or pick why into cane and jacks?";
checkText(challenge, challenge);
checkText(challenge, "Can we blind Ashe or pick Vi into Kayn and Jax?", ["Ashe", "Vi", "Kayn", "Jax"]);
const state = {
  context: { patch_id: "26.24" }, roster: ["private marker"], map_notes: ["private marker"],
  draft: { selection: { blue_team_id: "blue", red_team_id: "red" }, actions: [
    { kind: "BAN", champion_id: "Vi" }, { kind: "PICK", acting_team_id: "blue", champion_id: "Ashe" },
    { kind: "PICK", acting_team_id: "red", champion_id: "Jax" },
  ] },
};
const forge = { forge_context: { priority_bans: ["Hwei"], ally_slots: [{ champion_id: "Jhin" }] } };
checkText("ban why", "ban Vi", subjectIds({}, state, "draft"));
checkText("ban hway", "ban Hwei", subjectIds(forge, state, "forge"));
checkText("ban why", "ban why", subjectIds(forge, state, "forge"));
assert.deepEqual(subjectIds({}, state, "meta"), []);
assert.deepEqual(speechContext({}, state, "draft", "16.24.1", "ru"), {
  active_view: "draft", patch: "26.24", build: "16.24.1", language_hint: "ru", blue_picks: ["Ashe"],
  red_picks: ["Jax"], bans: ["Vi"], selected_pair: [], entities: [],
});
const practice = { ...state, series: { teams: [{ name: "Cloud9" }, { name: "FlyQuest" }] } };
const hints = speechContext({}, practice, "draft");
assert.deepEqual(hints.entities, ["Cloud9", "FlyQuest"]);
assert.equal(hints.language_hint, "auto");
assert.deepEqual(subjectIds({}, practice, "draft"), subjectIds({}, state, "draft"));
const privateSeries = { ...state, series: { teams: [{ name: "Private club" }, { name: "Cloud9" }] } };
assert.deepEqual(speechContext({}, privateSeries, "draft", null, "ko").entities, ["Cloud9"]);
assert.deepEqual(speechContext(forge, state, "forge").bans, ["Hwei"]);
assert.deepEqual(speechContext({ matchup_context: { champion_id: "Ashe", opponent_id: "Jax" } },
  state, "matchups").selected_pair, ["Ashe", "Jax"]);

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
for (const [command, view] of [
  ["\u043e\u0442\u043a\u0440\u043e\u0439 \u043a\u0443\u0437\u043d\u0438\u0446\u0443", "forge"], ["\u043f\u043e\u043a\u0430\u0436\u0438 \u043c\u0435\u0442\u0443", "meta"], ["\u043e\u0442\u043a\u0440\u043e\u0439 \u043c\u0430\u0442\u0447\u0430\u043f\u044b", "matchups"],
  ["\u043e\u0442\u043a\u0440\u043e\u0439 \u0441\u043a\u0430\u0443\u0442\u0438\u043d\u0433", "scouting"], ["\u043e\u0442\u043a\u0440\u043e\u0439 \u043f\u043b\u0435\u0439\u0431\u0443\u043a", "playbook"], ["\u043e\u0442\u043a\u0440\u043e\u0439 \u043a\u043b\u0430\u0448", "clash"],
  ["\u043e\u0442\u043a\u0440\u043e\u0439 \u043b\u0430\u0431\u043e\u0440\u0430\u0442\u043e\u0440\u0438\u044e", "research"], ["\u041f\u043e\u043a\u0430\u0436\u0438 \u0441\u043a\u0440\u0438\u043c\u044b.", "signals"],
]) {
  checkRoute(command, { view });
  for (const blocked of ["\u043d\u0435 " + command, command + " \u0438 \u0441\u043e\u0445\u0440\u0430\u043d\u0438", "\u043c\u043e\u0436\u0435\u0442 " + command,
    command + "?", "\u0437\u0430\u0431\u0430\u043d\u044c \u0432\u043c\u0435\u0441\u0442\u043e " + command]) checkRoute(blocked, undefined);
}
console.log(JSON.stringify({ language: "en/ru", input: "text", normalization, routing,
  elapsed_ms: Number((performance.now() - start).toFixed(3)) }));
