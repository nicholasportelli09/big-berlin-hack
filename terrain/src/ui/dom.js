// Markup with every inserted value escaped, so text can never become HTML. raw() is only for this repo's own constants.
class Html {
  constructor(text) { this.text = text; }
}
const ENTITIES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const shown = (v) => {
  if (Array.isArray(v)) return v.map(shown).join('');
  return v instanceof Html ? v.text : String(v).replace(/[&<>"']/g, (c) => ENTITIES[c]);
};
export const raw = (constant) => new Html(constant);
export const rawAll = (constants) => Object.fromEntries(Object.entries(constants).map(([k, v]) => [k, raw(v)]));
export const html = (parts, ...values) => new Html(parts.reduce((out, part, i) => out + shown(values[i - 1]) + part));

// Replaces what is inside `el` with the markup. Only takes html`...` or raw(...), never a plain string.
export function fill(el, markup) {
  if (!(markup instanceof Html)) throw new TypeError('fill() takes html`...` or raw(...)');
  const tag = el.namespaceURI === 'http://www.w3.org/2000/svg' ? 'svg' : 'div';
  const doc = new DOMParser().parseFromString(`<${tag}>${markup.text}</${tag}>`, 'text/html');
  el.replaceChildren(...doc.body.firstChild.childNodes);
}
