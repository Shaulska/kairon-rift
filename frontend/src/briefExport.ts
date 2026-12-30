// SPDX-License-Identifier: AGPL-3.0-only
import type { BriefTextNode, BriefUnavailableCell, CustomBriefDraft, CustomBriefSection, CatalogView, DualBriefExportResponse, TacticalBriefDraft, WorkspaceExportResponse } from "../../contracts/generated/http";
import { championMonogram, localPortraitPath } from "./Champion";
import { BRAND_PATH, riotNotice } from "./Design";

export type DownloadFormat = "PNG" | "JPEG" | "DOC";
type Row = { cells?: string[]; label: string; value: string; picks?: string[]; cues?: [string, string][] };
type Section = { heading: string; rows: Row[] };

type ApprovedBrief = DualBriefExportResponse | WorkspaceExportResponse;

// Reverse export_service._markdown's single escaping pass as plain text.
// Word output escapes this again at the HTML boundary.
function workspaceText(value: string) {
  return value.replace(/\\([\\`*\[\]~|])/g, "$1").replaceAll("&lt;", "<").replaceAll("&gt;", ">")
    .replaceAll("&quot;", '"').replaceAll("&#x27;", "'").replaceAll("&amp;", "&");
}

// Interpret only approved server Markdown. Unknown rows stay literal.
function parseBrief(brief: ApprovedBrief) {
  if (brief.format !== "md" && brief.format !== "MARKDOWN") throw new Error("Expected an approved Markdown brief");
  const lines = brief.content.trim().split(/\r?\n/);
  const title = lines.shift()?.replace(/^# /, "") ?? "";
  const audience = !("audience" in brief) ? "TEAM · WORKSPACE BRIEF" :
    (brief.audience === "player" ? "PLAYER-SAFE BRIEF" : "INTERNAL STAFF BRIEF") +
    " · v" + brief.brief_version;
  const meta: Row[] = [];
  let rows = meta;
  const sections: Section[] = [];
  let heading = "";
  const footer = lines.at(-2) === "---" ? lines.splice(-2)[1] : "";
  for (const line of lines) {
    if (!line) continue;
    if (heading === "Win Condition" && !rows.length && line !== "## Locked Draft Picks") {
      rows.push({ label: "", value: line });
      continue;
    }
    if (line.startsWith("## ")) {
      heading = line.slice(3);
      rows = [];
      sections.push({ heading, rows });
      continue;
    }
    if (brief.format === "MARKDOWN") {
      const field = /^- \*\*(.*?)\*\* · (.*)$/.exec(line);
      rows.push(field ? { label: workspaceText(field[1]), value: workspaceText(field[2]) } : { label: "", value: line });
      continue;
    }
    const task = heading.startsWith("Role Tasks") &&
      /^- (?:\[([^\]]+)\] )?\*\*(\w+)\*\* \((.*?)\): (.*?) — (Stop\b.*)$/i.exec(line);
    if (task) {
      const [, status, role, phase, instruction, fallback] = task;
      const split = instruction.indexOf(" → ");
      const cues: [string, string][] = split < 0 ? [["When", instruction]] :
        [["When", instruction.slice(0, split)], ["Action", instruction.slice(split + 3)]];
      cues.push(["Fallback", fallback]);
      rows.push({ label: [role, phase, status].filter(Boolean).join(" · "), value: "", cues });
      continue;
    }
    const field = /^- \*\*(.+?):\*\* (.*)$/.exec(line);
    const label = field?.[1] ?? "";
    const value = field?.[2] ?? line.replace(/^- /, "");
    const isTeam = heading === "Locked Draft Picks" ? !!label && label !== "Confirmed Roles"
      : heading === "Locked Draft" && label.endsWith(" Picks");
    rows.push({ label, value, picks: isTeam && value !== "None" ? value.split(", ") : undefined });
  }
  // Lead with the map and its decision. Keep the cutoff visible and retain every provenance row.
  if (brief.format === "MARKDOWN" && sections[0]?.heading === "Provenance") {
    const provenance = sections.shift()!;
    const first = ["scope", "perspective_kind", "as_of_cutoff", "plan_status"];
    meta.push(...provenance.rows.filter(row => first.includes(row.label)));
    sections.push({ ...provenance, rows: provenance.rows.filter(row => !first.includes(row.label)) });
  }
  return { title, audience, sections, meta, footer, hash: brief.context_hash.slice(0, 19) };
}

type Brief = ReturnType<typeof parseBrief>;

function escapeHtml(value: string) {
  return value.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}

function wordDocument(brief: Brief) {
  const table = (rows: Row[]) => "<table>" + rows.map(row => {
    const label = row.label ? "<th>" + escapeHtml(row.label) + "</th>" : "";
    const value = row.cues ? row.cues.map(([key, cue]) =>
      "<b>" + key + "</b> &nbsp; " + escapeHtml(cue)).join("<br>") : escapeHtml(row.value);
    return "<tr>" + label + (label ? "<td>" : '<td colspan="2">') + value + "</td></tr>";
  }).join("") + "</table>";
  const html = `<!doctype html>
<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word" lang="en">
<head><meta http-equiv="Content-Type" content="text/html; charset=utf-8"><title>${escapeHtml(brief.title)}</title><style>
@page { size: A4; margin: 18mm; }
body { font: 11pt "Plus Jakarta Sans", sans-serif; color: #0f1f35; }
h1 { font-size: 19pt; } h2 { font-size: 14pt; color: #0c5e78; margin-bottom: 5pt; }
h1, h2 { page-break-after: avoid; }
table { width: 100%; border-collapse: collapse; table-layout: fixed; }
tr { page-break-inside: avoid; }
th, td { text-align: left; vertical-align: top; padding: 6pt; border: 1pt solid #d2dce1; overflow-wrap: anywhere; word-break: break-word; }
th { width: 30%; background: #f4f3ee; } p { font-size: 9pt; color: #465a73; overflow-wrap: anywhere; }
</style></head><body>
<b>KAIRON RIFT &nbsp; / &nbsp; ${escapeHtml(brief.audience)}</b>
<h1>${escapeHtml(brief.title)}</h1>${table(brief.meta)}
${brief.sections.map(s => "<h2>" + escapeHtml(s.heading) + "</h2>" + table(s.rows)).join("")}
<p>${escapeHtml([brief.footer, brief.hash].filter(Boolean).join(" · "))}</p><p>${escapeHtml(riotNotice)}</p>
</body></html>`;
  // A leading BOM prevents the macOS importer from recognizing Word HTML.
  return new Blob([html], { type: "application/msword;charset=utf-8" });
}

async function portraits(brief: Brief, catalog: CatalogView | null, signal: AbortSignal) {
  const art = new Map<string, ImageBitmap>();
  const picks = new Set(brief.sections.flatMap(s => s.rows.flatMap(r => r.picks ?? [])));
  await Promise.all([...picks].map(async name => {
    const path = catalog?.champions.find(item => item.name === name || item.id === name)?.image_url;
    if (!path || !localPortraitPath.test(path)) return;
    try {
      const response = await fetch(path, { mode: "same-origin", redirect: "error", cache: "force-cache",
        signal: AbortSignal.any([signal, AbortSignal.timeout(2500)]) });
      if (response.ok) art.set(name, await createImageBitmap(await response.blob()));
    } catch {
      // A missing, redirected or undecodable portrait falls back to the approved name.
    }
  }));
  return art;
}

function wrap(ctx: CanvasRenderingContext2D, text: string, width: number) {
  const lines: string[] = [];
  let line = "";
  for (const word of text.split(/\s+/)) {
    const next = line ? line + " " + word : word;
    if (ctx.measureText(next).width <= width) {
      line = next;
      continue;
    }
    if (line) lines.push(line);
    line = "";
    for (const char of word) {
      if (ctx.measureText(line + char).width > width) {
        lines.push(line);
        line = "";
      }
      line += char;
    }
  }
  if (line) lines.push(line);
  return lines;
}

function drawCard(brief: Brief, art: Map<string, ImageBitmap>, compact: boolean) {
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d")!;
  const styles = getComputedStyle(document.documentElement);
  const token = (name: string) => styles.getPropertyValue("--" + name).trim();
  const ink = token("ink-primary"), muted = token("ink-secondary"), accent = token("ro-interactive");
  const tint = brief.audience.startsWith("PLAYER") ? token("semantic-emerald") : accent;
  const bg = token("bg-canvas-edge"), paper = token("z0-surface-opaque");
  const ui = token("font-ui").replace("sans-serif", "system-ui, sans-serif");
  const mono = token("font-mono");
  const inner = 1104;

  function box(x: number, y: number, w: number, h: number, radius: number, fill: string) {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, radius);
    ctx.fillStyle = fill;
    ctx.fill();
  }
  function label(text: string, x: number, y: number, font: string, color: string) {
    ctx.font = font;
    ctx.fillStyle = color;
    ctx.fillText(text, x, y);
  }

  // Measure once with the exact export fonts, then paint at 2x. All rows grow
  // with their contents, including unbroken IDs, long team names and notes.
  function layout(paint: boolean) {
    let y = 44;
    if (paint && !compact) {
      ctx.save();
      ctx.translate(75, y + 27);
      ctx.scale(0.061, 0.061);
      ctx.fillStyle = accent;
      const mark = new Path2D(BRAND_PATH);
      ctx.fill(mark);
      ctx.rotate(Math.PI);
      ctx.fill(mark);
      ctx.rotate(Math.PI / 4);
      box(-80.249, -80.249, 160.499, 160.499, 15.25, accent);
      ctx.restore();
      label("KAIRON RIFT", 114, y + 39, "700 34px " + token("font-display"), ink);
      const font = "500 21px " + mono;
      ctx.font = font;
      const width = ctx.measureText(brief.audience).width + 52;
      box(1152 - width, y, width, 54, 27, tint);
      label(brief.audience, 1178 - width, y + 34, font, bg);
    }
    if (!compact) y += 86;
    function paragraph(value: string, font: string, color: string, leading: number, x = 48, width = inner) {
      ctx.font = font;
      for (const line of wrap(ctx, value, width)) {
        if (paint) label(line, x, y + leading * 0.77, font, color);
        y += leading;
      }
    }
    if (!compact) paragraph(brief.title, "750 42px " + ui, ink, 58);
    if (!compact) y += 12;
    const issued = brief.meta.find(r => r.label === "Issued" || r.label === "Issued By");
    const metadata = brief.meta.filter(r => r !== issued && !["Context Hash", "Brief Version"].includes(r.label));
    paragraph(metadata.map(r => [r.label, r.value].filter(Boolean).join(" ")).join("   ·   "), "500 21px " + mono, muted, 32);
    for (const section of brief.sections) {
      if (section.heading) {
        y += 32;
        paragraph(section.heading, "700 29px " + ui, accent, 42);
        y += 12;
      }
      for (const row of section.rows) {
        const top = y;
        y += 18;
        const nameFont = "700 22px " + ui;
        const bodyFont = "500 24px " + ui;
        const picks = row.picks;
        if (row.cells) {
          const width = (inner - 48) / row.cells.length;
          const start = y;
          let bottom = y;
          row.cells.forEach((cell, index) => {
            y = start;
            paragraph(cell, index === 0 ? nameFont : bodyFont, ink, 34, 72 + width * index, width - 12);
            bottom = Math.max(y, bottom);
          });
          y = bottom;
        } else if (picks && picks.length <= 5) {
          paragraph(row.label, nameFont, muted, 32, 72, inner - 48);
          y += 12;
          ctx.font = nameFont;
          const names = picks.map(name => wrap(ctx, name, 140));
          const height = Math.max(60, ...names.map(lines => lines.length * 28));
          if (paint) picks.forEach((name, index) => {
            const x = 72 + index * 214;
            const center = y + height / 2;
            const image = art.get(name);
            box(x, center - 30, 60, 60, 12, token("ro-selected"));
            if (image) {
              ctx.save();
              ctx.clip();
              ctx.drawImage(image, x, center - 30, 60, 60);
              ctx.restore();
            } else {
              ctx.textAlign = "center";
              label(championMonogram(name), x + 30, center + 8, nameFont, accent);
              ctx.textAlign = "left";
            }
            const lines = names[index];
            lines.forEach((part, i) => label(part, x + 70, center - lines.length * 14 + 22 + i * 28, nameFont, ink));
          });
          y += height;
        } else if (row.cues) {
          paragraph(row.label, "500 22px " + mono, tint, 32, 72, inner - 48);
          for (const [key, cue] of row.cues) {
            y += 6;
            if (paint) label(key, 72, y + 27, nameFont, muted);
            paragraph(cue, bodyFont, ink, 36, 235, 891);
          }
        } else {
          const start = y;
          if (row.label) paragraph(row.label, nameFont, muted, 34, 72, 208);
          const end = y;
          y = start;
          const font = row.label === "Confirmed Roles" || row.label === "Bans" ? "600 21px " + ui : bodyFont;
          paragraph(row.value, font, ink, 36, row.label ? 300 : 72, row.label ? 828 : inner - 48);
          y = Math.max(y, end);
        }
        y += 18;
        if (paint) {
          ctx.save();
          ctx.globalCompositeOperation = "destination-over";
          box(48, top, inner, y - top, 16, paper);
          ctx.restore();
        }
        y += 8;
      }
    }
    if (compact) return y + 36;
    y += 28;
    const timestamp = issued?.value.split(" at ").at(-1);
    if (timestamp) paragraph("Issued " + timestamp, "500 19px " + mono, muted, 28);
    paragraph(brief.footer.includes(brief.hash) ? brief.footer : [brief.footer, brief.hash].filter(Boolean).join(" · "), "500 19px " + mono, muted, 28);
    y += 14;
    paragraph(riotNotice, "500 17px " + ui, muted, 25);
    return y + 40;
  }
  const height = layout(false);
  if (height > 16000) throw new Error("Brief exceeds image height");
  canvas.width = 2400;
  canvas.height = height * 2;
  ctx.scale(2, 2);
  layout(true);
  ctx.globalCompositeOperation = "destination-over";
  box(0, 0, 1200, height, 0, bg);
  return canvas;
}

export async function createBriefFile(brief: ApprovedBrief, format: DownloadFormat,
  catalog: CatalogView | null, signal: AbortSignal): Promise<Blob> {
  return renderFile(parseBrief(brief), format, catalog, signal);
}

async function renderFile(parsed: Brief, format: DownloadFormat, catalog: CatalogView | null, signal: AbortSignal, compact = false) {
  if (format === "DOC") return wordDocument(parsed);
  const art = await portraits(parsed, catalog, signal);
  try {
    await document.fonts.ready;
    signal.throwIfAborted();
    const canvas = drawCard(parsed, art, compact);
    const type = format === "PNG" ? "image/png" : "image/jpeg";
    return await new Promise<Blob>((resolve, reject) => canvas.toBlob(blob => {
      if (blob?.type === type) resolve(blob);
      else reject(new Error("Image encoding failed"));
    }, type, 0.92));
  } finally {
    art.forEach(image => image.close());
  }
}

export function tacticalSections(brief: TacticalBriefDraft) {
  return [
    ["Draft Plan", brief.draft_plan],
    ["Early", brief.early_game],
    ["Mid", brief.mid_game],
    ["Late", brief.late_game],
    ["Vision & River", brief.vision_and_river],
    ["Macro & Micro", brief.macro_and_micro],
  ] as const;
}

function staffDraft(brief: TacticalBriefDraft, citations: string[]): Brief {
  const rows = (items: string[]) => items.map(value => ({ label: "", value }));
  return {
    title: brief.title, audience: "STAFF DRAFT · FOR REVIEW",
    meta: rows([brief.coach_directive]),
    sections: [
      ...tacticalSections(brief).map(([heading, items]) => ({ heading, rows: rows(items) })),
      { heading: "Limits and sources", rows: rows([...brief.caveats, ...citations]) },
    ],
    footer: "Copilot proposal · Coach review required", hash: "",
  };
}

export function tacticalMarkdown(brief: TacticalBriefDraft, citations: string[]) {
  const draft = staffDraft(brief, citations);
  const literal = (value: string) => value.replace(/\s+/g, " ").replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;").replaceAll(">", "&gt;").replace(/[\\`*_[\]~|]/g, "\\$&");
  return [
    "# " + literal(draft.title), draft.audience, literal(brief.coach_directive),
    ...draft.sections.map(s => "## " + s.heading + "\n" + s.rows.map(r => "- " + literal(r.value)).join("\n")),
    draft.footer,
  ].join("\n\n");
}

export async function exportCopilotTacticalBrief(brief: TacticalBriefDraft, citations: string[],
  format: DownloadFormat, theme: "dark" | "light", catalog: CatalogView | null) {
  const blob = await renderFile(staffDraft(brief, citations), format, catalog, new AbortController().signal);
  const link = document.createElement("a");
  link.download = `kairon-staff-draft-${theme}.${format.toLowerCase()}`;
  link.href = URL.createObjectURL(blob);
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

export type CustomFormat = DownloadFormat | "Markdown" | "Copy" | "Chat" | "HTML";
export type CustomBlock = CustomBriefSection["blocks"][number];

export function briefLine(node: BriefTextNode | BriefUnavailableCell): string {
  return "unavailable_reason" in node ? "Unavailable · " + node.unavailable_reason :
    [node.text, node.prerequisites, node.fallback].filter(Boolean).join(" · ");
}

export function briefLeaves(block: CustomBlock) {
  return block.kind === "group" ? block.blocks : [block];
}

// No source identifiers, prompts, actors, hidden HTML data, or remote assets.
// A short player card has only its requested logical lines in every format.
export async function customFile(draft: CustomBriefDraft, format: CustomFormat, signal: AbortSignal) {
  const player = draft.audience === "PLAYER_SAFE";
  const compact = player && draft.sections.length === 1 && draft.sections[0].blocks.length === 1 &&
    draft.sections[0].blocks[0].kind === "paragraph";
  const audience = player ? "PLAYER-SAFE" : "STAFF DRAFT · REVIEW BEFORE SHARING";
  const md = (line: string) => format === "Chat" ? line : line.replace(/[\\`*_[\]~|]/g, "\\$&");
  const lines = compact ? [] : [audience, (format === "Chat" ? "" : "# ") + md(draft.title)];
  const markup = compact ? [] : [`<header>${audience}</header><h1>${escapeHtml(draft.title)}</h1>`];
  const sections: Section[] = [];
  for (const section of draft.sections) {
    let rows: Row[] = [];
    const heading = (name: string) => {
      rows = [];
      sections.push({ heading: name, rows });
      if (name) {
        markup.push("<h2>" + escapeHtml(name) + "</h2>");
        lines.push((format === "Chat" ? "" : "## ") + md(name));
      }
    };
    heading(compact ? "" : section.heading ?? "");
    for (const block of section.blocks) {
      if (block.kind === "group") heading(block.label);
      for (const leaf of briefLeaves(block)) {
        if (leaf.kind === "table") {
          const head = ["Decision", ...leaf.columns];
          const cells = leaf.rows.map((row, i) => [leaf.row_labels[i], ...row.map(briefLine)]);
          const tableRow = (values: string[]) => "| " + values.map(md).join(" | ") + " |";
          lines.push("", tableRow(head));
          if (format !== "Chat") lines.push(tableRow(head.map(() => "---")));
          lines.push(...cells.map(tableRow), "");
          rows.push(...[head, ...cells].map(row => ({ label: "", value: "", cells: row })));
          markup.push('<table><thead><tr>' + head.map(value => '<th scope="col">' + escapeHtml(value) + '</th>').join("") +
            '</tr></thead><tbody>' + cells.map(([name, ...values]) =>
              '<tr><th scope="row">' + escapeHtml(name) + '</th>' +
              values.map(v => "<td>" + escapeHtml(v) + "</td>").join("") + "</tr>").join("") + "</tbody></table>");
          continue;
        }
        const paragraph = leaf.kind === "paragraph";
        const ordered = leaf.kind === "checklist" && leaf.ordered;
        const list = ordered ? "ol" : "ul";
        const tag = paragraph ? "p" : "li";
        if (!paragraph) markup.push("<" + list + ">");
        (paragraph ? leaf.lines : leaf.items).forEach((node, i) => {
          const text = briefLine(node);
          const prefix = paragraph ? "" : ordered ? (i + 1) + ". " : leaf.kind === "checklist" ? "- [ ] " : "- ";
          lines.push(prefix + md(text));
          rows.push({ label: "", value: prefix + text });
          const box = !ordered && leaf.kind === "checklist" ? "☐ " : "";
          markup.push("<" + tag + ">" + box + escapeHtml(text) + "</" + tag + ">");
        });
        if (!paragraph) markup.push("</" + list + ">");
      }
    }
  }
  const footer = compact ? "" : draft.caveats.join(" · ");
  if (footer) {
    lines.push("", md(footer));
    markup.push("<footer>" + escapeHtml(footer) + "</footer>");
  }
  if (format === "PNG" || format === "JPEG") {
    return renderFile({ audience, title: draft.title, meta: [], sections, footer, hash: "" }, format, null, signal, compact);
  }
  if (format === "DOC" || format === "HTML") {
    const html = `<!doctype html><html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Match brief</title><style>
@page{size:A4;margin:17mm}body{max-width:176mm;margin:16mm auto;padding:0 6mm;background:white;color:#0f1f35;
font:12pt/1.55 "Plus Jakarta Sans",sans-serif;overflow-wrap:anywhere}
header,h2{font-size:12pt;color:#0c5e78;font-weight:700}h1{font-size:20pt}h1,h2,header{break-after:avoid}
p,li,tr,footer{break-inside:avoid}p{padding:9pt 0;border-bottom:1pt solid #cdd5df}footer{margin-top:14pt;font-size:10pt}
table{width:100%;table-layout:fixed;border-collapse:collapse}th,td{border:1pt solid #cdd5df;padding:7pt;text-align:left;vertical-align:top}
@media print{body{margin:0;padding:0;max-width:none}thead{display:table-header-group}tr{page-break-inside:avoid}}
</style></head><body>${markup.join("")}</body></html>`;
    return new Blob([html], { type: format === "DOC" ? "application/msword;charset=utf-8" : "text/html;charset=utf-8" });
  }
  return new Blob([lines.join("\n")], { type: format === "Markdown" ? "text/markdown;charset=utf-8" : "text/plain" });
}
