// The compare page. Builds the whole DOM from `window.COMPARE` (data.js),
// written by `swinter compare`. No dependencies, no network.
//
// As on the proof page, a *pair* is the same sample set twice, once per
// font, in two layers; CSS decides how a pair shows (overlaid, side by
// side, flipped, outlined), and custom properties carry each side's
// font, axes, features and size to every pair at once.
//
// What is new here: the two fonts are different designs. So the page
// *resolves* a comparison before it shows one: which face of the
// reference stands against ours (by stem thickness when the weights
// are linked) and by how much it is scaled (so cap heights or
// x-heights agree). `resolve` does that from numbers measured at build
// time; the browser only renders.

(() => {
"use strict";

const D = window.COMPARE;
const { clamp, h, fill, fmt, hex, plural, featureCss, variationCss, segment,
  press } = window.SHEET;
const root = document.documentElement;
const main = document.getElementById("page");

const OURS = D.families[0];
const REFS = D.families.slice(1);
const SIDES = ["ours", "ref"];

const TABS = [
  ["glyph", "Glyph", "G"], ["glyphs", "All glyphs", "A"],
  ["text", "Text", "T"], ["kerning", "Kerning", "K"],
  ["weights", "Weights", "W"],
];
const VIEWS = [
  ["side", "Side by side"], ["overlay", "Overlay"], ["flip", "Flip"],
  ["outline", "Outline"],
];
const MATCHES = [["cap", "cap height"], ["x", "x-height"], ["em", "em"]];
const PINS = [["center", "centre"], ["start", "origin"], ["end", "end"]];
const VERDICTS = [
  ["ours", "prefer ours", "O"], ["ref", "prefer reference", "R"],
  ["again", "look again", "L"],
];

// Columns of a face's `metrics` rows.
const CAP = 0, XH = 1, ASC = 2, DESC = 3, STEM = 4;

const BLINK_MS = 650;

// Words of the reader's text the Kerning tab sets as tiles, at most.
const OWN_TILES = 24;

// Characters from which a word is laid in pieces, and their length.
const LONG_WORD = 16;
const PIECE = 6;
const NBSP = "\u00a0";

const slug = (name) => name.toLowerCase().replace(/[^a-z0-9]+/g, "-")
  .replace(/^-|-$/g, "");

// A face knows its family: the facts of a face are filed under it.
for (const family of D.families) {
  for (const faces of Object.values(family.styles)) {
    for (const face of faces) face.family = family;
  }
}

// ---------------------------------------------------------------------------
// State

// What the reader set. Mirrored in the URL hash, so a link or a
// screenshot script can name any state of the page.
const DEFAULTS = {
  face: "",           // ours, if static: the face id
  rface: "",          // reference, if static and unlinked: the face id
  tab: "glyph",
  view: "overlay",
  flip: "ours",       // the side a flip shows
  ref: slug(REFS[0].name),
  style: D.styles[0].id,
  link: true,         // the reference's weight follows ours
  match: "cap",       // what the two fonts agree in: one of MATCHES
  pin: "center",      // what a single glyph agrees in: one of PINS
  size: 64,           // px, of the large samples
  cp: 0x52,           // the character of the Glyph tab
  q: "",              // All glyphs: search
  sec: "",            // All glyphs: one section, or all
  only: "",           // All glyphs: "noref", "noours" or "marked"
  set: D.texts.sets[0].id,
  text: "",           // the reader's own sample text; "" shows the page's
  sort: false,        // Kerning: largest difference first
  theme: "",          // "", "light" or "dark"
};

const state = {
  ...DEFAULTS,
  blink: false,
  axes: {},           // ours: tag -> value, defaults left out
  rax: {},            // reference: tag -> value set by hand
  feats: {},          // ours: tag -> 0 | 1, where not the default
  rfeats: {},         // the same for the reference
};

const refFamily = () => REFS.find((f) => slug(f.name) === state.ref)
  || REFS[0];
const facesOf = (family) => family.styles[state.style] || [];
const isVariable = (face) => face.axes.length > 0;
const styleName = () => D.styles.find((s) => s.id === state.style).name;

function readFeatures(text, into) {
  for (const tag of (text || "").split(",").filter(Boolean)) {
    if (tag[0] === "-") into[tag.slice(1)] = 0;
    else into[tag] = 1;
  }
}

const writeFeatures = (feats) => Object.entries(feats)
  .map(([tag, on]) => (on ? tag : "-" + tag)).join(",");

function readHash() {
  const params = new URLSearchParams(location.hash.slice(1));
  const pick = (key, name, options) => {
    if (options.some(([id]) => id === params.get(name))) {
      state[key] = params.get(name);
    }
  };
  pick("tab", "t", TABS);
  pick("view", "v", VIEWS);
  pick("flip", "flip", SIDES.map((s) => [s]));
  pick("style", "s", D.styles.map((s) => [s.id]));
  pick("ref", "r", REFS.map((f) => [slug(f.name)]));
  pick("match", "m", MATCHES);
  pick("pin", "p", PINS);
  pick("set", "set", D.texts.sets.map((s) => [s.id]));
  pick("only", "only", [["noref"], ["noours"], ["marked"]]);

  if (params.has("size")) state.size = clamp(+params.get("size"), 12, 240);
  if (params.has("c")) state.cp = parseInt(params.get("c"), 16) || state.cp;
  for (const key of ["q", "sec", "text", "theme", "face", "rface"]) {
    if (params.has(key)) state[key] = params.get(key);
  }
  state.link = params.get("link") !== "0";
  state.sort = params.has("sort");
  readFeatures(params.get("f"), state.feats);
  readFeatures(params.get("rf"), state.rfeats);

  // Any other key is an axis: ours as `wght`, the reference's `r.wght`.
  for (const [key, value] of params) {
    if (key.startsWith("r.")) state.rax[key.slice(2)] = +value;
    else if (/^[A-Za-z]{4}$/.test(key) && !(key in state)) {
      state.axes[key] = +value;
    }
  }
}

function writeHash() {
  const params = new URLSearchParams();
  const put = (name, key) => {
    if (state[key] !== DEFAULTS[key]) params.set(name, state[key]);
  };
  put("t", "tab");
  put("r", "ref");
  put("v", "view");
  if (state.view === "flip") put("flip", "flip");
  put("s", "style");
  put("m", "match");
  put("p", "pin");
  put("size", "size");
  if (state.cp !== DEFAULTS.cp) params.set("c", state.cp.toString(16));
  for (const key of ["q", "sec", "only", "set", "text", "theme", "face",
    "rface"]) {
    put(key, key);
  }
  if (!state.link) params.set("link", "0");
  if (state.sort) params.set("sort", "1");
  if (writeFeatures(state.feats)) params.set("f", writeFeatures(state.feats));
  if (writeFeatures(state.rfeats)) {
    params.set("rf", writeFeatures(state.rfeats));
  }
  for (const [tag, value] of Object.entries(state.axes)) {
    params.set(tag, value);
  }
  for (const [tag, value] of Object.entries(state.rax)) {
    if (tag !== "wght" || !state.link) params.set("r." + tag, value);
  }
  const hash = params.toString();
  history.replaceState(null, "", hash ? "#" + hash : location.pathname);
}

// ---------------------------------------------------------------------------
// Small helpers

const signed = (n) => (n > 0 ? "+" : n < 0 ? "−" : "") + Math.abs(n);
const round = (n) => Math.round(n);
const least = (items, cost) => items.reduce(
  (best, item) => (cost(item) < cost(best) ? item : best));
const escape = (text) => text.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt()};`);

// A character as a sample: a mark needs something to sit on.
function sampleOf(cp) {
  const isMark = (nameOf(cp) || "").startsWith("COMBINING");
  return (isMark ? NBSP : "") + String.fromCodePoint(cp);
}

function toast(text) {
  const el = document.getElementById("toast");
  el.textContent = text;
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { el.hidden = true; }, 1800);
}

// ---------------------------------------------------------------------------
// Facts: the bulk of each family, loaded when first needed

const facts = {};    // family id -> what its facts file holds, decoded
const loading = {};  // family id -> promise of it

// Unpack runs `[start, count, ...]` into code points.
function expand(runs) {
  const out = [];
  for (let i = 0; i < runs.length; i += 2) {
    for (let n = 0; n < runs[i + 1]; n++) out.push(runs[i] + n);
  }
  return out;
}

// Called by a facts file, see `site.py`.
D.loaded = (id, data) => {
  data.where = new Map();  // code point -> section name
  for (const section of data.sections) {
    for (const cp of expand(section.cps)) data.where.set(cp, section.name);
  }
  for (const face of Object.values(data.faces)) {
    face.cps = expand(face.chars);
    face.index = new Map(face.cps.map((cp, i) => [cp, i]));
  }
  facts[id] = data;
  loading[id].done();
};

function need(family) {
  loading[family.id] ??= (() => {
    let done;
    const promise = new Promise((resolve) => { done = resolve; });
    promise.done = done;
    document.head.append(h("script", { src: family.facts }));
    return promise;
  })();
  return loading[family.id];
}

const factsOf = (face) => facts[face.family.id]?.faces[face.id];
const has = (side, cp) => !!side && !!factsOf(side.face)?.index.has(cp);

function nameOf(cp) {
  for (const data of Object.values(facts)) {
    if (data.names[cp]) return data.names[cp];
  }
  return cp >= 0xe000 && cp <= 0xf8ff ? "private use" : "";
}

function sectionOf(cp) {
  for (const data of Object.values(facts)) {
    if (data.where.has(cp)) return data.where.get(cp);
  }
  return "";
}

// ---------------------------------------------------------------------------
// The grid: where a face was measured

// A face has two grids, see `facts.py`: `grid` for its heights and
// stem, a coarser `bulk` for what is measured per glyph and per pair.

// Per axis of `face`: the index below `loc` on `grid` and how far
// towards the next, 0..1.
function spans(face, loc, grid = face.grid) {
  return face.axes.map((axis, i) => {
    const values = grid[i];
    const value = clamp(loc[axis.tag] ?? axis.default, values[0],
      values[values.length - 1]);
    let low = values.length - 2;
    while (low > 0 && values[low] > value) low--;
    low = Math.max(low, 0);
    const step = (values[low + 1] ?? value) - values[low];
    return [low, step ? (value - values[low]) / step : 0];
  });
}

// Heights and stem of `face` at `loc`: measured on the grid, and
// between its points interpolated along every axis, as the font does.
function metricsAt(face, loc) {
  if (!isVariable(face)) return face.metrics[0];

  const at = spans(face, loc);
  const out = [0, 0, 0, 0, 0];
  for (let corner = 0; corner < 1 << at.length; corner++) {
    let weight = 1;
    let row = 0;
    at.forEach(([low, t], i) => {
      const up = (corner >> i) & 1;
      weight *= up ? t : 1 - t;
      row = row * face.grid[i].length + Math.min(
        low + up, face.grid[i].length - 1);
    });
    if (!weight) continue;
    face.metrics[row].forEach((value, k) => {
      out[k] = value == null || out[k] == null ? null : out[k] + weight * value;
    });
  }
  return out;
}

// The point of the bulk grid nearest to `loc`: its row in the lists
// per location, its location, and whether `loc` is on it.
function nearestPoint(face, loc) {
  let row = 0;
  let exact = true;
  const point = {};
  spans(face, loc, face.bulk).forEach(([low, t], i) => {
    const values = face.bulk[i];
    const index = Math.min(low + Math.round(t), values.length - 1);
    const value = loc[face.axes[i].tag] ?? face.axes[i].default;
    row = row * values.length + index;
    point[face.axes[i].tag] = values[index];
    exact &&= values[index] === value;
  });
  return { row, point, exact };
}

// ---------------------------------------------------------------------------
// Resolving a comparison

// A *side* is one face at one place: `{face, loc, m}`, `m` its metrics
// there.
const place = (face, loc) => ({ face, loc, m: metricsAt(face, loc) });

const defaultsOf = (face) => Object.fromEntries(
  face.axes.map((axis) => [axis.tag, axis.default]));
const regular = (faces) => least(faces, (f) => Math.abs(f.weight - 400));
const weightOf = (side) => side.loc.wght ?? side.face.weight;

// How heavy a side looks: its capital stem in cap heights. Weight
// numbers lie (a Light named 400, a Bold named 600); this does not.
const stemOf = (side) => (side.m[STEM] && side.m[CAP]
  ? side.m[STEM] / side.m[CAP] : null);

// Ours where the reader put it. `over` moves it: `{wght}` on the axes,
// or `{face}` for a static family.
function oursAt(over = {}) {
  const faces = facesOf(OURS);
  if (!isVariable(faces[0])) {
    const id = over.face || state.face;
    return place(faces.find((f) => f.id === id) || regular(faces), {});
  }
  const loc = defaultsOf(faces[0]);
  for (const axis of faces[0].axes) {
    const value = over[axis.tag] ?? state.axes[axis.tag];
    if (value != null) loc[axis.tag] = clamp(value, axis.min, axis.max);
  }
  return place(faces[0], loc);
}

// The side of `family` that stands against ours at `a`; null when the
// family has no face of this style.
function refAt(a, family = refFamily()) {
  const faces = facesOf(family);
  if (!faces.length) return null;

  if (!isVariable(faces[0])) {
    const byHand = faces.find((f) => f.id === state.rface) || regular(faces);
    return state.link
      ? least(faces.map((f) => place(f, {})), (b) => weightGap(a, b))
      : place(byHand, {});
  }

  const loc = defaultsOf(faces[0]);
  for (const axis of faces[0].axes) {
    const value = state.rax[axis.tag];
    if (value != null) loc[axis.tag] = clamp(value, axis.min, axis.max);
  }
  const wght = faces[0].axes.findIndex((axis) => axis.tag === "wght");
  if (state.link && wght >= 0) {
    loc.wght = matchWeight(a, faces[0], loc, wght);
  }
  return place(faces[0], loc);
}

// How far two sides are apart in weight: by stems when both have one
// measured, else by their weight numbers.
function weightGap(a, b) {
  const [sa, sb] = [stemOf(a), stemOf(b)];
  return sa && sb ? Math.abs(Math.log(sb / sa))
    : Math.abs(weightOf(b) - weightOf(a)) / 1000;
}

// The `wght` of a variable `face` at which its stem is as thick as
// ours at `a`. `loc` holds its other axes.
function matchWeight(a, face, loc, wght) {
  const axis = face.axes[wght];
  const target = stemOf(a);
  const steps = face.grid[wght].map((value) => [
    value, stemOf(place(face, { ...loc, wght: value }))]);
  if (!target || steps.some(([, stem]) => !stem)) {
    return clamp(weightOf(a), axis.min, axis.max);
  }

  // Stems grow with the weight: find the two grid values around ours.
  for (let i = 0; i + 1 < steps.length; i++) {
    const [v0, s0] = steps[i];
    const [v1, s1] = steps[i + 1];
    if (target >= s0 && target <= s1 && s1 > s0) {
      return round(v0 + (v1 - v0) * (target - s0) / (s1 - s0));
    }
  }
  return target < steps[0][1] ? axis.min : axis.max;
}

// By how much the reference is scaled so that both agree in the height
// of `state.match`. Sizes in CSS are per em, so "same em" is 1.
function scaleOf(a, b) {
  const column = { cap: CAP, x: XH }[state.match];
  if (column != null && b) {
    const [ha, hb] = [a.m[column] / a.face.upem, b.m[column] / b.face.upem];
    if (ha > 0 && hb > 0) return { k: ha / hb, by: state.match };
  }
  return { k: 1, by: "em" };
}

// A comparison: ours `a`, the reference `b` (or null), the scale `k`
// of `b` and what it was matched `by`.
function resolve(over) {
  const a = oursAt(over);
  const b = refAt(a);
  return { a, b, ...scaleOf(a, b) };
}

// The comparison the page shows now; `apply` keeps it.
let R = null;

// A length of the reference in our units, as it stands on the page.
const toOurs = (r, value) => value / r.b.face.upem * r.k * r.a.face.upem;

// A static face by its name: its weight class may say anything.
const faceLabel = (face) => face.sub || String(face.weight);

// "Bold" or "wght 640".
function weightLabel(side) {
  const onAxis = isVariable(side.face) && side.loc.wght != null;
  return onAxis ? `wght ${side.loc.wght}` : faceLabel(side.face);
}

// "wght 400 opsz 14", "" for a static face.
const locationLabel = (loc) => Object.entries(loc)
  .sort(([a], [b]) => (b === "wght") - (a === "wght"))
  .map(([tag, value]) => `${tag} ${+(+value).toFixed(1)}`).join(" ");

// Where a side stands, in full: "Bold", "wght 400 opsz 14".
const sideLabel = (side) => (isVariable(side.face)
  ? locationLabel(side.loc) : weightLabel(side));

// ---------------------------------------------------------------------------
// Applying the state

function installFonts() {
  const face = (family, file) => `@font-face { font-family: "${family}"; `
    + `src: url("${file}"); font-weight: 1 1000; font-style: normal; `
    + "font-display: block; }";
  const rules = [face(D.missing.family, D.missing.file)];
  for (const family of D.families) {
    for (const faces of Object.values(family.styles)) {
      rules.push(...faces.map((f) => face("cmp-" + f.id, f.file)));
    }
  }
  document.head.append(h("style", null, rules.join("\n")));
  root.style.setProperty("--ff-missing", `"${D.missing.family}"`);
}

// Point the pairs under `el` at a resolved comparison.
function point(el, r) {
  for (const [name, side] of [["ours", r.a], ["ref", r.b]]) {
    if (!side) continue;
    const family = `"cmp-${side.face.id}"`;
    el.style.setProperty(`--ff-${name}`, family);
    el.style.setProperty(`--fvs-${name}`, variationCss(side.loc));

    // A browser may leave the font of a hidden layer unloaded, and
    // lay the pair out by the wrong line metrics: a flip would jump.
    document.fonts.load(`1em ${family}`).catch(() => refuse(side.face));
  }
  el.style.setProperty("--k", r.k);
}

// Faces the browser would not load: it checks a font more strictly
// than the tools that measured it. Their text shows as missing glyphs.
const refused = new Set();

function refuse(face) {
  if (refused.has(face)) return;
  refused.add(face);
  syncCaption();
}

// Push the state into CSS and into what the page says. Cheap: call it
// after any change that keeps the tab's DOM.
function apply() {
  R = resolve();
  point(root, R);
  root.style.setProperty("--ffs-ours", featureCss(state.feats));
  root.style.setProperty("--ffs-ref", featureCss(state.rfeats));
  root.style.setProperty("--size", state.size + "px");
  root.style.setProperty("--pin", state.pin);
  root.dataset.flip = state.flip;
  root.dataset.view = state.view;
  root.dataset.tab = state.tab;
  root.toggleAttribute("data-noref", !R.b);
  if (state.theme) root.dataset.theme = state.theme;
  else delete root.dataset.theme;
  main.className = `v-${state.view}`;

  syncBar();
  syncRefs();
  syncCaption();
  TAB[state.tab].refresh();
  layFlows();
  writeHash();
}

// Build the tab anew, then apply: after a change of tab, reference or
// style.
function render() {
  R = resolve();
  caption = h("p", { class: "caption" });
  fill(main, !R.b && h("p", { class: "banner" },
    `${refFamily().name} has no ${styleName()}: ours is shown alone.`),
    caption, TAB[state.tab].render());
  apply();
}

// What is compared, in the colours it is shown in: above every tab, so
// that a screenshot says what it shows.
let caption = null;

function syncCaption() {
  const matched = { cap: "cap heights", x: "x-heights" }[R.by];
  fill(caption,
    h("span", { class: "ink ours" }, h("b", null, OURS.name),
      ` ${sideLabel(R.a)}`),
    R.b && h("span", { class: "ink ref" }, h("b", null, refFamily().name),
      ` ${sideLabel(R.b)}`),
    R.b && h("span", { class: "dim" }, matched
      ? `${matched} matched: the reference at ${(R.k * 100).toFixed(1)}% `
        + "of our size" : "same em: nothing scaled",
    state.link ? ", weights linked by stem" : ""),
    [R.a, R.b].filter((side) => side && refused.has(side.face)).map(
      (side) => h("span", { class: "bad" }, `This browser refuses `
        + `${side.face.source}: all of it shows as missing glyphs.`)));
}

// Where the reader was on a tab he may come back to: tab -> scrollY.
const scrolled = {};

function setTab(id) {
  scrolled[state.tab] = window.scrollY;
  state.tab = id;
  render();
  window.scrollTo(0, scrolled[id] || 0);
}

async function setRef(id) {
  state.ref = id;
  state.rface = "";
  state.rax = {};
  state.rfeats = {};
  await need(refFamily());
  renderBar();
  render();
  showCurrentRef();
}

// On a narrow screen the rail is a strip: bring the reference shown
// into it.
function showCurrentRef() {
  rail.querySelector('[aria-current="true"]')?.scrollIntoView({
    block: "nearest", inline: "nearest" });
}

function setStyle(id) {
  state.style = id;
  state.rface = "";
  renderBar();
  render();
}

function stepRef(by) {
  const index = REFS.indexOf(refFamily());
  const next = REFS[(index + by + REFS.length) % REFS.length];
  setRef(slug(next.name));
}

// Move our weight to the next named one, up or down.
function stepWeight(by) {
  const faces = facesOf(OURS);
  if (!isVariable(faces[0])) {
    const index = clamp(faces.indexOf(R.a.face) + by, 0, faces.length - 1);
    state.face = faces[index].id;
    return apply();
  }
  const wght = faces[0].axes.findIndex((axis) => axis.tag === "wght");
  const stops = wght < 0 ? [] : faces[0].bulk[wght];
  const now = R.a.loc.wght;
  const next = by > 0 ? stops.find((v) => v > now)
    : [...stops].reverse().find((v) => v < now);
  if (next != null) state.axes.wght = next;
  return apply();
}

// Link the reference's weight to ours, or let go of it. Let go, it
// stays where the link had put it.
function toggleLink() {
  state.link = !state.link;
  if (!state.link && R.b) {
    state.rface = R.b.face.id;
    if (R.b.loc.wght != null) state.rax.wght = R.b.loc.wght;
  }
  apply();
}

function cycle(key, options, by = 1) {
  const index = options.findIndex(([id]) => id === state[key]);
  state[key] = options[(index + by + options.length) % options.length][0];
  apply();
}

function flip() {
  state.flip = state.flip === "ours" ? "ref" : "ours";
  apply();
}

function toggleFeature(feats, feat) {
  const on = feats[feat.tag] ?? (feat.default ? 1 : 0);
  if (!on === feat.default) delete feats[feat.tag];
  else feats[feat.tag] = on ? 0 : 1;
  apply();
}

// ---------------------------------------------------------------------------
// The bar: every control, always in reach

let bar = {};

// A slider with its name and value: `{el, input, output}`. A double
// click on it runs `reset`.
function knob(name, title, props, oninput, reset) {
  const input = h("input", { type: "range", "aria-label": title, ...props,
    oninput: (e) => oninput(+e.target.value) });
  const output = h("output");
  const el = h("label", {
    class: "knob", title: reset ? `${title} · double click: its default`
      : title,
    ondblclick: reset && (() => {
      reset();
      apply();
    }),
  }, h("span", { class: "knob-name" }, name), input, output);
  return { el, input, output };
}

const axisProps = (axis) => ({
  min: axis.min, max: axis.max, step: axis.max - axis.min > 50 ? 1 : 0.1,
});

// The axes of `face` a reader can move, as the bar lists them: weight
// first, then in the order of `first`, so that the reference's row
// stands under ours axis by axis.
function barAxes(face, first = []) {
  const rank = (axis) => (axis.tag === "wght" ? -1
    : (first.indexOf(axis.tag) + 1 || first.length + 1));
  return face.axes.filter((axis) => axis.max > axis.min)
    .sort((a, b) => rank(a) - rank(b));
}

// A static family's weights as a menu.
function faceMenu(faces, label, pick) {
  return h("select", { class: "menu", "aria-label": label,
    onchange: (e) => pick(e.target.value) },
  faces.map((f) => h("option", { value: f.id }, faceLabel(f))));
}

function renderBar() {
  const el = document.getElementById("bar");
  const ours = facesOf(OURS);
  const refs = facesOf(refFamily());
  bar = { axes: {}, raxes: {} };

  bar.tab = segment("Show", TABS.map(([id, text, key]) => [
    id, text, `${text} (${key})`]), setTab);
  bar.view = segment("View", VIEWS.map(([id, text], i) => [
    id, text, `${text} (${i + 1})`]), (id) => {
    state.view = id;
    apply();
  });
  bar.style = D.styles.length > 1 && segment(
    "Style", D.styles.map((s) => [s.id, s.name, `${s.name} (I)`]), setStyle);
  bar.flip = h("button", {
    type: "button", class: "flipper", title: "Flip to the other font (F)",
    onclick: flip,
  });
  bar.blink = h("input", { type: "checkbox", onchange: (e) => {
    state.blink = e.target.checked;
  } });
  bar.marks = h("button", { type: "button", class: "btn",
    title: "Your marks as text, to copy (C copies at once)",
    onclick: openMarks });

  // Ours: a slider per axis; or the static weights.
  const oursRow = [h("span", { class: "tag ours" }, "ours")];
  const ourAxes = isVariable(ours[0]) ? barAxes(ours[0]) : [];
  for (const axis of ourAxes) {
    bar.axes[axis.tag] = knob(axis.tag, axis.name, axisProps(axis), (v) => {
      state.axes[axis.tag] = v;
      apply();
    }, () => delete state.axes[axis.tag]);
    oursRow.push(bar.axes[axis.tag].el);
  }
  if (!isVariable(ours[0])) {
    bar.face = faceMenu(ours, "Our weight", (id) => {
      state.face = id;
      apply();
    });
    oursRow.push(bar.face);
  }

  // The reference, a mirror of ours: every axis it has, under ours of
  // the same name. Its weight is set by hand or linked to ours.
  const refRow = [h("span", { class: "tag ref" }, "ref")];
  const refAxes = refs.length && isVariable(refs[0])
    ? barAxes(refs[0], ourAxes.map((axis) => axis.tag)) : [];
  for (const axis of refAxes) {
    const isWeight = axis.tag === "wght";
    bar.raxes[axis.tag] = knob(axis.tag, isWeight
      ? "Weight of the reference; moving it unlinks" : axis.name,
    axisProps(axis), (v) => {
      state.rax[axis.tag] = v;
      if (isWeight) state.link = false;
      apply();
    }, () => delete state.rax[axis.tag]);
    refRow.push(bar.raxes[axis.tag].el);
  }
  if (refs.length && !isVariable(refs[0])) {
    bar.rface = faceMenu(refs, "Weight of the reference; picking unlinks",
      (id) => {
        state.rface = id;
        state.link = false;
        apply();
      });
    refRow.push(bar.rface);
  }
  bar.link = h("button", {
    type: "button", class: "btn toggle",
    title: "Linked: the reference follows our weight to the one whose "
      + "stems are as thick as ours (U)",
    onclick: toggleLink,
  }, "linked");
  refRow.push(refs.length ? bar.link
    : h("span", { class: "dim" }, `no ${styleName()}`));

  bar.size = knob("size", "Size of the large samples", {
    min: 12, max: 240, step: 1 }, (v) => {
    state.size = v;
    apply();
  });
  bar.match = h("button", { type: "button", class: "btn",
    title: "What the two fonts agree in; the reference is scaled (M)",
    onclick: () => cycle("match", MATCHES) });
  bar.pin = h("button", { type: "button", class: "btn",
    title: "Where a single glyph of each font meets the other's (P)",
    onclick: () => cycle("pin", PINS) });
  bar.featButton = h("button", {
    type: "button", class: "btn", "aria-expanded": "false",
    title: "OpenType features of each font",
    onclick: () => {
      bar.feats.hidden = !bar.feats.hidden;
      bar.featButton.setAttribute("aria-expanded", String(!bar.feats.hidden));
      syncBar();
    },
  });
  bar.feats = h("div", { class: "feat-panel", hidden: true });
  bar.featsKey = "";

  // The reader's own text for every sample the page sets. Empty, each
  // tab shows its own, which the placeholder names: see `sampleText`.
  bar.text = h("input", {
    type: "search", class: "field", value: state.text, spellcheck: "false",
    "aria-label": "Your sample text", title: "Your text for the samples of "
      + "every tab; empty: the page's own (E)",
    oninput: (e) => {
      state.text = e.target.value;
      apply();
    },
  });
  bar.textRow = h("div", { class: "knob-row text" },
    h("label", { class: "text-field", title: bar.text.title },
      h("span", { class: "knob-name" }, "text"), bar.text),
    bar.featButton);

  const more = h("button", {
    type: "button", class: "btn more", "aria-expanded": "false",
    onclick: () => more.setAttribute("aria-expanded", String(
      el.classList.toggle("open"))),
  }, "controls");

  fill(el,
    h("div", { class: "bar-main" },
      bar.tab, bar.view,
      h("span", { class: "flip-box" }, bar.flip,
        h("label", { class: "check" }, bar.blink, "blink")),
      bar.style, more,
      h("span", { class: "bar-end" }, bar.marks,
        h("button", { type: "button", class: "btn", title: "Keys (?)",
          onclick: openKeys }, "?"),
        h("button", {
          type: "button", class: "btn", title: "Light or dark",
          onclick: () => {
            const dark = state.theme ? state.theme === "dark"
              : matchMedia("(prefers-color-scheme: dark)").matches;
            state.theme = dark ? "light" : "dark";
            apply();
          },
        }, "\u25d0"))),
    h("div", { class: "bar-knobs" },
      h("div", { class: "knob-row ours" }, oursRow),
      h("div", { class: "knob-row shared" }, bar.size.el, bar.match,
        bar.pin),
      h("div", { class: "knob-row ref" }, refRow),
      bar.textRow),
    bar.feats);
}

// The panel of the OpenType features of each font.
function renderFeatures() {
  const chips = (side, face, feats) => face.features.map((feat) => h(
    "button", {
      type: "button", class: "chip", title: feat.name || feat.tag,
      "data-side": side, "data-tag": feat.tag,
      onclick: () => toggleFeature(feats, feat),
    }, h("b", null, feat.tag), feat.name && h("span", null, feat.name)));

  fill(bar.feats,
    h("p", { class: "feat-head" }, h("span", { class: "tag ours" }, "ours")),
    chips("ours", R.a.face, state.feats),
    R.b && h("p", { class: "feat-head" },
      h("span", { class: "tag ref" }, "ref")),
    R.b && chips("ref", R.b.face, state.rfeats),
    h("button", { type: "button", class: "chip reset", onclick: () => {
      state.feats = {};
      state.rfeats = {};
      apply();
    } }, "reset"));
}

function setKnob({ input, output }, value, text) {
  input.value = value;
  output.textContent = text ?? +(+value).toFixed(1);
}

// Make the controls show the state.
function syncBar() {
  press(bar.tab, state.tab);
  press(bar.view, state.view);
  if (bar.style) press(bar.style, state.style);
  bar.flip.textContent = state.flip;
  bar.flip.dataset.side = state.flip;
  bar.blink.checked = state.blink;

  for (const [tag, k] of Object.entries(bar.axes)) setKnob(k, R.a.loc[tag]);
  for (const [tag, k] of Object.entries(bar.raxes)) setKnob(k, R.b.loc[tag]);
  if (bar.face) bar.face.value = R.a.face.id;
  if (bar.rface && R.b) bar.rface.value = R.b.face.id;
  bar.link.setAttribute("aria-pressed", String(state.link));
  bar.link.textContent = state.link ? "linked" : "unlinked";
  setKnob(bar.size, state.size);
  bar.size.el.classList.toggle(
    "idle", state.tab === "glyph" || state.tab === "glyphs");

  const label = (options, id) => options.find(([o]) => o === id)[1];
  bar.match.textContent = `match: ${label(MATCHES, R.by)}`;
  bar.match.classList.toggle("fallback", R.by !== state.match);
  bar.pin.textContent = `pin: ${label(PINS, state.pin)}`;
  bar.marks.textContent = `marks · ${markCount()}`;

  // Not while he types: setting a field's value moves his cursor.
  if (bar.text.value !== state.text) bar.text.value = state.text;
  bar.text.placeholder = textHint();
  bar.text.parentNode.classList.toggle("idle", state.tab === "glyphs");

  const changed = Object.keys(state.feats).length
    + Object.keys(state.rfeats).length;
  bar.featButton.textContent = changed ? `features · ${changed}`
    : "features";
  if (bar.feats.hidden) return;

  const key = `${R.a.face.id} ${R.b ? R.b.face.id : ""}`;
  if (bar.featsKey !== key) renderFeatures();
  bar.featsKey = key;
  for (const chip of bar.feats.querySelectorAll("[data-tag]")) {
    const ours = chip.dataset.side === "ours";
    const face = ours ? R.a.face : R.b.face;
    const feats = ours ? state.feats : state.rfeats;
    const feat = face.features.find((f) => f.tag === chip.dataset.tag);
    const on = feats[feat.tag] ?? (feat.default ? 1 : 0);
    chip.setAttribute("aria-pressed", String(!!on));
    chip.classList.toggle("changed", feat.tag in feats);
  }
}

// ---------------------------------------------------------------------------
// The rail: the references, one click each

const rail = document.getElementById("refs");

// What a family is made of: its axes, or how many weights.
function summary(family) {
  const faces = facesOf(family);
  if (!faces.length) return `no ${styleName()}`;
  if (!isVariable(faces[0])) {
    return faces.length > 1 ? `${faces.length} weights` : faces[0].sub;
  }
  return faces[0].axes.map((a) => `${a.tag} ${a.min}–${a.max}`)
    .join(", ");
}

function renderRefs() {
  fill(rail,
    h("p", { class: "rail-ours" }, h("span", { class: "tag ours" }, "ours"),
      h("b", null, OURS.name), h("small", null, D.version)),
    h("p", { class: "rail-head" }, "against",
      h("span", { class: "key" }, "["), h("span", { class: "key" }, "]")),
    h("div", { class: "rail-list" }, REFS.map((family) => h("button", {
      type: "button", class: "entry", "data-id": slug(family.name),
      onclick: () => setRef(slug(family.name)),
    }, h("b", null, family.name), h("small")))));
}

function syncRefs() {
  const onGlyph = state.tab === "glyph";
  REFS.forEach((family, i) => {
    const el = rail.querySelectorAll(".entry")[i];
    const current = family === refFamily();
    const side = refAt(R.a, family);
    el.setAttribute("aria-current", String(current));
    el.lastChild.textContent = current && side
      ? `${weightLabel(side)} · ${side.face.source}` : summary(family);

    // What the reader may want to know before he clicks.
    const known = side && factsOf(side.face);
    el.classList.toggle("lacks", onGlyph && !!known && !has(side, state.cp));
    el.dataset.mark = (onGlyph && marks[markKey(family, state.cp)]?.v) || "";
  });
}

// ---------------------------------------------------------------------------
// Pairs: one sample in both fonts

function pair(text, cls, lang) {
  return h("div", { class: `pair ${cls || ""}`, lang },
    SIDES.map((side) => h("div", { class: `layer ${side}` }, text)));
}

// Text that wraps. Two fonts set a line to different widths, and laid
// over each other the letters would drift apart until nothing can be
// compared. So where the layers are stacked, each word is its own
// pair and both fonts start it at the same place. Side by side, each
// font sets the whole text in its own column.
function flow(text, cls, lang) {
  const el = h("div", { class: `flow ${cls || ""}`, lang });
  el.dataset.text = text;
  layFlow(el);
  return el;
}

function layFlow(el) {
  const text = el.dataset.text;
  el.dataset.laid = state.view === "side" ? "columns" : "words";
  fill(el, state.view === "side" ? pair(text, "wide")
    : text.split(" ").flatMap((word) => pieces(word + " "))
      .map((piece) => pair(piece, "word")));
}

// A word as it is, an alphabet in pieces: over a long run the two
// fonts drift apart like over a line.
function pieces(word) {
  const chars = [...word];
  if (chars.length <= LONG_WORD) return [word];
  const out = [];
  for (let i = 0; i < chars.length; i += PIECE) {
    out.push(chars.slice(i, i + PIECE).join(""));
  }
  return out;
}

// Make a flow show `text`, if it does not yet.
function setFlow(el, text) {
  if (el.dataset.text === text) return;
  el.dataset.text = text;
  layFlow(el);
}

// A flow of the sample text: the one the reader can type over. A click
// on it takes him to where.
function sampleFlow(cls) {
  const el = flow(sampleText(), `${cls} own`);
  el.title = "Type your own text: the text field above (E)";
  el.addEventListener("click", focusText);
  return el;
}

// The text of the samples the reader may replace: his own, or else
// what the tab shows by itself.
function sampleText(own = state.text) {
  return own || (state.tab === "glyph" ? neighbours(state.cp) : D.texts.hero);
}

// What the text field says while it is empty: the text shown now.
function textHint() {
  if (state.tab === "kerning") return "type words to set before the pairs";
  if (state.tab === "glyphs") return "your text for the other tabs";
  return `${sampleText("")} · type your own`;
}

function focusText() {
  bar.text.focus();
  bar.text.select();
}

// Lay the flows again after a change between stacked and side by side.
function layFlows() {
  const laid = state.view === "side" ? "columns" : "words";
  for (const el of main.querySelectorAll(".flow")) {
    if (el.dataset.laid !== laid) layFlow(el);
  }
}

// ---------------------------------------------------------------------------
// Tab: one glyph, large

let glyph = {};

// The character set the reader steps through with the arrows: what the
// All glyphs tab lists now.
let walk = [];

function renderGlyph() {
  glyph = {
    stage: h("div", { class: "stage" }),
    who: h("div", { class: "who" }),
    context: sampleFlow("context"),
    numbers: h("div", { class: "numbers" }),
    verdict: h("div", { class: "verdict" }),
  };
  const field = h("input", {
    type: "search", class: "field", spellcheck: "false",
    placeholder: "go to: ї, U+0457, ogonek …",
    "aria-label": "Go to a character", onchange: (e) => {
      const found = universe().find((cp) => matches(cp, e.target.value.trim()));
      if (found == null) return toast("no such character in either font");
      e.target.value = "";
      e.target.blur();
      return setChar(found);
    },
  });
  walk = filtered();

  return h("section", { class: "glyph-tab" },
    glyph.stage,
    h("aside", { class: "panel" }, glyph.who, field, glyph.verdict,
      glyph.numbers),
    glyph.context,
    h("p", { class: "legend" },
      h("span", { class: "key" }, "←"), h("span", { class: "key" },
        "→"), "glyph",
      h("span", { class: "key" }, "["), h("span", { class: "key" }, "]"),
      "reference",
      h("span", { class: "key" }, ","), h("span", { class: "key" }, "."),
      "weight",
      h("span", { class: "key" }, "M"), "match",
      h("span", { class: "key" }, "P"), "pin",
      h("span", { class: "key" }, "E"), "text",
      h("span", { class: "key" }, "?"), "all keys"));
}

function setChar(cp) {
  state.cp = cp;
  if (state.tab !== "glyph") return setTab("glyph");
  return apply();
}

function stepChar(by) {
  if (!walk.length) return;
  const index = walk.indexOf(state.cp);
  const next = index < 0 ? 0 : (index + by + walk.length) % walk.length;
  setChar(walk[next]);
}

// The glyph of one side with a tick at each end of its advance.
function bigLayer(side, text) {
  return h("div", { class: `layer ${side}` },
    h("i", { class: "tick" }), text, h("i", { class: "tick" }));
}

// The metric lines of both fonts, as `[y, class, label]` with `y` in
// em of ours above the baseline. Where both agree, one line is drawn.
function metricLines(r) {
  const lines = [[0, "both", "baseline"]];
  const add = (y, cls, name) => {
    const same = lines.find((line) => [cls, "both"].includes(line[1])
      && Math.abs(line[0] - y) < 0.002 && line[0] !== 0);
    if (same) same[2] = `${name} = ${same[2]}`;
    else lines.push([y, cls, `${name} ${round(y * r.a.face.upem)}`]);
  };

  for (const [column, name] of [[CAP, "cap"], [ASC, "asc"], [XH, "x"],
    [DESC, "desc"]]) {
    const ya = r.a.m[column] == null ? null : r.a.m[column] / r.a.face.upem;
    const yb = !r.b || r.b.m[column] == null ? null
      : r.b.m[column] / r.b.face.upem * r.k;
    if (ya != null && yb != null && Math.abs(ya - yb) < 0.002) {
      add(ya, "both", name);
      continue;
    }
    if (ya != null) add(ya, "ours", name);
    if (yb != null) add(yb, "ref", name);
  }
  return lines;
}

function refreshGlyph() {
  const cp = state.cp;
  const text = sampleOf(cp);
  const [inA, inB] = [has(R.a, cp), has(R.b, cp)];

  // The stage. A side that lacks the character draws nothing: no box
  // of a fallback font, and a note that says so.
  fill(glyph.stage,
    h("div", { class: "pair big" },
      inA && bigLayer("ours", text),
      inB && bigLayer("ref", text),
      h("div", { class: "rule" }, metricLines(R).map(([y, cls, label]) => h(
        "i", { class: cls, style: `--y: ${y}`, "data-label": label })))),
    !inA && h("p", { class: "absent ours" },
      `${OURS.name} has no ${hex(cp)}`),
    R.b && !inB && h("p", { class: "absent ref" },
      `${refFamily().name} ${R.b.face.sub} has no ${hex(cp)}`));
  glyph.stage.classList.toggle("lacking", !inA || (!!R.b && !inB));

  const at = walk.indexOf(cp);
  fill(glyph.who,
    h("button", { type: "button", class: "btn", title: "Previous (←)",
      onclick: () => stepChar(-1) }, "←"),
    h("div", { class: "who-name" },
      h("b", null, `${text.trim() || text} ${hex(cp)}`),
      h("small", null, nameOf(cp).toLowerCase() || sectionOf(cp)),
      at >= 0 && h("small", { class: "dim" },
        `${at + 1} of ${fmt(walk.length)}`)),
    h("button", { type: "button", class: "btn", title: "Next (→)",
      onclick: () => stepChar(1) }, "→"));

  setFlow(glyph.context, sampleText());

  renderVerdict();
  fill(glyph.numbers, numbersTable(cp), factsTable());
}

// The glyph between straight and round neighbours of its script: what
// the Glyph tab sets under it until the reader types a text.
function neighbours(cp) {
  const g = sampleOf(cp);
  const flank = FLANKS[sectionOf(cp)] || FLANKS.Latin;
  return flank.map(([s, o]) => [s, s, g, s, o, g, o, o].join("")).join(" ");
}

// Straight and round letters to set a glyph between, by section:
// capital, then lowercase.
const FLANKS = {
  Latin: [["H", "O"], ["n", "o"]],
  Cyrillic: [["Н", "О"], ["н", "о"]],
  Greek: [["Η", "Ο"], ["η", "ο"]],
  Figures: [["H", "O"], ["0", "1"]],
};

// Advance and ink of one character on a side, from the nearest grid
// point; null where the side has no such character.
function boxOf(side, cp) {
  if (!has(side, cp)) return null;
  const data = factsOf(side.face);
  const at = data.index.get(cp) * 5;
  const row = data.boxes[nearestPoint(side.face, side.loc).row];
  const [adv, x0, y0, x1, y1] = row.slice(at, at + 5);
  return x0 === x1 && y0 === y1 ? { adv }
    : { adv, left: x0, right: adv - x1, top: y1, bottom: y0 };
}

// A table of numbers: ours, the reference in our units.
function pairTable(rows) {
  const cell = (value, cls) => h("td", { class: cls },
    value == null ? "–" : fmt(round(value)));
  return h("table", null,
    h("thead", null, h("tr", null, h("th"),
      h("th", { class: "ink ours" }, "ours"),
      h("th", { class: "ink ref" }, "ref"))),
    h("tbody", null, rows.map(([label, a, b]) => h("tr", null,
      h("th", null, label), cell(a, "ink ours"), cell(b, "ink ref")))));
}

function numbersTable(cp) {
  const a = boxOf(R.a, cp) || {};
  const b = boxOf(R.b, cp) || {};
  const rows = ["advance", "left", "right", "top", "bottom"].map((label) => {
    const key = label === "advance" ? "adv" : label;
    return [label, a[key], b[key] == null ? null : toOurs(R, b[key])];
  });
  return pairTable(rows);
}

// What the fonts measure where they stand, and how they were matched.
function factsTable() {
  const ref = (column) => (R.b && R.b.m[column] != null
    ? toOurs(R, R.b.m[column]) : null);
  return [
    pairTable([["cap height", R.a.m[CAP], ref(CAP)],
      ["x-height", R.a.m[XH], ref(XH)], ["H stem", R.a.m[STEM], ref(STEM)]]),
    h("p", { class: "fine" }, "In our units; the reference as it is "
      + "scaled here. ", R.b && `Its file: ${R.b.face.source}. `,
    nearestNote("Glyph numbers")),
  ];
}

// Glyph and kerning numbers come from a grid point: say which, when a
// side stands off it.
function nearestNote(what) {
  const spot = (side, whose) => {
    const { point, exact } = nearestPoint(side.face, side.loc);
    return exact ? "" : `${whose} at ${locationLabel(point)}`;
  };
  const off = [spot(R.a, "ours"), R.b ? spot(R.b, "the reference's") : ""]
    .filter(Boolean);
  return off.length ? `${what}: ${off.join(", ")}, the nearest measured.`
    : "";
}

// ---------------------------------------------------------------------------
// Marks: what the reader decided, kept in this browser

const STORE = "swinter-compare:" + location.pathname;
let marks = {};   // key -> {v, note, cp, ref, style, at}
let notes = "";   // anything else he wants to say
let marksSaved = 0;  // times they changed: what shows marks may be stale

function loadMarks() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORE)) || {};
    marks = saved.marks || {};
    notes = saved.notes || "";
  } catch {
    marks = {};
  }
}

function saveMarks() {
  marksSaved++;
  try {
    localStorage.setItem(STORE, JSON.stringify({ marks, notes }));
  } catch {
    toast("this browser keeps no marks: copy them before you leave");
  }
}

const markKey = (family, cp) => `${family.name}|${state.style}|${cp}`;
const markCount = () => Object.keys(marks).length;

// The mark of the glyph shown against the reference shown, as it
// would be made now: what was compared goes into the record.
function markNow(verdict, old) {
  return {
    note: "", ...old, v: verdict, cp: state.cp, ref: refFamily().name,
    style: state.style, at: `ours ${sideLabel(R.a)}`
      + (R.b ? `, ref ${sideLabel(R.b)}, ${R.by} matched` : ""),
  };
}

// Set, change or (same verdict again) drop the mark of the glyph shown.
function mark(verdict) {
  const key = markKey(refFamily(), state.cp);
  const old = marks[key];
  if (old && old.v === verdict) delete marks[key];
  else marks[key] = markNow(verdict, old);
  saveMarks();
  apply();
}

// Keep what the reader writes about the glyph. A note needs no
// verdict: alone, it is a mark of its own kind.
function writeNote(text) {
  const key = markKey(refFamily(), state.cp);
  const old = marks[key];
  if (old) old.note = text;
  else if (text) marks[key] = { ...markNow("note"), note: text };
  if (old && old.v === "note" && !text) delete marks[key];
  saveMarks();

  // Not `apply`: it would build the field anew under the typing hand.
  glyph.copy.textContent = copyLabel();
  syncBar();
  syncRefs();
}

const copyLabel = () => `copy ${plural(markCount(), "mark")}`;

function renderVerdict() {
  const now = marks[markKey(refFamily(), state.cp)];
  const note = h("input", {
    type: "text", class: "field note", value: now ? now.note : "",
    placeholder: "a note: why, what to keep (N)", spellcheck: "false",
    "aria-label": "Note", oninput: (e) => writeNote(e.target.value),
  });
  fill(glyph.verdict,
    h("div", { class: "verdicts" }, VERDICTS.map(([id, text, hotkey]) => h(
      "button", {
        type: "button", class: `btn verdict-${id}`,
        title: `${text} (${hotkey})`,
        "aria-pressed": String(!!now && now.v === id),
        onclick: () => mark(id),
      }, id === "ref" ? `prefer ${refFamily().name}` : text))),
    note,
    glyph.copy = h("button", { type: "button", class: "btn copy",
      onclick: copyMarks }, copyLabel()));
}

// The marks as plain text, to paste into a chat.
function marksText() {
  const said = { ours: "prefer ours", again: "look again", note: "note" };
  const lines = Object.values(marks)
    .sort((a, b) => a.cp - b.cp || a.ref.localeCompare(b.ref))
    .map((m) => {
      const verdict = m.v === "ref" ? `prefer ${m.ref}`
        : `${said[m.v]} (against ${m.ref})`;
      const char = String.fromCodePoint(m.cp);
      return `- ${char} ${hex(m.cp)}${m.style === "italic" ? " italic" : ""}`
        + `: ${verdict}${m.note ? `. ${m.note}` : ""} [${m.at}]`;
    });
  return [
    `${plural(lines.length, "mark")} on ${OURS.name} ${D.version}:`,
    ...lines,
    ...(notes.trim() ? ["", notes.trim()] : []),
  ].join("\n");
}

async function copyMarks() {
  const text = marksText();
  try {
    await navigator.clipboard.writeText(text);
    toast(`${plural(markCount(), "mark")} copied`);
  } catch {
    // No clipboard here (an insecure origin): show the text to select.
    openMarks();
    document.querySelector("#marks textarea").select();
  }
}

const marksDialog = document.getElementById("marks");

function openMarks() {
  const out = h("textarea", { readonly: true, spellcheck: "false",
    "aria-label": "Your marks as text" });
  const more = h("textarea", {
    spellcheck: "false", placeholder: "anything else to say …",
    "aria-label": "A note that goes with the marks", oninput: (e) => {
      notes = e.target.value;
      saveMarks();
      out.value = marksText();
    },
  });
  more.value = notes;
  out.value = marksText();
  out.rows = clamp(markCount() * 2 + 2, 6, 20);

  fill(marksDialog,
    h("header", null, h("b", null, `Marks · ${markCount()}`),
      h("button", { type: "button", class: "btn copy", onclick: copyMarks },
        "copy"),
      h("button", { type: "button", class: "btn", onclick: () => {
        if (!confirm("Drop every mark and the note?")) return;
        marks = {};
        notes = "";
        saveMarks();
        marksDialog.close();
        apply();
      } }, "clear"),
      h("button", { type: "button", class: "btn",
        onclick: () => marksDialog.close() }, "close")),
    h("div", { class: "marks-body" }, out, more,
      h("p", { class: "fine" }, "Marks are kept in this browser, for this "
        + "page. Mark a glyph on the Glyph tab; paste the text to an "
        + "agent.")));
  if (!marksDialog.open) marksDialog.showModal();
}

for (const dialog of document.querySelectorAll("dialog")) {
  dialog.addEventListener("click", (e) => {
    if (e.target === dialog) dialog.close();
  });
}

// ---------------------------------------------------------------------------
// Tab: all glyphs

let grid = {};

// Every character either side has, section by section as the families
// list them. Kept until a face changes: a slider calls this often.
function universe() {
  const faces = [R.a, R.b].filter(Boolean).map((side) => side.face);
  const key = faces.map((face) => face.id).join();
  if (universe.key === key) return universe.cps;

  const all = new Set(faces.flatMap((face) => factsOf(face).cps));
  const order = [OURS, refFamily()].flatMap(
    (family) => facts[family.id].sections.map((s) => s.name));
  const rank = new Map([...all].map(
    (cp) => [cp, order.indexOf(sectionOf(cp))]));
  universe.key = key;
  universe.cps = [...all].sort((a, b) => rank.get(a) - rank.get(b) || a - b);
  return universe.cps;
}

// True if `cp` answers the search `q`: the character itself, its code
// point, or every word in its name.
function matches(cp, q) {
  if (!q) return true;
  const chars = [...q];
  if (chars.length === 1) return cp === chars[0].codePointAt(0);

  const code = /^(?:u\+)?([0-9a-f]{4,6})$/i.exec(q);
  if (code && cp === parseInt(code[1], 16)) return true;
  const name = nameOf(cp).toLowerCase();
  if (q.toLowerCase().split(/\s+/).every((word) => name.includes(word))) {
    return true;
  }
  // Several characters typed or pasted: any of them.
  return !/^[\x20-\x7e]+$/.test(q) && chars.includes(String.fromCodePoint(cp));
}

// What of `universe` the filters of the All glyphs tab let through.
function filtered() {
  const only = {
    noref: (cp) => has(R.a, cp) && !has(R.b, cp),
    noours: (cp) => !has(R.a, cp),
    marked: (cp) => !!marks[markKey(refFamily(), cp)],
  }[state.only];
  return universe().filter((cp) => (!state.sec || sectionOf(cp) === state.sec)
    && (!only || only(cp)) && matches(cp, state.q));
}

function renderGlyphs() {
  grid = { body: h("div", { class: "charset" }), chips: h("div", {
    class: "filters" }), key: "" };
  grid.body.addEventListener("click", (e) => {
    const cell = e.target.closest(".cell");
    if (cell) setChar(+cell.dataset.cp);
  });
  return h("section", { class: "glyphs-tab" },
    h("input", {
      type: "search", class: "field", value: state.q, spellcheck: "false",
      placeholder: "search: ї, U+0457, ogonek, ґєії"
        + " …", "aria-label": "Search the character set",
      oninput: (e) => {
        state.q = e.target.value.trim();
        apply();
      },
    }),
    grid.chips, grid.body);
}

function refreshGlyphs() {
  const all = universe();
  const sections = [...new Set(all.map(sectionOf))];
  const count = (test) => all.filter(test).length;
  const chip = (key, id, text, n) => h("button", {
    type: "button", class: "chip",
    "aria-pressed": String(state[key] === id),
    onclick: () => {
      state[key] = state[key] === id ? "" : id;
      apply();
    },
  }, h("b", null, text), n != null && h("span", null, fmt(n)));

  fill(grid.chips,
    chip("sec", "", "All", all.length),
    sections.map((name) => chip("sec", name, name,
      count((cp) => sectionOf(cp) === name))),
    h("span", { class: "gap" }),
    R.b && chip("only", "noref", `not in ${refFamily().name}`,
      count((cp) => has(R.a, cp) && !has(R.b, cp))),
    R.b && chip("only", "noours", "not in ours",
      count((cp) => !has(R.a, cp))),
    chip("only", "marked", "marked",
      count((cp) => !!marks[markKey(refFamily(), cp)])));

  // The cells change with the faces and the filters, not the sliders.
  walk = filtered();
  const key = [R.a.face.id, R.b && R.b.face.id, state.sec, state.only,
    state.q, marksSaved].join();
  if (grid.key === key) return;
  grid.key = key;

  const bySection = new Map();
  for (const cp of walk) {
    const name = sectionOf(cp);
    if (!bySection.has(name)) bySection.set(name, []);
    bySection.get(name).push(cp);
  }
  grid.body.innerHTML = walk.length ? [...bySection].map(([name, cps]) => (
    `<div class="chars-section"><h3>${escape(name)}`
    + `<span>${fmt(cps.length)}</span></h3>`
    + `<div class="cells">${cps.map(cellHtml).join("")}</div></div>`
  )).join("") : '<p class="empty">Nothing matches.</p>';
}

// One cell of the grid, as HTML: 3,000 of them are built at once.
function cellHtml(cp) {
  const text = escape(sampleOf(cp));
  const [a, b] = [has(R.a, cp), has(R.b, cp)];
  const verdict = marks[markKey(refFamily(), cp)]?.v;
  const cls = ["cell", !a && "no-ours", R.b && !b && "no-ref",
    verdict && `mark-${verdict}`].filter(Boolean).join(" ");
  const layer = (side, on) => (on ? `<span class="layer ${side}">${text}`
    + "</span>" : "");
  return `<button type="button" class="${cls}" data-cp="${cp}" `
    + `title="${hex(cp)} ${escape(nameOf(cp))}"><span class="pair">`
    + `${layer("ours", a)}${layer("ref", b)}</span></button>`;
}

// ---------------------------------------------------------------------------
// Tab: text

let text = {};

function renderText() {
  const set = D.texts.sets.find((s) => s.id === state.set);
  const reading = (sample, lang) => D.texts.reading.map((px) => h(
    "div", { class: "row" }, h("span", { class: "px" }, px),
    h("div", { style: `font-size: ${px}px` }, flow(sample, "para", lang))));

  // His own text large and, once typed, at reading sizes; then the
  // page's samples, a set at a time.
  text = { set, hero: sampleFlow("hero"),
    own: h("div", { class: "own-reading" }, reading(state.text)),
    lacking: h("p", { class: "absent ref" }) };
  return h("section", { class: "text-tab" },
    text.hero, text.own,
    h("div", { class: "filters" },
      h("span", { class: "dim" }, "samples"),
      D.texts.sets.map((s) => h("button", {
        type: "button", class: "chip",
        "aria-pressed": String(s.id === set.id),
        onclick: () => {
          state.set = s.id;
          render();
        },
      }, h("b", null, s.label)))),
    text.lacking,
    set.lines.map((line) => h("div", { class: "reading" },
      flow(line, "sample", set.lang))),
    reading(set.paragraph, set.lang));
}

// What the reference cannot set shows as crossed boxes; say how much.
function refreshText() {
  setFlow(text.hero, sampleText());
  text.own.hidden = !state.text;
  for (const el of text.own.querySelectorAll(".flow")) {
    setFlow(el, state.text);
  }

  const chars = new Set([...text.set.lines.join(""), ...text.set.paragraph]
    .filter((c) => c.trim()).map((c) => c.codePointAt(0)));
  const lacking = [...chars].filter((cp) => R.b && !has(R.b, cp));
  text.lacking.hidden = !lacking.length;
  if (!lacking.length) return;
  text.lacking.textContent = `${refFamily().name} ${R.b.face.sub} lacks `
    + `${plural(lacking.length, "character")} of this text: `
    + lacking.slice(0, 24).map((cp) => String.fromCodePoint(cp)).join(" ");
}

// ---------------------------------------------------------------------------
// Tab: kerning

let kerning = {};

// What was measured for one pair on a side at its nearest grid point:
// `[kern, gap]`, "lig", or null.
function pairFacts(side, index) {
  const data = side && factsOf(side.face);
  return data ? data.pairs[nearestPoint(side.face, side.loc).row][index]
    : null;
}

function renderKerning() {
  kerning = { body: h("div"), note: h("span", { class: "dim" }) };
  return h("section", { class: "kerning-tab" },
    h("p", { class: "legend" },
      h("label", { class: "check" }, h("input", {
        type: "checkbox", checked: state.sort, onchange: (e) => {
          state.sort = e.target.checked;
          apply();
        },
      }), "largest difference first"),
      h("span", { class: "dim" }, "· kern: what the font moves the "
        + "pair by · gap: the least distance between their ink, "
        + "kerning included · in our units"),
      kerning.note),
    kerning.body);
}

function refreshKerning() {
  kerning.note.textContent = nearestNote("Numbers");
  const scaled = (value) => (value == null ? null : toOurs(R, value));
  let index = 0;
  const groups = D.pairs.map((group) => ({
    label: group.label,
    items: group.pairs.map((text) => {
      const [a, b] = [pairFacts(R.a, index), pairFacts(R.b, index)];
      index++;
      const gaps = [Array.isArray(a) ? a[1] : null,
        Array.isArray(b) ? scaled(b[1]) : null];
      const differ = gaps[0] != null && gaps[1] != null
        ? Math.abs(gaps[0] - gaps[1]) : -1;
      return { text, a, b: Array.isArray(b) ? b.map(scaled) : b, differ };
    }),
  }));
  const shown = state.sort ? [{
    label: "Largest difference in the gap first",
    items: groups.flatMap((g) => g.items).sort((x, y) => y.differ - x.differ),
  }] : groups;

  // His own words come first. They were not in the build, so they
  // have no numbers: `swinter compare --pairs` measures more pairs.
  const words = [...new Set(state.text.split(/\s+/).filter(Boolean))];
  if (words.length) {
    shown.unshift({ label: "Your text", own: true, items: words
      .slice(0, OWN_TILES).map((word) => ({ text: word, own: true })) });
  }

  const number = (fact, column, cls) => h("i", { class: `ink ${cls}` },
    fact == null ? "none" : !Array.isArray(fact) ? "ligature"
      : fact[column] == null ? "–"
        : column === 0 ? signed(round(fact[0])) : round(fact[1]));
  // Two lines under a pair: how each font kerns it, how far apart its
  // ink stands.
  const caption = (item) => (item.own ? [
    h("span", null, "not measured"),
    h("span", null, "numbers: --pairs at build"),
  ] : [
    h("span", null, "kern", number(item.a, 0, "ours"),
      number(item.b, 0, "ref")),
    h("span", null, "gap", number(item.a, 1, "ours"),
      number(item.b, 1, "ref")),
  ]);
  fill(kerning.body, shown.map((group) => h("div", { class: "reading" },
    h("h3", null, group.label),
    h("div", { class: `tiles${group.own ? " own" : ""}` },
      group.items.map((item) => h("div", { class: "tile" },
        pair(item.text), h("span", { class: "cap" }, caption(item))))))));
}

// ---------------------------------------------------------------------------
// Tab: the weights against each other

let weights = {};

// Our weights, each as what `oursAt` takes to go there.
function ourWeights() {
  const faces = facesOf(OURS);
  if (!isVariable(faces[0])) return faces.map((f) => ({ face: f.id }));
  const wght = faces[0].axes.findIndex((axis) => axis.tag === "wght");
  return wght < 0 ? [{}] : faces[0].bulk[wght].map((v) => ({ wght: v }));
}

function renderWeights() {
  weights = { rows: ourWeights().map((over) => {
    const label = h("button", { type: "button", class: "weight",
      title: "Set our weight to this one", onclick: () => {
        if (over.face) state.face = over.face;
        else if (over.wght != null) state.axes.wght = over.wght;
        apply();
      } });
    const sample = sampleFlow("sample");
    const el = h("div", { class: "row" }, label, sample);
    return { over, el, label, sample };
  }), legend: h("p", { class: "legend" }) };
  return h("section", { class: "weights-tab" }, weights.legend,
    weights.rows.map((row) => row.el));
}

function refreshWeights() {
  weights.legend.textContent = state.link
    ? "Each of our weights against the reference's weight with the same "
      + "stem thickness."
    : "Unlinked: each of our weights against the one reference weight "
      + "you picked.";
  for (const { over, el, label, sample } of weights.rows) {
    const r = resolve(over);
    point(el, r);
    setFlow(sample, sampleText());
    el.classList.toggle("current", r.a.face === R.a.face
      && weightOf(r.a) === weightOf(R.a));
    const stems = r.b && r.a.m[STEM] && r.b.m[STEM]
      ? `stem ${round(r.a.m[STEM])} / ${round(toOurs(r, r.b.m[STEM]))}` : "";
    fill(label, h("b", null, weightLabel(r.a).replace("wght ", "")),
      r.b && h("small", null, `\u2194 ${weightLabel(r.b)}`),
      stems && h("small", { class: "dim" }, stems));
  }
}

// ---------------------------------------------------------------------------
// Tabs

const TAB = {
  glyph: { render: renderGlyph, refresh: refreshGlyph },
  glyphs: { render: renderGlyphs, refresh: refreshGlyphs },
  text: { render: renderText, refresh: refreshText },
  kerning: { render: renderKerning, refresh: refreshKerning },
  weights: { render: renderWeights, refresh: refreshWeights },
};

// ---------------------------------------------------------------------------
// Keys

const KEYS = [
  ["G A T K W", "Glyph, All glyphs, Text, Kerning, Weights"],
  ["1 2 3 4", "side by side, overlay, flip, outline"],
  ["F  B", "flip to the other font; blink"],
  ["[  ]", "previous, next reference"],
  ["←  →", "previous, next glyph (Glyph tab)"],
  [",  .", "our weight down, up"],
  ["U", "link or unlink the reference's weight"],
  ["M  P", "match: cap height, x-height, em; pin: centre, origin, end"],
  ["I", "Roman, Italic"],
  ["O  R  L", "mark the glyph: prefer ours, prefer reference, look again"],
  ["N  C", "write a note to the mark; copy all marks"],
  ["E", "type your own sample text"],
  ["/", "search"],
];

const keysDialog = document.getElementById("keys");

function openKeys() {
  fill(keysDialog,
    h("header", null, h("b", null, "Keys"),
      h("button", { type: "button", class: "btn",
        onclick: () => keysDialog.close() }, "close")),
    h("table", null, KEYS.map(([keys, what]) => h("tr", null,
      h("th", null, keys.split(/\s+/).map((k) => h("span", { class: "key" },
        k))), h("td", null, what)))));
  if (!keysDialog.open) keysDialog.showModal();
}

const TAB_KEYS = Object.fromEntries(
  TABS.map(([id, , key]) => [key.toLowerCase(), id]));
const VIEW_KEYS = Object.fromEntries(VIEWS.map(([id], i) => [i + 1, id]));
const VERDICT_KEYS = Object.fromEntries(
  VERDICTS.map(([id, , key]) => [key.toLowerCase(), id]));

// What a key does, by key; each returns nothing.
const ACTIONS = {
  f: () => { state.view = "flip"; flip(); },
  b: () => { state.view = "flip"; state.blink = !state.blink; apply(); },
  "[": () => stepRef(-1),
  "]": () => stepRef(1),
  ",": () => stepWeight(-1),
  ".": () => stepWeight(1),
  u: toggleLink,
  m: () => cycle("match", MATCHES),
  p: () => cycle("pin", PINS),
  i: () => {
    if (D.styles.length < 2) return;
    setStyle(D.styles[(D.styles.findIndex(
      (s) => s.id === state.style) + 1) % D.styles.length].id);
  },
  c: copyMarks,
  e: focusText,
  "?": openKeys,
  "/": () => {
    if (state.tab !== "glyph" && state.tab !== "glyphs") setTab("glyphs");
    main.querySelector("input[type=search]").focus();
  },
  n: () => {
    if (state.tab === "glyph") main.querySelector(".note").focus();
  },
  arrowleft: () => { if (state.tab === "glyph") stepChar(-1); },
  arrowright: () => { if (state.tab === "glyph") stepChar(1); },
};

document.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.target.matches("input:not([type=range], [type=checkbox]), textarea,"
    + " select")) {
    if (e.key === "Escape") e.target.blur();
    return;
  }
  if (document.querySelector("dialog[open]")) return;

  const key = e.key.toLowerCase();
  if (TAB_KEYS[key]) setTab(TAB_KEYS[key]);
  else if (VIEW_KEYS[key]) {
    state.view = VIEW_KEYS[key];
    apply();
  } else if (VERDICT_KEYS[key] && state.tab === "glyph") {
    mark(VERDICT_KEYS[key]);
  } else if (ACTIONS[key]) ACTIONS[key]();
  else return;
  e.preventDefault();
});

setInterval(() => {
  if (state.blink && state.view === "flip") flip();
}, BLINK_MS);

// ---------------------------------------------------------------------------
// Start

async function start() {
  readHash();
  loadMarks();
  document.title = D.title;
  installFonts();

  // The rail sticks under the bar, however many rows the bar wraps to.
  const top = document.getElementById("bar");
  new ResizeObserver(() => root.style.setProperty(
    "--bar-h", top.offsetHeight + "px")).observe(top);

  renderRefs();
  await Promise.all([need(OURS), need(refFamily())]);
  renderBar();
  render();
  showCurrentRef();

  // The other references in the background: the rail can then say
  // which of them lack the glyph shown.
  for (const family of REFS) {
    await need(family);
    syncRefs();
  }
}

start();
})();
