// The proof page. Builds the whole DOM from `window.PROOF` (data.js),
// written by `swinter proof`. No dependencies, no network.
//
// One idea runs through it: a *pair* is the same sample set twice, once
// per font, in two layers. CSS decides how a pair shows (side by side,
// overlaid, flipped), and custom properties carry the axes, features
// and size to every pair at once. So a control changes one property on
// <html>, and the browser re-renders all the type.

(() => {
"use strict";

const D = window.PROOF;
const root = document.documentElement;
const main = document.getElementById("page");

// ---------------------------------------------------------------------------
// State

const VIEWS = [
  ["side", "Side by side"], ["overlay", "Overlay"], ["flip", "Flip"],
];
const SIDES = ["before", "after"];
const BLINK_MS = 650;

// What the reader set. Mirrored in the URL hash, so a link or a
// screenshot script can name any state of the page.
const state = {
  style: D.styles[0].id,
  view: "side",
  flip: "after",      // the side a flip shows
  blink: false,
  axes: {},           // tag -> value, defaults left out
  auto: true,         // optical size follows the font size
  size: 88,           // px, of the large samples
  feats: {},          // tag -> 0 | 1, only where it differs from default
  theme: "",          // "", "light" or "dark"
  text: D.texts.hero,
  q: "",              // filter of the differences
  only: false,        // glyph grid: changed glyphs only
  open: {},           // group id -> full list shown
};

const style = () => D.styles.find((s) => s.id === state.style);
const upem = () => style().upem;

function readHash() {
  const params = new URLSearchParams(location.hash.slice(1));
  const ids = D.styles.map((s) => s.id);
  if (ids.includes(params.get("s"))) state.style = params.get("s");
  if (VIEWS.some(([v]) => v === params.get("v"))) state.view = params.get("v");
  if (SIDES.includes(params.get("flip"))) state.flip = params.get("flip");
  if (params.has("size")) state.size = clamp(+params.get("size"), 16, 240);
  if (params.has("text")) state.text = params.get("text");
  if (params.has("q")) state.q = params.get("q");
  if (params.has("theme")) state.theme = params.get("theme");
  if (params.has("only")) state.only = true;
  for (const tag of (params.get("f") || "").split(",").filter(Boolean)) {
    if (tag[0] === "-") state.feats[tag.slice(1)] = 0;
    else state.feats[tag] = 1;
  }
  for (const axis of style().axes) {
    if (!params.has(axis.tag)) continue;
    state.axes[axis.tag] = clamp(+params.get(axis.tag), axis.min, axis.max);
    if (axis.tag === "opsz") state.auto = false;
  }
  return params;
}

function writeHash() {
  const params = new URLSearchParams();
  if (state.style !== D.styles[0].id) params.set("s", state.style);
  if (state.view !== "side") params.set("v", state.view);
  if (state.view === "flip") params.set("flip", state.flip);
  if (state.size !== 88) params.set("size", state.size);
  if (state.text !== D.texts.hero) params.set("text", state.text);
  if (state.q) params.set("q", state.q);
  if (state.theme) params.set("theme", state.theme);
  if (state.only) params.set("only", "1");
  const feats = Object.entries(state.feats).map(([t, v]) => (v ? t : "-" + t));
  if (feats.length) params.set("f", feats.join(","));
  for (const [tag, value] of Object.entries(state.axes)) {
    if (tag === "opsz" && state.auto) continue;
    params.set(tag, value);
  }
  if (inspected) params.set("i", inspected.items[inspected.index].id);
  const hash = params.toString();
  history.replaceState(null, "", hash ? "#" + hash : location.pathname);
}

// ---------------------------------------------------------------------------
// Small helpers

const { clamp, h, fill, fmt, hex, plural, featureCss, segment, press }
  = window.SHEET;

const nameOf = (cp) => D.names[cp] || (isPrivate(cp) ? "private use" : "");
const isPrivate = (cp) => cp >= 0xe000 && cp <= 0xf8ff;

// A difference in em: what a reader can relate to the size on screen.
function inEm(units) {
  const em = units / upem();
  const text = em >= 0.1 ? em.toFixed(2) : em.toPrecision(1);
  return `${text.replace(/^0\./, ".")} em`;
}

// ---------------------------------------------------------------------------
// Pairs: one sample in both fonts

// `sample` has `t` (text) or `p` (outlines of a glyph with no code
// point); `f` are the features its test set, `l` its language.
function pair(sample, cls) {
  const layers = SIDES.map((side) => h(
    "div", { class: `layer ${side}`, "data-side": side },
    sample.p ? outline(sample.p, side) : sample.t,
  ));
  const el = h("div", { class: `pair ${cls || ""}`, lang: sample.l }, layers);
  if (sample.f) {
    el.dataset.feat = JSON.stringify(sample.f);
    el.style.setProperty("--ffs", featureCss({ ...state.feats, ...sample.f }));
  }
  return el;
}

// Draw a glyph outline given in font units, y up.
function outline(paths, side) {
  const [x0, y0, x1, y1] = paths.box;
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", `${x0} ${-y1} ${x1 - x0} ${y1 - y0}`);
  svg.style.height = `${(y1 - y0) / upem()}em`;
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", paths[side]);
  path.setAttribute("transform", "scale(1,-1)");
  svg.append(path);
  return svg;
}

// ---------------------------------------------------------------------------
// Applying the state

function installFonts() {
  const faces = D.styles.flatMap((s) => SIDES.map((side) => (
    `@font-face { font-family: "proof-${side}-${s.id}"; `
    + `src: url("${s[side].file}"); font-weight: 1 1000; `
    + "font-style: normal; font-display: block; }"
  )));
  document.head.append(h("style", null, faces.join("\n")));
}

function variationCss() {
  const parts = style().axes
    .filter((axis) => !(axis.tag === "opsz" && state.auto))
    .map((axis) => `"${axis.tag}" ${state.axes[axis.tag] ?? axis.default}`);
  return parts.length ? parts.join(", ") : "normal";
}

// Push the state into CSS. Cheap: call it after any change.
function apply() {
  for (const side of SIDES) {
    root.style.setProperty(`--ff-${side}`, `"proof-${side}-${state.style}"`);
  }
  root.style.setProperty("--fvs", variationCss());
  root.style.setProperty("--ffs", featureCss(state.feats));
  root.style.setProperty("--size", state.size + "px");
  root.dataset.flip = state.flip;
  root.dataset.view = state.view;
  if (state.theme) root.dataset.theme = state.theme;
  else delete root.dataset.theme;
  main.className = "v-" + state.view;

  // Samples with features of their own: theirs win over the reader's.
  for (const el of document.querySelectorAll("[data-feat]")) {
    const own = JSON.parse(el.dataset.feat);
    el.style.setProperty("--ffs", featureCss({ ...state.feats, ...own }));
  }
  markQuiet();
  syncBar();
  writeHash();
}

function setStyle(id) {
  if (id === state.style) return;
  const controls = () => JSON.stringify([style().axes, style().features]);
  const before = controls();
  state.style = id;

  // Keep what the reader set, where the new style has it too.
  for (const tag of Object.keys(state.axes)) {
    const axis = style().axes.find((a) => a.tag === tag);
    if (axis) state.axes[tag] = clamp(state.axes[tag], axis.min, axis.max);
    else delete state.axes[tag];
  }
  if (controls() !== before) renderBar();
  renderDifferences();
  renderGlyphs();
  apply();
}

function setLocation(coords) {
  Object.assign(state.axes, coords);
  if ("opsz" in coords) state.auto = false;
  apply();
}

// ---------------------------------------------------------------------------
// The bar: every control, always in reach

let barRefs = {};

function renderBar() {
  const bar = document.getElementById("bar");
  barRefs = { axes: {}, feats: {} };

  barRefs.style = segment(
    "Style", D.styles.map((s) => [s.id, s.name]), setStyle);
  barRefs.view = segment("View", VIEWS, (id) => {
    state.view = id;
    apply();
  });
  barRefs.flip = h("button", {
    type: "button", class: "flipper", title: "Flip to the other font (F)",
    onclick: flip,
  });
  barRefs.blink = h("input", { type: "checkbox", onchange: (e) => {
    state.blink = e.target.checked;
  } });

  const knobs = style().axes.map((axis) => {
    const input = h("input", {
      type: "range", min: axis.min, max: axis.max, "aria-label": axis.name,
      step: axis.max - axis.min > 50 ? 1 : 0.1,
      oninput: (e) => {
        state.axes[axis.tag] = +e.target.value;
        if (axis.tag === "opsz") state.auto = false;
        apply();
      },
    });
    const output = h("output");
    barRefs.axes[axis.tag] = { input, output };

    const auto = axis.tag === "opsz" && h(
      "label", { class: "check", title: "Optical size follows the font size, "
        + "as browsers do by default" },
      barRefs.auto = h("input", { type: "checkbox", onchange: (e) => {
        state.auto = e.target.checked;
        apply();
      } }), "auto",
    );
    return h("label", { class: "knob", title: axis.name },
      h("span", { class: "knob-name" }, axis.tag), input, output, auto);
  });

  const size = h("input", {
    type: "range", min: 16, max: 240, step: 1, "aria-label": "Size",
    oninput: (e) => {
      state.size = +e.target.value;
      apply();
    },
  });
  barRefs.size = { input: size, output: h("output") };
  knobs.push(h("label", { class: "knob", title: "Size of the large samples" },
    h("span", { class: "knob-name" }, "size"), size, barRefs.size.output));

  barRefs.featButton = h("button", {
    type: "button", class: "btn", "aria-expanded": "false",
    onclick: () => togglePanel(barRefs.featPanel, barRefs.featButton),
  });
  barRefs.featPanel = h("div", { class: "feat-panel", hidden: true },
    style().features.map((feat) => barRefs.feats[feat.tag] = h("button", {
      type: "button", class: "chip", title: feat.name || feat.tag,
      onclick: () => toggleFeature(feat),
    }, h("b", null, feat.tag), feat.name && h("span", null, feat.name))),
    h("button", { type: "button", class: "chip reset", onclick: () => {
      state.feats = {};
      apply();
    } }, "reset"),
  );

  const knobRow = h("div", { class: "bar-knobs" }, knobs, barRefs.featButton,
    h("button", {
      type: "button", class: "btn", title: "Light or dark", onclick: () => {
        const dark = state.theme ? state.theme === "dark"
          : matchMedia("(prefers-color-scheme: dark)").matches;
        state.theme = dark ? "light" : "dark";
        apply();
      },
    }, "◐"));
  const more = h("button", {
    type: "button", class: "btn more", "aria-expanded": "false",
    onclick: () => more.setAttribute("aria-expanded", String(
      bar.classList.toggle("open"))),
  }, "controls");

  const nav = [["verdict", "Verdict"], ["differences", "Differences"],
    ["text", "Text"], ["waterfall", "Sizes"], ["glyphs", "Glyphs"]];
  fill(bar,
    h("div", { class: "bar-main" },
      barRefs.style, barRefs.view,
      h("span", { class: "flip-box" }, barRefs.flip,
        h("label", { class: "check" }, barRefs.blink, "blink")),
      more,
      h("nav", { class: "nav" }, nav.map(([id, text]) => h("button", {
        type: "button", onclick: () => go(id),
      }, text)))),
    knobRow, barRefs.featPanel,
  );
}

function togglePanel(panel, button) {
  panel.hidden = !panel.hidden;
  button.setAttribute("aria-expanded", String(!panel.hidden));
}

function toggleFeature(feat) {
  const on = state.feats[feat.tag] ?? (feat.default ? 1 : 0);
  if (!on === feat.default) delete state.feats[feat.tag];
  else state.feats[feat.tag] = on ? 0 : 1;
  apply();
}

function flip() {
  state.flip = state.flip === "after" ? "before" : "after";
  apply();
}

// Make the controls show the state.
function syncBar() {
  press(barRefs.style, state.style);
  press(barRefs.view, state.view);
  barRefs.flip.textContent = D.sides[state.flip].label
    ? `${state.flip}: ${D.sides[state.flip].label}` : state.flip;
  barRefs.flip.dataset.side = state.flip;

  for (const axis of style().axes) {
    const { input, output } = barRefs.axes[axis.tag];
    const auto = axis.tag === "opsz" && state.auto;
    input.value = state.axes[axis.tag] ?? axis.default;
    output.textContent = auto ? "auto" : +(+input.value).toFixed(1);
    input.classList.toggle("idle", auto);
  }
  if (barRefs.auto) barRefs.auto.checked = state.auto;
  barRefs.size.input.value = state.size;
  barRefs.size.output.textContent = state.size;

  const changed = Object.keys(state.feats).length;
  barRefs.featButton.textContent = changed
    ? `features · ${changed}` : "features";
  for (const feat of style().features) {
    const on = state.feats[feat.tag] ?? (feat.default ? 1 : 0);
    const chip = barRefs.feats[feat.tag];
    chip.setAttribute("aria-pressed", String(!!on));
    chip.classList.toggle("changed", feat.tag in state.feats);
  }
}

// Scroll to a section or a group; switch style first if it says so.
function go(id, styleId) {
  if (styleId) setStyle(styleId);
  const target = document.getElementById(id);
  if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
}

// ---------------------------------------------------------------------------
// Section headings

function heading(number, title, note) {
  return h("h2", null, h("span", { class: "num" }, number), title,
    note && h("span", { class: "note" }, note));
}

// ---------------------------------------------------------------------------
// Verdict

// The verdict in three short sentences: how many, are they explained,
// how many to look at. Each is `[text, tone]`.
function headline(styles, statics) {
  // The static fonts are listed, not drawn (SW-73), but they count:
  // "no differences" means none in either.
  const staticLine = staticHeadline(statics);
  if (!styles.length) {
    return [["No diff data.", ""], ["Compare by eye.", ""], staticLine];
  }
  const sum = (key) => styles.reduce((n, s) => n + s.diff[key], 0);
  const [total, open, check] = [sum("total"), sum("open"), sum("check")];
  const removals = sum("removals");
  const known = sum("known");
  const unexplained = open - known;
  const staticTotal = (statics || []).reduce(
    (n, r) => n + r.differences, 0);
  if (!total && statics && !staticTotal) {
    return [["No differences found.", "good"]];
  }

  const counts = styles.map((s) => `${fmt(s.diff.total)} in ${s.name}`);
  const trimmed = trimmedLine(styles);
  return [
    [`${plural(total, "difference")} in the variable fonts: `
      + `${counts.join(", ")}.`, ""],
    trimmed && [trimmed, ""],
    total > 0 && (unexplained ? [`${fmt(unexplained)} unexplained.`, "bad"]
      : known ? ["Nothing unexplained.", "good"]
      : trimmed ? ["Nothing else changed.", "good"]
      : ["All explained.", "good"]),
    known > 0 && [`${fmt(known)} open, each with its cause on the page: `
      + "look at them.", "signal"],
    removals > 0 && [`${fmt(removals)} of them are removed glyphs, `
      + "characters and switches, follow from them, or are set as the "
      + "reference set them with a switch now the default.", ""],
    check > known && [`${fmt(check - known)} to check by eye.`, "signal"],
    staticLine,
  ].filter(Boolean);
}

// "Cut on purpose, in 12 groups: 1,521 characters and 1,573 glyphs in
// Roman, …": what a coverage trim took (`swinter diff --trimmed`).
function trimmedLine(styles) {
  const rows = styles.map((s) => s.diff.trimmed || []);
  if (!rows.some((r) => r.length)) return null;
  const sum = (r, key) => r.reduce((n, row) => n + row[key], 0);
  const ids = new Set(rows.flat().map((row) => row.id));
  return `Cut on purpose, in ${plural(ids.size, "group")}: `
    + styles.map((s, i) => `${fmt(sum(rows[i], "chars"))} characters and `
      + `${fmt(sum(rows[i], "glyphs"))} glyphs in ${s.name}`).join(", ")
    + "; each comes back with its group.";
}

// What each group of a trim took, per style: characters, glyphs and a
// sample, drawn in the font before.
function trimmedTable(styles) {
  const ids = [...new Set(styles.flatMap((s) => (s.diff.trimmed || [])
    .map((row) => row.id)))];
  if (!ids.length) return null;
  const rowOf = (s, id) => (s.diff.trimmed || []).find((r) => r.id === id);
  const per = (id, key) => styles.map((s) => fmt((rowOf(s, id) || {})[key]
    || 0)).join(" / ");
  const names = styles.map((s) => s.name).join(" / ");
  return h("table", { class: "match trimmed" },
    h("thead", null, h("tr", null, h("th", null, "Cut on purpose"),
      h("th", null, `Characters, ${names}`),
      h("th", null, `Glyphs, ${names}`), h("th", null, "Sample"))),
    h("tbody", null, ids.map((id) => {
      const s = styles.find((st) => rowOf(st, id));
      const row = rowOf(s, id);
      return h("tr", null,
        h("th", null, row.name ? `${row.name} (${id})` : id),
        h("td", null, per(id, "chars")),
        h("td", null, per(id, "glyphs")),
        h("td", { class: "sample",
          style: `font-family: "proof-before-${s.id}"` },
          row.sample, row.private > 0 && h("small", null,
            `+ ${fmt(row.private)} private use`)));
    })));
}

// One sentence on the static fonts: not compared, or how many of
// their differences are open and where they are listed.
function staticHeadline(statics) {
  if (!statics) return ["Static fonts not compared.", "bad"];
  const changed = statics.filter((r) => r.open);
  if (!changed.length) {
    return [`Static fonts: none unexplained in ${statics.length}.`, "good"];
  }
  const count = (key) => changed.reduce((n, r) => n + (r[key] || 0), 0);
  const open = count("unexplained");
  const removals = count("removals");
  const known = count("known");
  if (!open && !changed.some((r) => r.only)) {
    return [`Static fonts: nothing unexplained in ${statics.length}; `
      + `${fmt(removals)} removals or what follows from them`
      + (known ? `, ${fmt(known)} open with a known cause` : "")
      + "; listed in their reports, not drawn here.", "good"];
  }
  // A whole font gone or new: named in the headline, not just counted.
  const named = (only) => changed.filter((r) => r.only === only)
    .map((r) => r.font).join(", ");
  const [dropped, added] = [named("before"), named("after")];
  return [`Static fonts: ${fmt(open)} unexplained in `
    + `${plural(changed.length, "font")}`
    + (dropped ? `, dropped: ${dropped}` : "")
    + (added ? `, added: ${added}` : "")
    + (removals ? `, besides ${fmt(removals)} removals or what follows `
      + "from them" : "")
    + "; listed in their reports, not drawn here.", "bad"];
}

// The static fonts with open differences, one each, with the report.
function staticList(statics) {
  const changed = (statics || []).filter((r) => r.open);
  if (!changed.length) return null;
  const folder = changed[0].report.replace(/[^/\\]*$/, "");
  return h("p", { class: "same" }, h("b", null, "Static fonts: "),
    changed.map((r) => r.only
      ? `${r.font} ${r.only === "before" ? "dropped" : "added"}`
      : `${r.font} ${fmt(r.open)} open`).join(", "),
    `. Reports in ${folder}.`);
}

function renderVerdict() {
  const styles = D.styles.filter((s) => s.diff);
  const one = D.styles[0];

  // Subjects that are the same in every style: the reassuring line.
  const same = styles.length ? styles[0].diff.match.filter((row, i) => (
    row.total != null && styles.every((s) => s.diff.match[i].differ === 0)
  )).map((row) => row.label.toLowerCase()) : [];

  const alerts = styles.filter((s) => s.diff.check).map((s) => {
    const group = s.diff.groups.find((g) => g.tone === "check");
    return h("button", {
      type: "button", class: "alert", onclick: () => go("g-" + group.id, s.id),
    }, h("b", null, `${plural(s.diff.check, "case")} to check in ${s.name}`),
    ` · ${group.title.toLowerCase()}`, h("span", { class: "arrow" }, "look →"));
  });

  fill(document.getElementById("verdict"),
    h("p", { class: "eyebrow" }, `${D.title} · ${D.generated}`),
    h("h1", null, headline(styles, D.static).map(([text, tone]) => h(
      "span", { class: tone || null }, text, " "))),
    h("p", { class: "compared" },
      h("span", { class: "tag before" }, "before"), D.sides.before.label,
      h("span", { class: "to" }, "→"),
      h("span", { class: "tag after" }, "after"), D.sides.after.label,
      h("span", { class: "fam" },
        `${one.after.family} · ${D.styles.map((s) => s.name).join(", ")}`)),
    same.length > 0 && h("p", { class: "same" },
      h("b", null, "Identical in the variable fonts: "), same.join(", "),
      "."),
    alerts,
    staticList(D.static),
    styles.length > 0 && trimmedTable(styles),
    styles.length > 0 && matchTable(styles),
    styles.length > 0 && unreachableLine(styles[0]),
    styles.length > 0 && h("p", { class: "fine" },
      h("b", null, "Mode: "), `${styles[0].diff.mode}. `,
      locationsLine(styles[0])),
  );
}

function matchTable(styles) {
  const cell = (s, row) => {
    if (!row.differ) {
      return h("td", { class: "ok" }, "same",
        row.total != null && h("small", null, fmt(row.total)));
    }
    const of = row.total != null ? ` of ${fmt(row.total)}` : "";
    return h("td", null, h("button", {
      type: "button", class: "link",
      onclick: () => go("g-" + row.groups[0], s.id),
    }, `${fmt(row.differ)}${of} differ`));
  };
  return h("table", { class: "match" },
    h("thead", null, h("tr", null, h("th"),
      styles.map((s) => h("th", null, s.name)))),
    h("tbody", null, styles[0].diff.match.map((row, i) => h("tr", null,
      h("th", null, row.label),
      styles.map((s) => cell(s, s.diff.match[i]))))));
}

// "Not reachable by text: 13,362 of 75,162 kerning pairs (two scripts
// 13,362)…": what the tables position but no shaped text sets.
function unreachableLine(s) {
  const parts = (s.diff.unreachable || []).map((u) => {
    const why = Object.entries(u.reasons)
      .map(([reason, n]) => `${reason} ${fmt(n)}`).join(", ");
    return `${fmt(u.count)} of ${fmt(u.of)} ${u.what} (${why})`;
  });
  if (!parts.length) return null;
  return h("p", { class: "fine" }, h("b", null, "Not reachable by text: "),
    `${parts.join("; ")}. Their values are compared all the same, `,
    "under positioning values.");
}

// "Compared at 18 locations: opsz 14, 32 × wght 100…900."
function locationsLine(s) {
  const locations = s.diff.locations;
  if (!locations.length) return "";
  const axes = Object.keys(locations[0].coords).map((tag) => {
    const values = [...new Set(locations.map((l) => l.coords[tag]))]
      .sort((a, b) => a - b);
    const text = values.length > 3
      ? `${values[0]}…${values[values.length - 1]}` : values.join(", ");
    return `${tag} ${text}`;
  });
  return `Compared at ${plural(locations.length, "location")}`
    + (axes.length ? `: ${axes.join(" × ")}.` : ".");
}

// ---------------------------------------------------------------------------
// 00 Lead: the words a change is about, first and large

// Before over after, in each style at each optical size and weight the
// data names: fixed locations, not the reader's, so all show at once.
function renderLead() {
  const lead = D.lead || { lines: [] };
  const box = document.getElementById("lead");
  if (!lead.lines.length) {
    box.hidden = true;
    return;
  }
  const at = (s, opsz, wght) => {
    const axis = (tag) => s.axes.find((a) => a.tag === tag);
    const parts = [["opsz", opsz], ["wght", wght]]
      .filter(([tag]) => axis(tag))
      .map(([tag, v]) => `"${tag}" ${clamp(v, axis(tag).min, axis(tag).max)}`);
    return parts.join(", ") || "normal";
  };
  const blocks = D.styles.flatMap((s) => lead.opsz.map(([label, opsz]) => (
    h("div", { class: "lead-block" },
      h("h3", null, `${s.name} · ${label}`),
      lead.lines.map((line) => lead.wght.map((wght) => h("div", {
        class: "lead-row",
      }, h("span", { class: "px" }, wght), h("div", null, SIDES.map(
        (side) => h("div", {
          class: `lead-line ${side}`,
          style: `font-family: "proof-${side}-${s.id}"; `
            + `font-variation-settings: ${at(s, opsz, wght)}`,
        }, h("span", { class: `tag ${side}` }, side), line))))))))));
  fill(box, heading("00", "What changed", "before over after"), blocks);
}

// ---------------------------------------------------------------------------
// 01 Compare: the reader's own text

function renderCompare() {
  const sample = pair({ t: state.text }, "hero tagged wide");
  const input = h("input", {
    type: "text", class: "field", value: state.text, spellcheck: "false",
    "aria-label": "Text to compare", oninput: (e) => {
      state.text = e.target.value;
      for (const layer of sample.children) layer.textContent = state.text;
      writeHash();
    },
  });
  fill(document.getElementById("compare"),
    heading("01", "Compare", "type anything"), input, sample,
    h("p", { class: "legend" },
      h("span", { class: "key" }, "1"), "side by side",
      h("span", { class: "key" }, "2"), h("span", null, "overlay: ",
        h("b", { class: "ink before" }, "before only"), ", ",
        h("b", { class: "ink after" }, "after only"), ", neutral where equal"),
      h("span", { class: "key" }, "3"), "flip, then",
      h("span", { class: "key" }, "F"), "or", h("span", { class: "key" }, "B"),
      "to blink"));
}

// ---------------------------------------------------------------------------
// 02 Differences

// True if every word of the filter is in the item's searchable text.
function matches(item) {
  if (!state.q) return true;
  item.hay ??= [
    item.id, item.cap, item.m,
    ...(item.cps || []).map((cp) => `${hex(cp)} ${nameOf(cp)}`),
  ].join(" ").toLowerCase();
  return state.q.toLowerCase().split(/\s+/).every((w) => item.hay.includes(w));
}

// Open with no accept rule, no removal and no known cause behind it.
const unexplained = (item) => item.c == null && !item.r && !item.k;

function tile(group, items, index, big) {
  const item = items[index];
  const drawable = item.t != null || item.p;
  const el = h("button", {
    type: "button", title: item.m,
    class: `tile${big ? " big" : ""}${unexplained(item) ? " open" : ""}`,
    onclick: () => inspect({ title: group.title, items, index }),
  },
  drawable ? pair(item) : h("span", { class: "nosample" }, "no sample"),
  h("span", { class: "cap" }, h("span", null, item.cap),
    h("span", null,
      h("i", null, item.d > 0 ? inEm(item.d) : ""),
      item.n && h("i", null, item.n),
      item.k && item.c == null
        ? h("em", { class: "known" }, "open, cause known")
        : unexplained(item) && h("em", null, "unexplained"))));
  el.item = item;
  return el;
}

// Index of the compared location nearest to where `el` renders now,
// -1 without diff data. With automatic optical size, `opsz` is the
// element's font size, as in the browser.
function nearestLocation(el) {
  const locations = style().diff ? style().diff.locations : [];
  let best = -1;
  let bestDistance = Infinity;
  for (const [i, location] of locations.entries()) {
    let distance = 0;
    for (const axis of style().axes) {
      let value = state.axes[axis.tag] ?? axis.default;
      if (axis.tag === "opsz" && state.auto) {
        value = clamp(parseFloat(getComputedStyle(el).fontSize),
          axis.min, axis.max);
      }
      const span = (axis.max - axis.min) || 1;
      distance += Math.abs((location.coords[axis.tag] ?? value) - value) / span;
    }
    if (distance < bestDistance) [best, bestDistance] = [i, distance];
  }
  return best;
}

// Make each tile say how much it differs at the axes set now, and dim
// it where it does not: a reader must not take "looks the same here"
// for "is the same".
function markQuiet() {
  for (const el of document.querySelectorAll(".tile")) {
    const sample = el.querySelector(".pair");
    const { L, G, d } = el.item;
    const here = sample && L ? nearestLocation(sample) : -1;
    if (here < 0) continue;
    // Other glyphs differ with no position delta: never quiet.
    const other = Boolean(G && G[here]);
    el.classList.toggle("quiet", L[here] === 0 && !other);
    el.querySelector(".cap i").textContent = other ? "other glyphs"
      : L[here] === 0 ? ""
      : inEm(L[here]) + (L[here] < 0.8 * d ? `, up to ${inEm(d)}` : "");
  }
}

function groupCard(group) {
  const items = group.items.filter(matches);
  if (!items.length) return null;

  const filtered = !!state.q;
  const large = filtered ? items.slice(0, 12).map((_, i) => i)
    : group.examples;
  const source = filtered ? items : group.items;
  const rest = source.length - large.length;

  const list = h("div", { class: "tiles small" });
  const showAll = () => fill(
    list, source.map((_, i) => tile(group, source, i, false)));
  const button = rest > 0 && h("button", {
    type: "button", class: "btn all", onclick: () => {
      state.open[group.id] = !state.open[group.id];
      if (state.open[group.id]) showAll();
      else fill(list);
      button.textContent = state.open[group.id]
        ? "show fewer" : `show all ${fmt(source.length)}`;
      apply();
    },
  }, state.open[group.id] ? "show fewer" : `show all ${fmt(source.length)}`);
  if (state.open[group.id] && rest > 0) showAll();

  const cls = `group tone-${group.tone}`;
  return h("article", { class: cls, id: "g-" + group.id },
    h("header", null,
      h("h3", null, group.title),
      h("span", { class: "count" }, filtered
        ? `${fmt(items.length)} of ${fmt(group.count)}` : fmt(group.count)),
      groupCounts(group)),
    h("p", { class: "blurb" }, group.blurb),
    group.note && h("p", { class: "blurb note" }, group.note),
    h("div", { class: "tiles" },
      large.map((i) => tile(group, source, i, true))),
    h("footer", null, button, causes(group.causes)),
    list);
}

// The recorded reasons, by index into the style's list of causes.
function causes(indices) {
  return indices.map((i) => style().diff.causes[i]).map((c) => h(
    "p", { class: "cause" }, h("b", null, c.kind), " ", c.cause));
}

// How many of a group are open without a cause, open with one, and
// explained by a removal: each in its own words.
function groupCounts(group) {
  const unexplained = group.open - (group.known || 0);
  return [
    unexplained > 0 && h("span", { class: "unexplained" },
      `${fmt(unexplained)} unexplained`),
    group.known > 0 && h("span", { class: "known" },
      `${fmt(group.known)} open, cause below`),
    group.explained > 0 && h("span", { class: "explained" },
      `${fmt(group.explained)} explained by the diff`),
  ];
}

function recordGroup(group) {
  const items = group.items.filter(matches);
  if (!items.length) return null;
  return h("details", { class: "record", id: "g-" + group.id },
    h("summary", null, h("b", null, group.title),
      h("span", { class: "count" }, fmt(items.length)),
      groupCounts(group),
      h("span", { class: "blurb" }, group.blurb)),
    causes(group.causes),
    h("ul", null, items.map((item) => h("li", {
      class: unexplained(item) ? "open" : null,
    }, item.m, item.r && ` — follows from ${item.r}`,
    item.k && ` — ${item.k}`))));
}

function renderDifferences() {
  const section = document.getElementById("differences");
  const diff = style().diff;
  if (!diff) {
    fill(section, heading("02", "Differences", style().name),
      h("p", { class: "empty" }, "No diff data for this style. Run ",
        h("code", null, "swinter diff"), " and pass its JSON with ",
        h("code", null, "--diff"), "."));
    return;
  }

  const body = h("div");
  const fillBody = () => {
    const cards = diff.groups.filter((g) => g.samples).map(groupCard);
    const records = diff.groups.filter((g) => !g.samples).map(recordGroup);
    const none = ![...cards, ...records].some(Boolean);
    fill(body,
      cards,
      records.some(Boolean) && h("h3", { class: "tier" }, "Records",
        h("span", null, "nothing to look at: names, classes, table fields")),
      records,
      none && h("p", { class: "empty" }, diff.total
        ? "Nothing matches the filter." : "The two fonts behave the same."),
    );
  };
  fillBody();

  fill(section,
    heading("02", "Differences",
      `${style().name} · ${fmt(diff.total)} in ${plural(
        diff.groups.length, "kind")}`),
    diff.total > 0 && h("input", {
      type: "search", class: "field", value: state.q, spellcheck: "false",
      placeholder: "filter: a letter, 1DCE, ogonek, cv05 …",
      "aria-label": "Filter the differences",
      oninput: (e) => {
        state.q = e.target.value.trim();
        fillBody();
        apply();
      },
    }),
    body);
}

// ---------------------------------------------------------------------------
// The inspector: one difference, large, with its facts

const dialog = document.getElementById("inspector");
let inspected = null;  // {title, items, index}

function inspect(list) {
  inspected = list;
  renderInspector();
  if (!dialog.open) dialog.showModal();
  writeHash();
}

function step(by) {
  if (!inspected) return;
  const n = inspected.items.length;
  inspected.index = (inspected.index + by + n) % n;
  renderInspector();
  writeHash();
}

function renderInspector() {
  const { title, items, index } = inspected;
  const item = items[index];
  const drawable = item.t != null || item.p;

  const pane = (cls, label) => h("figure", { class: `pane ${cls}` },
    h("figcaption", null, label), pair(item));
  const chars = [...(item.cps || []), ...(item.x != null ? [item.x] : [])];

  fill(dialog,
    h("header", null,
      h("b", null, item.kind || title),
      h("span", { class: "count" }, `${index + 1} / ${fmt(items.length)}`),
      h("button", { type: "button", class: "btn", title: "Previous (←)",
        onclick: () => step(-1) }, "←"),
      h("button", { type: "button", class: "btn", title: "Next (→)",
        onclick: () => step(1) }, "→"),
      h("button", { type: "button", class: "btn", title: "Close (Esc)",
        onclick: () => dialog.close() }, "close")),
    drawable && h("div", { class: "panes" },
      pane("only-before", h("span", { class: "tag before" }, "before")),
      pane("only-after", h("span", { class: "tag after" }, "after")),
      pane("v-overlay", "overlay")),
    h("div", { class: "facts" },
      chars.length > 0 && h("ul", { class: "chars" }, chars.map((cp, i) => h(
        "li", null, h("b", null, hex(cp)), " ", nameOf(cp),
        item.x != null && i === chars.length - 1
          && h("i", null, " · added to show the kerning")))),
      item.n && h("p", { class: "note" }, item.n),
      item.f && h("p", null, h("b", null, "features "), featureCss(item.f)),
      item.d > 0 && h("p", null, h("b", null, "largest shift "),
        `${inEm(item.d)} · ${fmt(Math.round(item.d))} of ${fmt(upem())} units`),
      heat(item),
      rowsTable(item),
      h("p", { class: "msg" }, item.m),
      item.plain ? null : item.c != null ? causes([item.c])
        : item.r ? h("p", { class: "explained" }, h("b", null,
          "Explained: "), item.r)
        : item.k ? h("p", { class: "known" }, h("b", null,
          "Open, cause known: "), item.k)
        : h("p", { class: "unexplained" }, "No accept rule explains this.")),
  );
}

// Where in the design space it differs: one cell per compared location.
function heat(item) {
  const locations = style().diff.locations;
  if (!item.L || !locations.length) return null;
  const tags = Object.keys(locations[0].coords);
  if (!tags.length) return null;

  // Columns: the axis with most values. Rows: the others, combined.
  const values = (tag) => [...new Set(locations.map((l) => l.coords[tag]))]
    .sort((a, b) => a - b);
  const across = tags.reduce((a, b) => (
    values(b).length > values(a).length ? b : a));
  const others = tags.filter((t) => t !== across);
  const rowKey = (l) => others.map((t) => `${t} ${l.coords[t]}`).join(", ");
  const rows = [...new Set(locations.map(rowKey))];
  const max = Math.max(...item.L, 1);
  const other = (i) => Boolean(item.G && item.G[i]);
  const differing = item.L.filter((d, i) => d > 0 || other(i)).length;

  const cell = (row, x) => {
    const i = locations.findIndex((l) => rowKey(l) === row
      && l.coords[across] === x);
    if (i < 0) return h("td");
    const d = item.L[i];
    const hot = d > 0 || other(i);
    return h("td", null, h("button", {
      type: "button", class: hot ? "hot" : "cold",
      style: `--heat: ${other(i) ? 1 : d > 0 ? 0.25 + 0.75 * d / max : 0}`,
      title: `${locations[i].id}: ${other(i) ? "other glyphs"
        : d > 0 ? inEm(d) : "same"}. Go there.`,
      onclick: () => setLocation(locations[i].coords),
    }, other(i) ? "g" : d > 0 ? Math.round(d) : "·"));
  };
  return h("div", { class: "heat" },
    h("p", null, h("b", null, "where "),
      `differs at ${differing} of ${plural(locations.length, "location")}`,
      ", in units", item.G ? ", g: other glyphs" : "",
      " · click a cell to go there"),
    h("table", null,
      h("thead", null, h("tr", null, h("th", null, across),
        values(across).map((x) => h("th", null, x)))),
      h("tbody", null, rows.map((row) => h("tr", null, h("th", null, row),
        values(across).map((x) => cell(row, x)))))));
}

// What the shaper put out, before and after, at the worst location.
function rowsTable(item) {
  if (!item.rows) return null;
  const line = (side) => item.rows[side].map((row, i) => {
    const other = item.rows[side === "after" ? "before" : "after"][i] || [];
    return h("tr", null, i === 0 && h("th", {
      rowspan: item.rows[side].length,
    }, h("span", { class: `tag ${side}` }, side)),
    row.map((value, k) => h("td", {
      class: k > 0 && value !== other[k] ? "diff" : null,
    }, value)));
  });
  return h("table", { class: "rows" },
    h("thead", null, h("tr", null, ["", "glyph", "kern", "dx", "dy"]
      .map((c) => h("th", null, c)))),
    h("tbody", null, line("before"), line("after")));
}

dialog.addEventListener("close", () => {
  inspected = null;
  writeHash();
});
dialog.addEventListener("click", (e) => {
  if (e.target === dialog) dialog.close();
});

// ---------------------------------------------------------------------------
// 03 Text, 04 Sizes

function renderText() {
  const blocks = D.texts.paragraphs.map((p) => h("div", { class: "reading" },
    h("h3", null, p.label),
    D.texts.reading.map((px) => h("div", { class: "row" },
      h("span", { class: "px" }, px),
      h("div", { style: `font-size: ${px}px` },
        pair({ t: p.text, l: p.lang }, "para wide"))))));
  const lines = D.texts.lines.map((line) => h("div", { class: "reading" },
    h("h3", null, line.label),
    h("div", { style: "font-size: 28px" },
      pair({ t: line.text, l: line.lang }, "para wide"))));
  fill(document.getElementById("text"),
    heading("03", "Text", "reading sizes"), blocks, lines);
}

function renderWaterfall() {
  fill(document.getElementById("waterfall"),
    heading("04", "Sizes", "px"),
    D.texts.sizes.map((px) => h("div", { class: "row fall" },
      h("span", { class: "px" }, px),
      h("div", { style: `font-size: ${px}px` },
        pair({ t: D.texts.waterfall }, "line wide")))));
}

// ---------------------------------------------------------------------------
// 05 Glyphs: the character set, changed ones marked

const NBSP = "\u00a0";

function renderGlyphs() {
  const s = style();
  const changed = Object.keys(s.changed).length;
  const isMark = (name) => name === "Combining marks";

  const grid = h("div", { class: "charset" + (state.only ? " only" : "") },
    s.chars.map((section) => h("div", { class: "chars-section" },
      h("h3", null, section.name,
        h("span", null, fmt(section.cps.length))),
      h("div", { class: "cells" }, section.cps.map((cp) => h("button", {
        type: "button", "data-cp": cp, title: `${hex(cp)} ${nameOf(cp)}`,
        class: "cell" + (s.changed[cp] ? ` c${s.changed[cp]}` : ""),
      }, pair({
        t: (isMark(section.name) ? NBSP : "") + String.fromCodePoint(cp),
      })))))));
  grid.addEventListener("click", (e) => {
    const cell = e.target.closest(".cell");
    if (cell) inspectChar(+cell.dataset.cp);
  });

  const total = s.chars.reduce((n, section) => n + section.cps.length, 0);
  fill(document.getElementById("glyphs"),
    heading("05", "Glyphs",
      `${s.name} · ${fmt(total)} characters, ${fmt(changed)} marked`),
    h("p", { class: "legend" },
      h("label", { class: "check" }, h("input", {
        type: "checkbox", checked: state.only, onchange: (e) => {
          state.only = e.target.checked;
          grid.classList.toggle("only", state.only);
          writeHash();
        },
      }), "marked only"),
      h("span", { class: "swatch c2" }), "the glyph itself changed",
      h("span", { class: "swatch c1" }),
      "combines differently (marks, kerning)",
      h("span", { class: "dim" }, "· glyphs without a code point are not "
        + "listed · click for details")),
    grid);
}

// Open the inspector on the differences a character takes part in.
function inspectChar(cp) {
  const diff = style().diff;
  const items = [];
  for (const group of diff ? diff.groups : []) {
    for (const item of group.items) {
      const involved = (item.cps || []).includes(cp);
      if (involved && (item.t != null || item.p)) {
        items.push({ ...item, kind: group.title });
      }
    }
  }
  const text = (D.names[cp] || "").startsWith("COMBINING") ? NBSP : "";
  if (!items.length) {
    items.push({
      id: hex(cp), m: "No difference recorded for this character.",
      t: text + String.fromCodePoint(cp), cps: [cp], plain: true,
    });
  }
  inspect({ title: `${hex(cp)} ${nameOf(cp)}`, items, index: 0 });
}

// ---------------------------------------------------------------------------
// Footer

function renderFoot() {
  const file = (s, side) => h("li", null,
    h("span", { class: `tag ${side}` }, side), ` ${s.name}: `,
    h("b", null, s[side].source), ` · ${s[side].version} · `,
    `${fmt(s[side].glyphs)} glyphs · sha256 ${s[side].sha256.slice(0, 12)}`);
  fill(document.getElementById("foot"),
    h("ul", null, D.styles.flatMap((s) => SIDES.map((side) => file(s, side)))),
    h("p", null, "Rendered by your browser from the font files next to this "
      + "page. Made by ", h("code", null, "swinter proof"), "; nothing is "
      + "loaded from the network."));
}

// ---------------------------------------------------------------------------
// Keys

const KEYS = { 1: "side", 2: "overlay", 3: "flip" };

document.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (dialog.open && e.key === "ArrowLeft") return step(-1);
  if (dialog.open && e.key === "ArrowRight") return step(1);
  if (e.target.matches("input[type=text], input[type=search]")) return;

  const key = e.key.toLowerCase();
  if (KEYS[key]) {
    state.view = KEYS[key];
  } else if (key === "f") {
    state.view = "flip";
    flip();
  } else if (key === "b") {
    state.view = "flip";
    state.blink = barRefs.blink.checked = !state.blink;
  } else {
    return;
  }
  apply();
});

setInterval(() => {
  if (state.blink && state.view === "flip") flip();
}, BLINK_MS);

// ---------------------------------------------------------------------------
// Start

const params = readHash();
document.title = D.title;
installFonts();
renderBar();
renderLead();
renderVerdict();
renderCompare();
renderDifferences();
renderText();
renderWaterfall();
renderGlyphs();
renderFoot();
apply();

// A link may point at one difference (`i`) or a place on the page (`go`).
if (params.has("i") && style().diff) {
  for (const group of style().diff.groups) {
    const index = group.items.findIndex((item) => item.id === params.get("i"));
    if (index >= 0) inspect({ title: group.title, items: group.items, index });
  }
}
if (params.has("go")) {
  const target = document.getElementById(params.get("go"));
  if (target) target.scrollIntoView();
}
})();
