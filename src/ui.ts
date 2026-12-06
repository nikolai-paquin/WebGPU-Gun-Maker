type Child = Node | string | null | undefined | false;

/** Tiny DOM helper: h('div', { class: 'x', onclick: fn }, child, ...) */
export function h<K extends keyof HTMLElementTagNameMap>(tag: K, attrs: Record<string, any> = {}, ...children: (Child | Child[])[]): HTMLElementTagNameMap[K] {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else el.setAttribute(k, v === true ? '' : String(v));
  }
  for (const c of children.flat()) if (c !== null && c !== undefined && c !== false) el.append(c);
  return el;
}

/** Replace an element's children; null and false are skipped. */
export function fill(el: HTMLElement, ...children: (Child | Child[])[]): void {
  el.replaceChildren(...children.flat().filter((c): c is Node | string => c !== null && c !== undefined && c !== false));
}

export const pct = (v: number) => (v > 0 ? '+' : '−') + Math.abs(Math.round(v * 100)) + '%';

export function go(route: string): void { location.hash = '#/' + route; }

/** The studio's page: a list on the left, the stage and its label in the middle, the inspector on the right.
    A view fills these and leaves them; main.ts empties them between views. */
export interface Shell { list: HTMLElement; stage: HTMLElement; label: HTMLElement; panel: HTMLElement }

/** A collapsible group of the inspector. */
export function group(title: string, open = true): { el: HTMLDetailsElement; summary: HTMLElement; body: HTMLElement } {
  const summary = h('summary', {}, title), body = h('div', {});
  return { el: h('details', { class: 'group', open }, summary, body), summary, body };
}

/** One row of the inspector: a name, then its control. */
export const row = (label: string, ...control: Child[]) => h('div', { class: 'row' }, h('label', {}, label), ...control);

/** The heading of a list section, with a count. */
export const kind = (label: string, count?: number | string) => h('p', { class: 'kind' }, label, count === undefined ? null : h('span', {}, String(count)));

/** A name and value for the label under the stage. */
export const stat = (k: string, v: string, cls = '') => h('div', { class: cls }, h('dt', {}, k), h('dd', {}, v));

/** Keep a view's renderer the size of the stage, whatever resizes it (the window, a panel folding away). */
export function watchSize(el: HTMLElement, fn: () => void): () => void {
  const ro = new ResizeObserver(() => { if (el.clientWidth && el.clientHeight) fn(); });
  ro.observe(el);
  return () => ro.disconnect();
}
