// Apply only to editable dictation. Never rewrite typed questions or provider replies.
const spellings: [RegExp, string][] = [
  [/\b(?:k|kay)['’ -]?san ?te\b/gi, "K'Sante"],
  [/\bkai['’ -]?sa\b/gi, "Kai'Sa"],
  [/\bkh?a['’ -]?zi(?:x|ks)\b/gi, "Kha'Zix"],
  [/\bbel['’ -]?veth\b/gi, "Bel'Veth"],
  [/\bre[ck]['’ -]?sai\b/gi, "Rek'Sai"],
  [/\bcho['’ -]?gath\b/gi, "Cho'Gath"],
  [/\bkog['’ -]?maw\b/gi, "Kog'Maw"],
  [/\bvel['’ -]?ko[zs]\b/gi, "Vel'Koz"],
  [/\b(?:xin|shin|zin) ?(?:zhao|zau|chao)\b/gi, "Xin Zhao"],
  [/\baurelion ?(?:sol|soul)\b/gi, "Aurelion Sol"],
  [/\bjarvan (?:iv|4(?:th)?|four|the fourth)\b/gi, "Jarvan IV"],
  [/\blee ?sin\b/gi, "Lee Sin"],
  [/\bsej(?:uani|u wan[iy]|wani|u ani)\b/gi, "Sejuani"],
  [/\btal(?:iyah?|iah)\b/gi, "Taliyah"],
  [/\b[xyz]ayah\b/gi, "Xayah"],
  [/\brak(?:an|ahn)\b/gi, "Rakan"],
  [/\bsho[ -]?jin\b/gi, "Shojin"],
  [/\bzh?onya['’]?s\b/gi, "Zhonya's"],
  [/\bliandr(?:y|i)['’]?s\b/gi, "Liandry's"],
  [/\bster(?:ak|ack)['’]?s\b/gi, "Sterak's"],
  [/\bjak['’ -]?show?\b/gi, "Jak'Sho"],
  [/\bgu?insoo['’]?s\b/gi, "Guinsoo's"],
  [/\brab(?:a|ba)don['’]?s\b/gi, "Rabadon's"],
  [/\bsundered sky\b/gi, "Sundered Sky"],
  [/\bka[ei]nic rookern\b/gi, "Kaenic Rookern"],
  [/\bvoid[ -]?grubs\b/gi, "Voidgrubs"],
  [/\bata[ -]?kh?an\b/gi, "Atakhan"],
  [/\brift (?:herald|harold)\b/gi, "Rift Herald"],
  [/\bcross[ -]?map\b/gi, "cross-map"],
];

const homophones: [string, RegExp][] = [
  ["Ashe", /\bash\b/gi], ["Jax", /\b(?:jacks|jack['’]s)\b/gi],
  ["Vayne", /\bv(?:ain|ein|ane)\b/gi], ["Kayn", /\b(?:cain|cane|kane)\b/gi],
  ["Jhin", /\b(?:gin|jin)\b/gi], ["Gnar", /\b(?:nar|gnar)\b/gi],
  ["Ornn", /\b(?:orn|orne)\b/gi], ["Shen", /\b(?:shen|shenn)\b/gi],
  ["Hwei", /\b(?:way|wei|huey)\b/gi], ["Briar", /\b(?:brier|briar)\b/gi],
  ["Milio", /\b(?:millio|milli[ -]?o|mil[ -]?io)\b/gi], ["Zoe", /\bzoey\b/gi],
  ["Sivir", /\b(?:siver|severe|sivver)\b/gi],
];

export function normalizeLolTranscript(text: string, draftIds: readonly string[] = []): string {
  for (const [pattern, spelling] of spellings) {
    text = text.replace(pattern, spelling);
  }
  text = text
    .replace(/\b(weak|strong)[ -]?side\b(?! of\b)/gi, (_, side: string) => side.toLowerCase() + "side")
    .replace(/\b(c\s*s\s*d|x\s*p\s*d|g\s*d)\s*(?:at|@)\s*(?:15|fifteen)\b/gi,
      (_, metric: string) => metric.replaceAll(" ", "").toUpperCase() + "@15")
    .replace(/\b(mid|bot|lane) prior\b(?! to\b)/gi, "$1 prio")
    .replace(/\b(build|rush) shogun\b/gi, "$1 Shojin")
    .replace(/\b(on|dragon) sole point\b/gi, "$1 soul point")
    .replace(/\b(take|contest) harold\b/gi, "$1 Herald")
    .replace(/\bscream (?=block\b|vod\b)/gi, "scrim ")
    .replace(/\b(jungle|3[- ]camp|three[- ]camp) passing\b/gi, "$1 pathing")
    .replace(/\b(take|run) airy\b/gi, "$1 Aery")
    .replace(/\b(pick|on) ([br]) (one|two|three|four|five|[1-5])\b/gi, (_, verb, side, number) => {
      const index = ["one", "two", "three", "four", "five"].indexOf(number.toLowerCase());
      return verb + " " + side.toUpperCase() + (index < 0 ? number : index + 1);
    });

  const active = new Set(draftIds.map(id => id.toLowerCase()));
  for (const [name, pattern] of homophones) {
    if (!active.has(name.toLowerCase())) continue;
    text = text.replace(pattern, (word, offset, source) => {
      // Especially common words such as "way" stay literal in ordinary clauses.
      const before = source.slice(0, offset);
      const after = source.slice(offset + word.length);
      const anchored = /\b(?:pick|ban|vs\.?|on|against|draft|play|lock|counter) $/i.test(before)
        || /^ (?:[qwer]|ult|top|mid|bot|jungle|support|vs\.?|build|cooldown|matchup)\b/i.test(after);
      return anchored || (!before.trim() && !after.trim()) ? name : word;
    });
  }
  return active.has("vi") ? text.replace(/\b(pick|ban|vs\.?) why\b/gi, "$1 Vi") : text;
}

// Exact, local, read-only grammar. Never send a voice shortcut to a model or
// infer a target from a substring, a phonetic correction or a partial name.
export function safeVoiceNavigation(text: string, champions: readonly { id: string; name: string }[]) {
  const target = /^(?:open|show|go to) (.+?)\.?$/i.exec(text.trim())?.[1].toLowerCase();
  if (!target) return;
  const views = {
    "draft forge": "forge", forge: "forge", meta: "meta", matchups: "matchups",
    research: "research", playbook: "playbook", scrims: "signals", clash: "clash",
  } as const;
  if (Object.hasOwn(views, target)) return { view: views[target as keyof typeof views] };
  const roles = ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"] as const;
  const role = roles.find(r => target === r.toLowerCase() + " meta");
  if (role) return { view: "meta" as const, role_filter: role };
  const kit = /^(.+) kit$/.exec(target)?.[1] ?? /^kit for (.+)$/.exec(target)?.[1];
  const matches = champions.filter(c => c.name.toLowerCase() === kit);
  if (matches.length === 1) return { view: "forge" as const, kit_champion_id: matches[0].id };
}
