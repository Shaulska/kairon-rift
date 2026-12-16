/**
 * Sample text against composited CSS backgrounds, including translucent fills.
 * Run inside page.evaluate. This is a regression proxy, not full WCAG evidence:
 * it samples gradient endpoints and grid intersections, not actual shadows or blur.
 */
export function minimumTextContrast(selector) {
  const cache = new Map();
  const brush = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  function parse(color) {
    if (!cache.has(color)) {
      brush.clearRect(0, 0, 1, 1);
      brush.fillStyle = color;
      brush.fillRect(0, 0, 1, 1);
      cache.set(color, Array.from(brush.getImageData(0, 0, 1, 1).data, (n) => n / 255));
    }
    return cache.get(color);
  }
  function over(fg, bg) {
    return bg.map((value, i) => fg[i] * fg[3] + value * (1 - fg[3]));
  }
  function luminance(rgb) {
    const [r, g, b] = rgb.map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  const root = getComputedStyle(document.documentElement);
  const canvas = ["--bg-canvas-edge", "--bg-canvas-center"].map((token) =>
    parse(root.getPropertyValue(token).trim() || getComputedStyle(document.body).backgroundColor).slice(0, 3),
  );
  const grid = parse(root.getPropertyValue("--bg-grid-line").trim() || "transparent");
  // One horizontal and one vertical stroke can overlap above the canvas.
  for (const base of [...canvas]) canvas.push(over(grid, base), over(grid, over(grid, base)));
  const backgrounds = new WeakMap();
  function background(el) {
    if (!el || el === document.body) return canvas;
    if (!backgrounds.has(el)) {
      const fill = parse(getComputedStyle(el).backgroundColor);
      backgrounds.set(el, background(el.parentElement).map((color) => over(fill, color)));
    }
    return backgrounds.get(el);
  }
  let min = null;
  for (const el of document.querySelectorAll(selector)) {
    if (
      !el.getClientRects().length ||
      (!el.matches("input,button,textarea,select") &&
        ![...el.childNodes].some((n) => n.nodeType === Node.TEXT_NODE && n.textContent.trim()))
    ) {
      continue;
    }
    const ink = parse(getComputedStyle(el).color);
    for (const bg of background(el)) {
      const a = luminance(over(ink, bg));
      const b = luminance(bg);
      const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      if (!min || ratio < min[0]) min = [ratio, el.tagName, el.className, getComputedStyle(el).color, bg];
    }
  }
  if (!min) throw Error("No rendered text to check for " + selector);
  return min;
}
