// The sheet's helpers: what every page of `swinter` builds its DOM and
// its CSS values with. No dependencies, no network. A page's script
// takes what it needs: `const { h, fill } = window.SHEET;`.

window.SHEET = (() => {
"use strict";

function clamp(value, lo, hi) {
  return Math.min(hi, Math.max(lo, Number.isFinite(value) ? value : lo));
}

// Create an element: h("div", {class: "x", onclick: f}, child, ...).
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value == null || value === false) continue;
    if (key === "class") el.className = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value === true ? "" : value);
  }
  fill(el, ...kids);
  return el;
}

// Replace the children of `el`; arrays are flattened, null and false
// are skipped, as in `h`.
function fill(el, ...kids) {
  el.replaceChildren(
    ...kids.flat(Infinity).filter((k) => k != null && k !== false));
}

const fmt = (n) => Number(n).toLocaleString("en-US");
const hex = (cp) => "U+" + cp.toString(16).toUpperCase().padStart(4, "0");
const plural = (n, word) => `${fmt(n)} ${word}${n === 1 ? "" : "s"}`;

// CSS value of font-feature-settings for {tag: value}.
function featureCss(feats) {
  const parts = Object.entries(feats).map(([tag, v]) => `"${tag}" ${v}`);
  return parts.length ? parts.join(", ") : "normal";
}

// CSS value of font-variation-settings for {tag: value}.
function variationCss(location) {
  const parts = Object.entries(location).map(([tag, v]) => `"${tag}" ${v}`);
  return parts.length ? parts.join(", ") : "normal";
}

// A row of buttons of which one is pressed. `options` are `[id, text]`
// or `[id, text, title]`; `pick(id)` runs on a click. Show the state
// with `press`.
function segment(label, options, pick) {
  return h("div", { class: "seg", role: "group", "aria-label": label },
    options.map(([id, text, title]) => h("button", {
      type: "button", "data-id": id, "aria-pressed": "false", title,
      onclick: () => pick(id),
    }, text)));
}

// Make a `segment` show `current` as the pressed one.
function press(seg, current) {
  for (const button of seg.children) {
    button.setAttribute("aria-pressed", String(button.dataset.id === current));
  }
}

return { clamp, h, fill, fmt, hex, plural, featureCss, variationCss,
  segment, press };
})();
