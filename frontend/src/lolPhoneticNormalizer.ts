// Apply only to editable dictation. Never rewrite typed questions or provider replies.
type Rule = [RegExp, string];

const PHONETIC_FIXES: Rule[] = [
  [/\b(?:(?:k|kay)['’ -]?\s?san\s?te|kasante|cass?ante|case\s+ante|cay\s?sante)\b/gi, "K'Sante"],
  [/\b(?:kai['’ -]?sa|kysa|kaiza|kyza)\b/gi, "Kai'Sa"],
  [/\b(?:kh?a['’ -]?zi(?:x|ks)|cazix)\b/gi, "Kha'Zix"],
  [/\b(?:re[ck]['’ -]?sai|wreck\s?sai|rex\s?sai|recksai|rexai)\b/gi, "Rek'Sai"],
  [/\b(?:vel['’ -]?ko[zs]|velcoz|velcos|bell\s+koz)\b/gi, "Vel'Koz"],
  [/\b(?:xin|shin|zin|jin|sin)[\s-]?(?:zhao|jao|zow|jow|zau|chao)\b/gi, "Xin Zhao"],
  [/\b(?:aurelion|aurelian|orelian|a\s+relion)\s?(?:sol|soul)\b/gi, "Aurelion Sol"],
  [/\bjarv(?:an|in)\s+(?:4(?:th)?|four|iv|the fourth)\b/gi, "Jarvan IV"],
  [/\b(?:sej(?:uani|u wan[iy]|wani|u ani|uwani)|sage\s+wani|sej\s+wani|say\s+juani)\b/gi, "Sejuani"],
  [/\b(?:[xz]ayah?|yayah)\b/gi, "Xayah"],
  [/\b(?:rakan|rakahn|racan|rakhan|ra\s+khan)\b/gi, "Rakan"],
  [/\b(?:sylas|sylus)\b/gi, "Sylas"],
  [/\b(?:bel['’\-\s]?veth|bell\s?veth|belveth)\b/gi, "Bel'Veth"],
  [/\b(?:cho['’\-\s]?gath|chogoth|show\s+gath|chogath)\b/gi, "Cho'Gath"],
  [/\b(?:kog['’\-\s]?maw|cog\s?maw|kogma|kogmaw)\b/gi, "Kog'Maw"],
  [/\bjarvin\b/gi, "Jarvan"],
  [/\b(?:lee|li)[\s\-]?sin\b/gi, "Lee Sin"],
  [/\b(?:tahm|tom|tam)\s+(?:kench|kinch)\b/gi, "Tahm Kench"],
  [/\b(?:dr\.?|doctor)\s+mundo\b/gi, "Dr. Mundo"],
  [/\b(?:aatrox|atrox|aytrox|a-trox)\b/gi, "Aatrox"],
  [/\b(?:qiyana|kiyana|kiana|quiana|keeyana)\b/gi, "Qiyana"],
  [/\b(?:aphelios|afelios|affelios|aphelious|a\s+felios)\b/gi, "Aphelios"],
  [/\b(?:taliyah|taliah|taliya|talia|talya|talea)\b/gi, "Taliyah"],
  [/\b(?:yasuo|yaswo|yasoo|ya\s+suo|yasuoh)\b/gi, "Yasuo"],
  [/\b(?:yone|yoni|yonay|yo\s+nay)\b/gi, "Yone"],
  [/\b(?:illaoi|ilaoi|illowi|ilowi|elowi|illaoy)\b/gi, "Illaoi"],
  [/\b(?:naafiri|nafiri|nafeeri|nah\s+firi)\b/gi, "Naafiri"],
  [/\b(?:ambessa|ambesa|am\s+bessa)\b/gi, "Ambessa"],
  [/\b(?:nidalee|nidali|nidalie|nidale|need\s+a\s+lee)\b/gi, "Nidalee"],
  [/\b(?:maokai|mao\s+kai|mow\s+kai|mawkai|malakai)\b/gi, "Maokai"],
  [/\b(?:skarner|scarner|skarnor)\b/gi, "Skarner"],
  [/\b(?:renekton|renecton|reneckton)\b/gi, "Renekton"],
  [/\b(?:syndra|sindra|cindra|syndrah)\b/gi, "Syndra"],
  [/\b(?:orianna|oriana|ori\s+ana)\b/gi, "Orianna"],
  [/\b(?:leblanc|le\s+blanc|la\s+blanc|lablanc)\b/gi, "LeBlanc"],
  [/\b(?:viego|veigo|viago|vie\s+go)\b/gi, "Viego"],
  [/\b(?:azir|azeer|azyr)\b/gi, "Azir"],
  [/\b(?:akali|acali|akalee|a\s+kali)\b/gi, "Akali"],
  [/\b(?:irelia|irrelia|irelea|a\s+relia)\b/gi, "Irelia"],
  [/\b(?:shyvana|shyvanna|shivana|shevana)\b/gi, "Shyvana"],
  [/\b(?:malzahar|malzihar|malsahar)\b/gi, "Malzahar"],
  [/\b(?:mordekaiser|mordecaiser|mordekiser|mortekaiser)\b/gi, "Mordekaiser"],
  [/\b(?:tryndamere|trindamere|tryndamir|trindamir)\b/gi, "Tryndamere"],
  [/\b(?:heimerdinger|himerdinger|heimer\s+dinger)\b/gi, "Heimerdinger"],
  [/\b(?:volibear|voli\s+bear|volley\s+bear|volibare)\b/gi, "Volibear"],
  [/\b(?:wukong|wu\s+kong|woo\s+kong)\b/gi, "Wukong"],
  [/\b(?:gragas|gragus|graggas|gregas)\b/gi, "Gragas"],
  [/\b(?:alistar|alister|allister|alastar)\b/gi, "Alistar"],
  [/\b(?:ezreal|ezriel|ezrial|ez\s+real)\b/gi, "Ezreal"],
  [/\b(?:kalista|calista|kallista)\b/gi, "Kalista"],
  [/\b(?:draven|dravin|drayven)\b/gi, "Draven"],
  [/\b(?:yuumi|yumi|yummi|yu\s+umi)\b/gi, "Yuumi"],
  [/\b(?:zeri|zery|zerri)\b/gi, "Zeri"],
  [/\b(?:lillia|lilia|lylia)\b/gi, "Lillia"],
  [/\b(?:nilah|nila|neela|nyla)\b/gi, "Nilah"],
  [/\b(?:zyra|zaira|zyrah)\b/gi, "Zyra"],
  [/\b(?:rengar|renger|rengaur)\b/gi, "Rengar"],
  [/\b(?:katarina|catarina|katerina)\b/gi, "Katarina"],
  [/\b(?:fiora|feora|fyora)\b/gi, "Fiora"],
  [/\b(?:cassiopeia|casiopeia|cassiopia)\b/gi, "Cassiopeia"],

  [/\b(?:zhonya|zonya|zanya|zonia)(?:['’]?s)?\b/gi, "Zhonya's"],
  [/\b(?:liandry|liandra|leandry|lyandry|liandri)(?:['’]?s|ies)?\b/gi, "Liandry's"],
  [/\b(?:(?:sterak|sterack|sterik|starak)(?:['’]?s)?|sterax|stair\s+ax)\b/gi, "Sterak's"],
  [/\b(?:jak['’ -]?show?|jack\s+show?|jacsho)\b/gi, "Jak'Sho"],
  [/(?<!\bbaron\s+)\b(?:nashor|nasher)(?:['’]?s)?\b/gi, "Nashor's"],
  [/\bspear\s+of\s+(?:shojin|shogun|show\s?gin|shojun|shojan)\b/gi, "Spear of Shojin"],
  [/\b(?:sho[ -]?jin|showjin|shojun|shojan)\b/gi, "Shojin"],
  [/\b(?:guinsoo|ginsoo|ginsue|guinso)(?:['’]s|s)?\b/gi, "Guinsoo's"],
  [/\b(?:rabadon|rabbadon|rabidon|rabaddon)(?:['’]s|s)?\b/gi, "Rabadon's"],
  [/\b(?:morellonomicon|morelonomicon|morelo\s+nomicon)\b/gi, "Morellonomicon"],
  [/\b(?:morello|morelo)\b/gi, "Morello"],
  [/\b(?:sundered|sunder|sundured|thundered)\s+sk(?:y|ies)\b/gi, "Sundered Sky"],
  [/\b(?:luden|looden|lewden)(?:['’]s|s)?\b/gi, "Luden's"],
  [/\b(?:rylai|rylie|rylia|ryla)(?:['’]s|s)?\b/gi, "Rylai's"],
  [/\b(?:maw\s+of\s+)?(?:malmortius|malmortious|mall\s+mortius)\b/gi, "Maw of Malmortius"],
  [/\b(?:navori|navory|na\s+vori)\b/gi, "Navori"],
  [/\b(?:seraph|saraf|ceraph)(?:['’]s|s)?\b/gi, "Seraph's"],
  [/\b(?:muramana|mura\s+mana|murimana|miramana)\b/gi, "Muramana"],
  [/\b(?:manamune|mana\s+mune|manamoon|mana\s+moon)\b/gi, "Manamune"],
  [/\b(?:randuin|randwin|rand\s+win)(?:['’]s|s)?\b/gi, "Randuin's"],
  [/\b(?:kaenic|kaynic|kanic|kenic)\s+rookern\b/gi, "Kaenic Rookern"],
  [/\b(?:kaenic|kaynic|kanic)\b/gi, "Kaenic"],
  [/\brookern\b/gi, "Rookern"],
  [/\b(?:hollow|hallow)\s+radiance\b/gi, "Hollow Radiance"],
  [/\b(?:sunfire|sun\s+fire)\s+(?:aegis|ages)\b/gi, "Sunfire Aegis"],
  [/\bheart\s+steel\b/gi, "Heartsteel"],
  [/\b(?:bami|bammy)(?:['’]s|s)?\b/gi, "Bami's"],
  [/\b(?:lich|leech|litch)[\s\-]?bane\b/gi, "Lich Bane"],
  [/\bshadow\s+flame\b/gi, "Shadowflame"],
  [/\bstorm\s+surge\b/gi, "Stormsurge"],
  [/\b(?:crypt\s+bloom|criptbloom)\b/gi, "Cryptbloom"],
  [/\bhex\s+tech\b/gi, "Hextech"],
  [/\brocket\s+belt\b/gi, "Rocketbelt"],
  [/\b(?:shurelya|shurelia|surelya|sherelia)(?:['’]s|s)?\b/gi, "Shurelya's"],
  [/\b(?:youmuu|yoomuu|youmu|yomu|yomoo)(?:['’]s|s)?\b/gi, "Youmuu's"],
  [/\b(?:serylda|serilda|cerilda)(?:['’]s|s)?\b/gi, "Serylda's"],
  [/\bchem\s+punk\b/gi, "Chempunk"],
  [/\b(?:cracken|kraken)\s+slayer\b/gi, "Kraken Slayer"],
  [/\bblack\s+clever\b/gi, "Black Cleaver"],
  [/\bstride\s+breaker\b/gi, "Stridebreaker"],
  [/\btri[\s\-]?force\b/gi, "Tri-Force"],
  [/\b(?:merk|merc)\s+treads\b/gi, "Merc Treads"],
  [/\b(?:malignense|malignence|malignance)\b/gi, "Malignance"],

  [/\bconquer[oe]r\b/gi, "Conqueror"],
  [/\b(?:phase|faze|face)\s+rush\b/gi, "Phase Rush"],
  [/\bsummon\s+(?:aery|airy|erie|arie)\b/gi, "Summon Aery"],
  [/\barcane\s+(?:comet|comment)\b/gi, "Arcane Comet"],
  [/\b(?:hail|hale|hell)\s+of\s+blades\b/gi, "Hail of Blades"],
  [/\bglacial\s+(?:augment|argument)\b/gi, "Glacial Augment"],
  [/\blea?thal\s+tempo\b/gi, "Lethal Tempo"],
  [/\bfleet\s+foot\s*work\b/gi, "Fleet Footwork"],
  [/\bunsealed\s+spell\s*book\b/gi, "Unsealed Spellbook"],
  [/\b(?:coup\s+de\s+(?:grass|grace)|coo\s+de\s+grace|coupe\s+de\s+grace)\b/gi, "Coup de Grace"],
  [/\bmana\s*flow(?:\s+band)?\b/gi, "Manaflow Band"],
  [/\bhex\s*flash\b/gi, "Hexflash"],
  [/\bpta\b/gi, "PTA"],

  [/\b(?:void[ -]?grubs?|grubbs)\b/gi, "Voidgrubs"],
  [/\b(?:ata[ -]?kh?an|atacan|attakan|at\s+a\s+khan)\b/gi, "Atakhan"],
  [/\bweak[ -]?side\b(?!\s+of\b)/gi, "weakside"],
  [/\bstrong[ -]?side\b(?!\s+of\b)/gi, "strongside"],
  [/\bcross[ -]?map\b/gi, "cross-map"],
  [/\brift\s+(?:herald|harold|herold)\b/gi, "Rift Herald"],
  [/\bbaron\s+(?:nashor|nasher)\b/gi, "Baron Nashor"],
  [/\bskuttle\b/gi, "Scuttle"],
  [/\bcounter\s+pick(s|ed|ing)?\b/gi, "counterpick$1"],
  [/\bslowpush(es|ed|ing)?\b/gi, "slow push$1"],
  [/\b(?:pre-?o|preeo|priyo)\b/gi, "prio"],
  [/\bkda\b/gi, "KDA"],
];

const CONTEXTUAL_PHONETIC_FIXES: Rule[] = [
  // Accept isolated spelling requests. In sentences these names need a game cue.
  [/^silas$/i, "Sylas"],
  [/^sonya(?:['’]?s)?$/i, "Zhonya's"],
  [/^mikael(?:['’]?s)?$/i, "Mikael's"],
  [/\b(top|mid|bot|lane|jg|jungle|wave|push|river|side|level\s?[1-6]|lvl\s?[1-6]|double|triple|drake|grubs|baron|herald|atakhan|invade)\s+prior\b(?!\s+to\b)/gi, "$1 prio"],
  [/\bprior\s+(in\s+(?:top|mid|bot|lane|river|jg|jungle)|for\s+(?:drake|dragon|baron|herald|grubs|voidgrubs|atakhan|scuttle|invade))\b/gi, "prio $1"],
  [/\b(build|building|buy|buying|rush|rushing|go|going|first|second|third|item)\s+(?:shogun|show\s+gin)\b/gi, "$1 Shojin"],
  [/\b(on|at|hit|hits|hitting|reach|reaching|deny|contest|dragon|drake)\s+sole\s+point\b/gi, "$1 soul point"],
  [/\b(take|taking|do|doing|start|starting|contest|trade|drop|dropping|spawn|spawns)\s+(?:harold|herold)\b/gi, "$1 Herald"],
  [/\bscream(s?)\s+(blocks?|vods?|games?|data|results|review|partners?)\b/gi, "scrim$1 $2"],
  [/\b(jungle|jg|early|clear|full\s+clear|(?:3|three)[ -]camp|bot-to-top|top-to-bot)\s+passing\b/gi, "$1 pathing"],
  [/\b(take|taking|run|running|go|going|proc|proccing|rune)\s+airy\b/gi, "$1 Aery"],
  [/\b(build|buy|rush|first\s+item|second\s+item)\s+bork\b/gi, "$1 BotRK"],
  [/\b(build|buy|rush|get|cleanse\s+with)\s+(?:michael|mikael)['’]?s?\b/gi, "$1 Mikael's"],
  [/\b(build|buy|rush|get|use|item)\s+sonya(?:['’]?s)?\b/gi, "$1 Zhonya's"],
  [/\b(pick|ban|blind|play|lock|vs|into)\s+silas\b/gi, "$1 Sylas"],
  [/\bcs\s+(diff|advantage|deficit|lead|per min(?:ute)?)\b/gi, "CS $1"],
  [/\bxp\s+(diff|advantage|deficit|lead|range|share|soak)\b/gi, "XP $1"],
  [/(?<!\bscrims?\s)\bv\.?o\.?d\.?(s?)\b/gi, "VOD$1"],
];

const DRAFT_CONTEXT_FIXES: Rule[] = [
  [/\b(?:ash|ashe)\b/gi, "Ashe"], [/\b(?:jacks|jack['’]s|jax)\b/gi, "Jax"],
  [/\bv(?:ain|ein|ane|ayne)\b/gi, "Vayne"], [/\b(?:cain|cane|kane|kayn)\b/gi, "Kayn"],
  [/\b(?:gin|jin|jhin)\b/gi, "Jhin"], [/\b(?:nar|gnar)\b/gi, "Gnar"],
  [/\b(?:ornn?|orne)\b/gi, "Ornn"], [/\b(?:shenn?|shin)\b/gi, "Shen"],
  [/\b(?:way|wei|huey|hwei|hway|huay|whey)\b/gi, "Hwei"], [/\b(?:brier|briar|bryer)\b/gi, "Briar"],
  [/\b(?:emilio|melio|mill?i[ -]?o)\b/gi, "Milio"], [/\b(?:zoey?|zowi)\b/gi, "Zoe"],
  [/\b(?:siver|severe|sivver|sivir|syvir)\b/gi, "Sivir"], [/\bcasio\b/gi, "Cassiopeia"],
  [/\b(?:why|vie)\b/gi, "Vi"],
];

function slot(spoken: string) {
  const side = spoken[0].toUpperCase();
  const number = spoken.slice(1).replace(/[-\s]/g, "").toLowerCase();
  const index = ["one", "two", "three", "four", "five"].indexOf(number);
  return side + (index < 0 ? number : index + 1);
}

export function normalizeLolTranscript(text: string, draftIds: readonly string[] = []): string {
  for (const rules of [PHONETIC_FIXES, CONTEXTUAL_PHONETIC_FIXES]) {
    for (const [pattern, spelling] of rules) text = text.replace(pattern, spelling);
  }
  text = text
    .replace(/\b(c\s*s\s*d|x\s*p\s*d|g\s*d)\s*(?:at|@)?\s*(10|14|15|fifteen)\b/gi,
      (_, metric, minute) => metric.replace(/\s/g, "").toUpperCase() + "@" + (/fifteen/i.test(minute) ? 15 : minute))
    .replace(/\b([br][ -]?[1-5])\s*\/\s*([br][ -]?[1-5])\b/gi, (_, first, last) => slot(first) + "/" + slot(last))
    .replace(/\b(on|at|pick|blind|flex|ban|slot|save|draft)\s+([br][ -]?(?:[1-5]|one|two|three|four|five))\b/gi,
      (_, verb, pick) => verb + " " + slot(pick))
    .replace(/\b[br][1-5]\b/gi, slot);
  if (/^[br][ -][1-5]$/i.test(text)) text = slot(text);

  const active = new Set(draftIds.map(id => id.toLowerCase()));
  for (const [pattern, name] of DRAFT_CONTEXT_FIXES) {
    if (!active.has(name.toLowerCase())) continue;
    text = text.replace(pattern, (word, offset, source) => {
      const before = source.slice(0, offset);
      const after = source.slice(offset + word.length);
      const verb = /\b(?:pick(?:ing)?|ban(?:ning)?|blind|play(?:ing)?|lock|hover|into|vs\.?|versus|against|on|jungle|jg|draft|counter)\s+$/i.test(before);
      const role = /^\s+(?:[qwer]|ult|top|mid|bot|jungle|support|vs\.?|build|cooldown|matchup|into)\b/i.test(after);
      const end = /^\s*(?:$|[,.?!])/.test(after);
      const pair = /\b(?:pick|ban|blind|into|vs)\s+\S+\s+(?:and|or)\s+$/i.test(before);
      const partner = /^\s+(?:and|or)\s+(\w+)\b/i.exec(after)?.[1];
      const matchup = /\binto\s+$/i.test(before) && partner && DRAFT_CONTEXT_FIXES.some(([alias, champion]) =>
        active.has(champion.toLowerCase()) && partner.search(alias) === 0);
      const follows = /^\s+(?:and|or)\s+(?:pick|ban|play|blind|lock|hover)\b/i.test(after);
      if (name === "Vi") return verb && (end || role) ? name : word;
      const standalone = !before.trim() && !after.trim() && !/^severe$/i.test(word);
      return standalone || matchup || role || ((verb || pair) && (end || follows)) ? name : word;
    });
  }
  return text;
}

// Exact, local, read-only grammar. Never send a voice shortcut to a model or
// infer a target from a substring, a phonetic correction or a partial name.
export function safeVoiceNavigation(text: string, champions: readonly { id: string; name: string }[]) {
  const russian = /^(?:\u043e\u0442\u043a\u0440\u043e\u0439|\u043f\u043e\u043a\u0430\u0436\u0438) (.+?)\.?$/i.exec(text.trim());
  if (russian) {
    const targets = {
      "\u043a\u0443\u0437\u043d\u0438\u0446\u0443": "forge", "\u043c\u0435\u0442\u0443": "meta", "\u043c\u0430\u0442\u0447\u0430\u043f\u044b": "matchups", "\u043c\u0430\u0442\u0447-\u0430\u043f\u044b": "matchups",
      "\u0441\u043a\u0430\u0443\u0442\u0438\u043d\u0433": "scouting", "\u043f\u043b\u0435\u0439\u0431\u0443\u043a": "playbook", "\u043a\u043b\u0430\u0448": "clash", "\u043b\u0430\u0431\u043e\u0440\u0430\u0442\u043e\u0440\u0438\u044e": "research", "\u0441\u043a\u0440\u0438\u043c\u044b": "signals",
    } as const;
    const name = russian[1].toLowerCase();
    if (Object.hasOwn(targets, name)) return { view: targets[name as keyof typeof targets] };
    return;
  }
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
