"""Read a finished web page as a browser shows it: the parts it is made of, the lines and rules that make them, and pictures of every stage on the way."""
import base64
import codecs
import collections
import functools
import html.parser
import io
import itertools
import math
import pathlib
import re

import numpy as np
from PIL import Image
from playwright.sync_api import Error, TimeoutError

from browser import sync_playwright
from readers.private import is_label, masked_words

WIDE, TALLEST, TILE = 1280, 9600, 1600
PHONE_WIDE, PHONE_TALLEST = 390, 6000
PATIENCE, REST = 45000, 3000
MOST_PARTS, MOST_LINES, LONGEST, MOST_COLOURS = 8, 60, 600, 8
NARROWER, NARROW_TALL = (1000, 760, 560), 1100
# Properties that place and size things; every other one gives them their look.
LAYOUT = (r"^(-webkit-)?(display|position|inset|top|right|bottom|left|float|clear|z-index|(min-|max-)?(width|height|inline-size|block-size|logical-width|logical-height)|margin|padding|box-(?!shadow|decoration)"
          r"|flex|grid|(row-|column-)?gap|column(s|-count|-width|-span|-fill)|order$|align-|justify-|place-|overflow(?!-wrap)|aspect-ratio|object-|vertical-align|table-layout|border-(collapse|spacing)|content"
          r"|transform|translate|rotate|scale|contain|line-clamp|break-|perspective|direction|unicode-bidi|zoom)")
MEASURES = re.compile(r"(?<=[\s:,(])#(?:[\da-f]{3,4}|[\da-f]{6}|[\da-f]{8})\b|(?<![\w.-])-?[\d.]+(?:px|r?em|ex|ch|%|m?s|deg|turn|fr|d?v[hw]|vmin|vmax|pt|dpi|x)(?![\w-])|(?<=[a-z\d])\([-\d.,%/\s]+\)", re.I)
# A page's own properties may hold anything; sizes, colours and the like are told.
OWN_VALUE, PLAIN_VALUE = re.compile(r"((?<![\w-])--[^:;{}]*:\s*)([^;]*)"), re.compile(r"""(?: \#[\da-f]{3,8}(?![\w-]) | -?(?:\d{1,5}(?:\.\d+)?|\.\d+)(?:px|r?em|%|s|ms|deg|turn|fr|[sld]?v[hw]|vmin|vmax|ch|pt)?(?![\w-]) | var\(--[\w-]+ | [a-z][a-z-]*\( | [\s,()/*+-] | …
    | (?:none|auto|inherit|initial|normal|bold|solid|dashed|dotted|transparent|currentcolor|white|black|ease|ease-in|ease-out|ease-in-out|linear|inset|to|at|top|bottom|left|right|center|circle|ellipse
    |in|srgb|oklab|oklch|serif|sans-serif|monospace|system-ui)(?![\w-]) )*""", re.X | re.I)
KEPT = {"class", "id", "role", "type", "lang"}

# Runs before the page's own scripts. The numbers of the tags are read off and taken away before any of them can see them.
EARLY = """{
  const make = Element.prototype.attachShadow, Watch = window.IntersectionObserver, marks = window.ezMarks = new WeakMap();
  Element.prototype.attachShadow = function (how) { return make.call(this, { ...how, mode: 'open' }); };
  // What has come into view once stays, although the picture is taken from the top of the page.
  window.IntersectionObserver = class extends Watch {
    constructor(told, how) { super((all, self) => { const kept = all.filter(one => one.isIntersecting || !window.ezHold); if (kept.length) told.call(self, kept, self); }, how); }
  };
  const read = el => {
    if (el.nodeType !== 1) return;
    const mark = el.getAttribute('data-ez-tag');
    if (mark !== null) { marks.set(el, mark); el.removeAttribute('data-ez-tag'); }
    if (el.localName === 'template' && el.content) el.content.querySelectorAll('[data-ez-tag]').forEach(read);
  };
  new MutationObserver(all => { window.ezMoved = performance.now(); all.forEach(({ addedNodes }) => addedNodes.forEach(el => { read(el); el.querySelectorAll?.('[data-ez-tag], template').forEach(read); })); })
    .observe(document, { childList: true, subtree: true, attributes: true, characterData: true });
}"""

SETTLE = """async rest => {
  const pause = ms => new Promise(done => setTimeout(done, ms)), root = document.documentElement;
  const frame = () => Promise.race([new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))), pause(1000)]);
  // Loading screens, counters and typed words need their time; what never ends is left as it stands.
  const quiet = async (least, most) => {
    const from = performance.now(), going = () => document.getAnimations().some(one => one.playState === 'running' && Number.isFinite(one.effect?.getComputedTiming().endTime) && !(one.timeline instanceof (window.ScrollTimeline ?? Function)));
    await pause(least);
    while (performance.now() - Math.max(from, window.ezMoved ?? 0) < rest * .4 || going()) { if (performance.now() - from > most) return false; await pause(100); }
    return true;
  };
  await Promise.race([document.fonts.ready, pause(5000)]);
  await quiet(rest, rest * 3);
  window.ezHold = true;
  root.style.scrollBehavior = 'auto';
  // A page that scrolls inside one large part is laid out in full, as if the window did the scrolling.
  if (root.scrollHeight <= innerHeight + 4) document.querySelectorAll('body, body *').forEach(el => {
    if (!/auto|scroll/.test(getComputedStyle(el).overflowY) || el.scrollHeight < el.clientHeight + 40 || el.clientHeight < innerHeight * .6 || el.clientWidth < innerWidth * .6) return;
    for (let one = el; one && one !== root; one = one.parentElement)
      Object.entries({ height: 'auto', 'max-height': 'none', overflow: 'visible', 'scroll-snap-type': 'none' }).forEach(([name, value]) => one.style.setProperty(name, value, 'important'));
    root.style.setProperty('height', 'auto', 'important');
    root.style.setProperty('overflow', 'visible', 'important');
  });
  const end = () => Math.min(root.scrollHeight, 30000);
  for (let y = 0; y < end(); y += innerHeight * .7) { scrollTo(0, y); await frame(); await pause(60); }
  scrollTo(0, 0);
  await frame();
  const still = await quiet(rest * .4, rest * 4);
  document.getAnimations().forEach(one => { try { one.finish(); } catch { one.pause(); } });
  document.querySelectorAll('marquee').forEach(one => one.stop());
  document.querySelectorAll('video, audio').forEach(one => one.pause());
  stop();
  return still ? 'still' : 'moving';
}"""

# A form's own fields may be called "children" or "id" and hide the real ones, so those are asked of the prototype.
HELP = """
  const asked = (kind, name) => { const { get } = Object.getOwnPropertyDescriptor(kind.prototype, name); return el => get.call(el); };
  const kids = asked(Element, 'children'), nodes = asked(Node, 'childNodes'), tagOf = asked(Element, 'tagName'), over = asked(Node, 'parentElement'), shadow = asked(Element, 'shadowRoot');
  const nameOf = el => tagOf(el).toLowerCase(), inner = el => [...(shadow(el) ? shadow(el).children : []), ...kids(el)];
  const homeOf = el => over(el) ?? el.getRootNode().host;
  // An element without a box of its own is seen where the one around it is.
  const seen = el => { if (Element.prototype.checkVisibility.call(el, { opacityProperty: true, visibilityProperty: true })) return true; const css = getComputedStyle(el), home = homeOf(el); return css.display === 'contents' && css.visibility === 'visible' && !!home && seen(home); };
  const boxOf = rect => ({ x: rect.x + scrollX, y: rect.y + scrollY, w: rect.width, h: rect.height });
  // What the parts around it leave of a rectangle; a part placed freely is cut only by those it is placed in.
  const within = (el, { x, y, w, h }) => {
    let right = x + w, bottom = y + h, free = false;
    for (let one = homeOf(el); one && one !== document.body && one !== document.documentElement; one = homeOf(one)) {
      const css = getComputedStyle(one);
      if (free && css.position === 'static' && css.transform === 'none' && css.filter === 'none') continue;
      if ((css.overflowX !== 'visible' || css.overflowY !== 'visible') && !/^(inline|contents)$/.test(css.display)) {
        const edge = boxOf(one.getBoundingClientRect());
        [x, y, right, bottom] = [Math.max(x, edge.x), Math.max(y, edge.y), Math.min(right, edge.x + edge.w), Math.min(bottom, edge.y + edge.h)];
      }
      if (css.position === 'fixed') break;
      free = css.position === 'absolute';
    }
    return right > x && bottom > y ? [{ x, y, w: right - x, h: bottom - y }] : [];
  };
  const PRESSED = ['button', 'submit', 'reset'], WORDLESS = [...PRESSED, 'checkbox', 'radio', 'range', 'color', 'image', 'hidden'];
  const PICTURES = ['img', 'svg', 'canvas', 'video', 'picture'], FRAMES = ['iframe', 'embed', 'object', 'frame'], isFrame = el => FRAMES.includes(nameOf(el));
"""

# Every text a visitor can see, in the order of the page: written, made by the style sheet, on buttons, in lists to choose from.
TEXTS = "() => {" + HELP + """
  const pieces = [], all = [], fields = [], places = new Map();
  let alone = 0;
  const inline = el => /^(inline|contents|ruby)/.test(getComputedStyle(el).display);
  const flowOf = (el, narrow) => { while (over(el) && inline(el) && !(narrow && /^inline-/.test(getComputedStyle(el).display))) el = over(el); return places.get(el); };
  // What the page calls the place a text stands in: the text of that place, then the headings of its table, its list of terms or the label before it.
  const grids = new Map(), said = el => el.textContent.trim();
  const gridOf = table => {
    if (grids.has(table)) return grids.get(table);
    const rows = [...table.rows], cells = rows.map(() => []), plain = !rows.some(row => row.closest('thead') || [...row.cells].some(one => nameOf(one) === 'th'));
    rows.forEach((row, r) => [...row.cells].forEach(cell => {
      const c = cells[r].findIndex((_, at) => !cells[r][at]), left = c < 0 ? cells[r].length : c;
      range(Math.min(cell.rowSpan || rows.length, rows.length - r)).forEach(down => range(cell.colSpan).forEach(right => { cells[r + down][left + right] = cell; }));
    }));
    const heads = rows.map((row, r) => (plain ? r === 0 : !!row.closest('thead') || row.cells.length > 0 && [...row.cells].every(one => nameOf(one) === 'th')));
    grids.set(table, { rows, cells, heads, plain });
    return grids.get(table);
  };
  const range = n => [...Array(n).keys()];
  const headsOf = cell => {
    const row = cell.closest('tr'), table = cell.closest('table'), found = [];
    if (!row || !table) return found;
    const { rows, cells, heads, plain } = gridOf(table), r = rows.indexOf(row), own = range(cells[r]?.length ?? 0).filter(c => cells[r][c] === cell);
    if (!own.length) return found;
    // A line of one cell only parts the rows; the names of the columns stand above it.
    for (let up = r - 1, named = false; up >= 0 && !heads[r] && !(named && !heads[up]); up--) if (heads[up]) { found.push(...own.map(c => cells[up][c]).filter(Boolean)); named ||= new Set(cells[up]).size > 1; }
    let left = own[0] - 1;
    if (plain && new Set(cells[r]).size === 2 && left >= 0) found.push(cells[r][left]);
    if (!heads[r]) { while (left >= 0 && nameOf(cells[r][left]) !== 'th') left--; for (; left >= 0 && nameOf(cells[r][left]) === 'th'; left--) found.push(cells[r][left]); }
    return found;
  };
  const labelOf = el => {
    for (let one = el, up = 0; one && one !== document.body && up < 4; one = homeOf(one), up++) {
      const before = one.previousElementSibling, home = homeOf(one);
      if (!before) continue;
      const pair = [...nodes(home)].filter(node => node.nodeType === 1 || node.nodeType === 3 && node.data.trim()).length === 2;
      const told = /[:：]$/.test(said(before)) || pair && !/^(h[1-6]|a|button)$/.test(nameOf(before));
      return told && said(one).length <= 40 && !/^[\\d,.+%\\s]{1,5}$/.test(said(one)) && !(el.nodeType === 1 ? el : homeOf(el)).closest('button') ? [said(one), said(before)] : [];
    }
    return [];
  };
  const headingsOf = el => {
    const start = el.nodeType === 1 ? el : homeOf(el), first = start.closest('td, th, dd');
    if (!first) return labelOf(el);
    const found = [];
    for (let cell = first; cell; cell = homeOf(cell.closest('table') ?? cell)?.closest('td, th, dd')) {
      if (nameOf(cell) !== 'dd') found.push(...headsOf(cell));
      else { let one = cell; while (one && nameOf(one) !== 'dt') one = one.previousElementSibling; if (one) found.push(one); }
    }
    return [said(first), ...found.map(said)];
  };
  const add = (el, how, text, wide = --alone, near = wide) => { if (text.trim()) pieces.push({ el, how, text, wide, near }); };
  const made = (el, part) => {
    const css = getComputedStyle(el, part), mark = part === '::marker' && getComputedStyle(el).display === 'list-item' && getComputedStyle(el).listStyleType, given = mark && mark.startsWith('"') ? mark : css.content;
    if (!given || given === 'none' || given === 'normal') return;
    const text = [...given.matchAll(/"((?:\\\\.|[^"\\\\])*)"|attr\\(\\s*([\\w-]+)/g)].map(([, said, name]) => (name ? el.getAttribute(name) ?? '' : said.replace(/\\\\([0-9a-f]{1,6}) ?|\\\\(.)/gi, (_, hex, one) => (hex ? String.fromCodePoint(parseInt(hex, 16)) : one)))).join('');
    if (/^inline/.test(css.display) && css.position === 'static') add(el, part, text, flowOf(el), flowOf(el, true)); else add(el, part, text);
  };
  const visit = el => {
    const tag = nameOf(el), shown = seen(el);
    places.set(el, all.length);
    all.push(el);
    if (['script', 'style', 'noscript', 'title', 'template', 'option', 'optgroup'].includes(tag)) return;
    if (shown) {
      ['::marker', '::before'].forEach(part => made(el, part));
      if (tag === 'select') [...el.options].filter(one => el.multiple || el.size > 1 || one.selected).forEach(one => add(one, 'option', one.text)) || (el.multiple || el.size > 1) && [...el.querySelectorAll('optgroup')].forEach(one => add(one, 'label', one.label));
      else if (tag === 'input' && PRESSED.includes(el.type)) add(el, 'value', el.value);
      else if (['input', 'textarea'].includes(tag) && !WORDLESS.includes(el.type)) { if (el.value) fields.push(el); else add(el, 'placeholder', el.placeholder ?? ''); }
      else if (tag === 'img' && el.complete && !el.naturalWidth) add(el, 'alt', el.alt);
    }
    if (['select', 'textarea'].includes(tag)) return;
    [...(shadow(el) ? shadow(el).childNodes : []), ...nodes(el)].forEach(node => {
      if (node.nodeType === 1) visit(node);
      // Words of a closed part stand in no element of their own that could say so.
      else if (node.nodeType === 3 && shown && !(tag === 'details' && getComputedStyle(el, '::details-content').contentVisibility === 'hidden')) { const from = over(node) ?? el; add(node, 'text', node.data, flowOf(from), flowOf(from, true)); }
    });
    if (shown) made(el, '::after');
  };
  visit(document.documentElement);
  // The page may be read again at another width: what is covered stays covered.
  window.ezRead = { pieces, fields, all, cuts: window.ezRead?.cuts ?? [], turn: (window.ezRead?.turn ?? 0) + 1 };
  let rules = 0;
  const sheet = list => [...list].forEach(rule => { if (rule.selectorText) rules++; if (rule.cssRules?.length) sheet(rule.cssRules); });
  try { [...document.styleSheets].forEach(one => sheet(one.cssRules)); } catch { rules = null; }
  return { headings: pieces.map(({ el }) => headingsOf(el)), pieces: pieces.map(({ how, text, wide, near }) => [how, wide, near, text]), rules };
}"""

# Private letters are taken out of the page itself, so that no shadow, copy or large type in a picture can give them back.
COVER = "told => {" + HELP + """
  const other = one => (/\\d/.test(one) ? '0' : /\\p{Lu}/u.test(one) ? 'N' : /[a-z]/.test(one) ? 'n' : /[\\s\\p{P}]/u.test(one) ? one : /\\p{Script=Han}/u.test(one) ? '回' : '•');
  const { pieces, fields, cuts, turn } = window.ezRead, dots = (text, hidden) => [...text].map((one, n) => (hidden[n] !== '0' && one.trim() ? '•' : one)).join('');
  told.forEach(([i, hidden]) => {
    const { el, how, text } = pieces[i];
    if (how === 'text') {
      let at = 0;
      const out = [...text].map((one, n) => {
        const unseen = hidden[n] === '2', put = hidden[n] === '0' ? one : other(one), last = cuts.at(-1);
        if (hidden[n] !== '0') { if (last?.el === el && last.to === at && last.unseen === unseen) last.to += put.length; else cuts.push({ el, from: at, to: at + put.length, unseen }); }
        at += put.length;
        return put;
      });
      pieces[i].unseen = hidden;
      el.data = out.join('');
    } else if (how === 'value') el.value = dots(text, hidden);
    else if (how === 'option') el.text = dots(text, hidden);
    else if (['alt', 'placeholder', 'label'].includes(how)) el.setAttribute(how, dots(text, hidden));
    else {
      const name = `data-ez${how.replace('::', '-')}`, home = el.getRootNode() === document ? document.head : el.getRootNode(), style = document.createElement('style');
      el.setAttribute(name, `${turn}-${i}`);
      style.textContent = `@layer ez-bare { [${name}="${turn}-${i}"]${how} { content: "${[...dots(text, hidden)].map(one => `\\\\${one.codePointAt(0).toString(16)} `).join('')}" !important } }`;
      home.prepend(style);
    }
  });
  fields.forEach(el => { el.value = [...el.value].map(other).join(''); });
}"""

# Where every letter stands that nothing covers or blurs, no place for the others. In the page without any letters, one that makes no difference is not to be seen.
LETTERS = "() => {" + HELP + """
  const { pieces, all } = window.ezRead, NOWHERE = [0, 0, 0, 0], frosted = css => /blur\\((?!0px)/.test(css.backdropFilter ?? ''), alpha = colour => +(colour.match(/^rgba\\(.*, ([\\d.]+)\\)$/)?.[1] ?? 1);
  const sheets = all.filter(el => seen(el) && frosted(getComputedStyle(el))).map(el => ({ el, box: boxOf(el.getBoundingClientRect()), held: /fixed|sticky/.test(getComputedStyle(el).position) }));
  const veiled = (home, part) => {
    const css = getComputedStyle(home, part), blurs = css.textShadow === 'none' ? [] : css.textShadow.split(/,(?![^(]*\\))/).map(one => parseFloat(one.match(/-?[\\d.]+px/g)?.[2] ?? 0));
    if (part && (+css.opacity < .05 || css.visibility !== 'visible' || /^matrix\\(0, 0, 0, 0/.test(css.transform))) return true;
    if (css.webkitTextSecurity && css.webkitTextSecurity !== 'none') return true;
    let painted = false;
    for (let one = home; one; one = homeOf(one)) {
      const own = getComputedStyle(one), over = getComputedStyle(one, '::after');
      painted ||= own.backgroundClip.includes('text');
      if (+(own.filter.match(/blur\\(([\\d.]+)px/)?.[1] ?? 0) >= 2 || over.content !== 'none' && frosted(over) && !(parseInt(over.zIndex) < 0)) return true;
    }
    return alpha(css.webkitTextFillColor) === 0 && !painted && !(part && css.backgroundClip.includes('text')) && !blurs.some(one => one < 2);
  };
  // Under a sheet of another part. Only what stands in the window can be asked, so the page is scrolled there, twice, as a held header may lie over it once.
  const under = (home, { x, y, w, h }) => {
    const middle = [x + w / 2, y + h / 2];
    if (sheets.some(({ el, box, held }) => !el.contains(home) && !home.contains(el) && (held || home.compareDocumentPosition(el) & 4) && middle[0] > box.x && middle[0] < box.x + box.w && middle[1] > box.y && middle[1] < box.y + box.h)) return true;
    return [.5, .3].every(part => {
      if (Math.abs(middle[1] - scrollY - innerHeight * part) > innerHeight * .15) scrollTo(0, middle[1] - innerHeight * part);
      const stack = home.getRootNode().elementsFromPoint(middle[0] - scrollX, middle[1] - scrollY), own = stack.findIndex(one => one.contains(home));
      return stack.slice(0, Math.max(0, own)).some(one => { const css = getComputedStyle(one); return !home.contains(one) && +css.opacity > .95 && (alpha(css.backgroundColor) === 1 || nameOf(one) === 'img'); });
    });
  };
  const places = pieces.map(({ el, how, text }) => {
    const home = how === 'text' ? homeOf(el) : nameOf(el) === 'option' || nameOf(el) === 'optgroup' ? el.closest('select') : el;
    if (!home || home.closest('svg')) return null;
    if (veiled(home, how.startsWith('::') ? how : null)) return [...text].map(() => NOWHERE);
    if (how !== 'text') return null;
    const range = document.createRange(), shadowed = getComputedStyle(home).textShadow !== 'none';
    range.selectNodeContents(el);
    const buried = [...range.getClientRects()].map(boxOf).filter(box => box.w > 0 && box.h > 0 && under(home, box));
    let at = 0;
    return [...el.data].map(one => {
      range.setStart(el, at);
      range.setEnd(el, at += one.length);
      if (!one.trim()) return null;
      const own = boxOf(range.getBoundingClientRect()), [left] = within(el, own), lies = box => own.x + own.w / 2 > box.x && own.x + own.w / 2 < box.x + box.w && own.y + own.h / 2 > box.y && own.y + own.h / 2 < box.y + box.h;
      if (!left || left.w < Math.min(2, own.w) || left.h < 4 || buried.some(lies)) return NOWHERE;
      // A shadow shows elsewhere what is unseen here.
      return shadowed ? null : [left.x, left.y, left.x + left.w, left.y + left.h];
    });
  });
  scrollTo(0, 0);
  return places;
}"""
BARE = "on => {" + HELP + """
  [document.head, ...window.ezRead.all.flatMap(el => shadow(el) ?? [])].forEach(home => {
    home.querySelector(':scope > style[data-ez-bare]')?.remove();
    if (!on) return;
    const style = document.createElement('style'), every = ['*', '*::before', '*::after'].join();
    // Naming the first line or letter of everything would empty the drawn canvases.
    style.setAttribute('data-ez-bare', '');
    style.textContent = `@layer ez-bare { ${every} { -webkit-text-fill-color: transparent !important; background-clip: border-box !important; transition: none !important; } }`;
    home.prepend(style);
  });
  document.getAnimations().forEach(one => { try { one.finish(); } catch { one.pause(); } });
}"""

MEASURE = "() => {" + HELP + """
  const { pieces, fields, all } = window.ezRead, solids = [];
  const paints = css => css.backgroundColor !== 'rgba(0, 0, 0, 0)' || css.backgroundImage !== 'none' || css.boxShadow !== 'none'
    || ['Top', 'Right', 'Bottom', 'Left'].some(side => parseFloat(css[`border${side}Width`]) > 0 && css[`border${side}Style`] !== 'none');
  // Stands on its own although words may flow around it.
  const solid = el => { const { display } = getComputedStyle(el); return !['none', 'inline', 'contents'].includes(display) && !/^ruby/.test(display) || PICTURES.includes(nameOf(el)) || inner(el).some(solid); };
  const cutBy = (box, edge) => { const x = Math.max(box.x, edge.x), y = Math.max(box.y, edge.y); return { x, y, w: Math.max(0, Math.min(box.x + box.w, edge.x + edge.w) - x), h: Math.max(0, Math.min(box.y + box.h, edge.y + edge.h) - y) }; };
  const root = document.documentElement, OPEN = { x: 0, y: 0, w: Math.max(root.scrollWidth, innerWidth), h: Math.max(root.scrollHeight, document.body.scrollHeight) }, edgeOf = new Map(), counted = [];
  const some = ({ w, h }) => w > 0 && h > 0;
  // `edges`: what cuts off the parts that flow here, and what cuts off those placed freely.
  const walk = (el, edges, inWords) => {
    const css = getComputedStyle(el), tag = nameOf(el);
    if (['script', 'style', 'noscript', 'template'].includes(tag) || css.display === 'none' || el.closest('svg') && tag !== 'svg') return;
    const edge = css.position === 'fixed' ? OPEN : css.position === 'absolute' ? edges.free : edges.flow, whole = boxOf(el.getBoundingClientRect()), box = cutBy(whole, edge);
    if (seen(el) && some(box)) {
      counted.push(el);
      if (!inWords && tag !== 'body' && (PICTURES.includes(tag) || solid(el))) solids.push({ el, ...box });
    }
    const clips = css.overflowX !== 'visible' || css.overflowY !== 'visible', flow = clips && tag !== 'body' ? box : edge, next = { flow, free: css.position !== 'static' || css.transform !== 'none' ? flow : edges.free };
    edgeOf.set(el, flow);
    inner(el).forEach(child => walk(child, next, inWords || !solid(child)));
  };
  walk(document.body, { flow: OPEN, free: OPEN }, false);
  // Slides may lie on top of each other: what an opaque part covers at every corner is not on the page to be seen.
  const opaque = solids.filter(({ el }) => { const css = getComputedStyle(el); return css.opacity === '1' && (nameOf(el) === 'img' || /^rgb\\(/.test(css.backgroundColor)); });
  const apart = (a, b) => !a.contains(b) && !b.contains(a);
  const buried = solids.filter(({ el, x, y, w, h }) => {
    const spots = [[.5, .5], [.1, .1], [.9, .1], [.1, .9], [.9, .9]].map(([a, b]) => [x + a * w, y + b * h]), on = ([px, py], one) => px >= one.x && px <= one.x + one.w && py >= one.y && py <= one.y + one.h;
    if (!spots.every(spot => opaque.some(one => on(spot, one) && apart(one.el, el)))) return false;
    scrollTo(0, y + h / 2 - innerHeight / 2);
    return spots.every(([px, py]) => {
      const stack = document.elementsFromPoint(px - scrollX, py - scrollY), at = stack.findIndex(one => !apart(one, el) && el.contains(one));
      return at > 0 && stack.slice(0, at).some(one => apart(one, el) && opaque.some(top => top.el === one));
    });
  }).map(({ el }) => el);
  scrollTo(0, 0);
  const lost = el => buried.some(one => one.contains(el));
  const words = pieces.flatMap(({ el, how, unseen }) => {
    const home = how === 'text' && homeOf(el), edge = home && edgeOf.get(home);
    if (!edge || lost(home)) return [];
    const range = document.createRange();
    range.selectNodeContents(el);
    const letters = [...el.data].filter((one, n) => one.trim() && unseen?.[n] !== '2').length;
    return letters && some(cutBy(boxOf(range.getBoundingClientRect()), edge)) ? [[home, letters, el]] : [];
  });
  Object.assign(window.ezRead, { counted: counted.filter(el => !lost(el)), words, lost, paints });
  const visible = all.filter(el => el.isConnected && seen(el));
  return {
    empty: !words.length && !window.ezRead.counted.some(el => el !== document.body && (PICTURES.includes(nameOf(el)) || ['input', 'button', 'select', 'textarea', 'iframe', 'hr'].includes(nameOf(el)) || paints(getComputedStyle(el)))),
    frames: visible.filter(isFrame).length, fields: fields.length,
    broken: visible.filter(el => nameOf(el) === 'img' && el.complete && !el.naturalWidth).length,
    inside: visible.filter(el => el !== document.body && el !== root && /auto|scroll/.test(getComputedStyle(el).overflowY) && el.scrollHeight > el.clientHeight + 40 && el.clientHeight > 80 && nameOf(el) !== 'textarea').length,
    w: root.scrollWidth, h: Math.ceil(Math.max(root.scrollHeight, document.body.scrollHeight)),
  };
}"""

# What has to be pixelated as the page stands now, how high it is and what colour lies under it.
SPOTS = "levels => {" + HELP + """
  const { all, fields, cuts } = window.ezRead, root = document.documentElement, there = el => el.isConnected && seen(el);
  // Letters the finished page does not show come to light only where its layout or its colours are missing.
  const bare = el => ['markup', 'layout'].includes(levels?.[+homeOf(el)?.getAttribute('data-ez-part')]);
  const grounds = [root, document.body].map(el => getComputedStyle(el).backgroundColor).filter(one => /^rgb\\(/.test(one));
  return {
    rects: cuts.filter(({ el, unseen }) => el.isConnected && (!unseen || bare(el))).flatMap(({ el, from, to }) => { const range = document.createRange(), end = el.data.length; range.setStart(el, Math.min(from, end)); range.setEnd(el, Math.min(to, end)); return [...range.getClientRects()].flatMap(rect => within(el, boxOf(rect))); }),
    frames: all.filter(el => isFrame(el) && there(el)).map(el => boxOf(el.getBoundingClientRect())), fields: fields.filter(there).map(el => boxOf(el.getBoundingClientRect())),
    h: Math.ceil(Math.max(root.scrollHeight, document.body.scrollHeight)), ground: (grounds[0] ?? 'rgb(255, 255, 255)').match(/\\d+/g).slice(0, 3).map(Number),
  };
}"""

# The parts one below another that the page is made of; every element learns to which it belongs, the frame around them to the first.
PARTS = "([tallest, layout, most]) => {" + HELP + """
  const { all, counted, words, lost, paints } = window.ezRead, page = Math.min(tallest, document.documentElement.scrollHeight), aside = [], spans = new Map(), body = document.body, ofLayout = new RegExp(layout);
  const LANDMARKS = ['header', 'nav', 'section', 'article', 'footer', 'aside', 'form', 'table'];
  const joined = boxes => { const x = Math.min(...boxes.map(one => one.x)), y = Math.min(...boxes.map(one => one.y)); return { x, y, w: Math.max(...boxes.map(one => one.x + one.w)) - x, h: Math.max(...boxes.map(one => one.y + one.h)) - y }; };
  const spanOf = el => {
    if (!spans.has(el)) { const own = boxOf(el.getBoundingClientRect()), within = own.w > 0 && own.h > 0 ? [] : inner(el).map(spanOf).filter(Boolean); spans.set(el, own.w > 0 && own.h > 0 ? own : within.length ? joined(within) : null); }
    return spans.get(el);
  };
  const alive = el => seen(el) || inner(el).some(alive);
  const isPart = el => { const box = spanOf(el); return box && box.w >= 2 && box.h >= 2 && box.x < innerWidth && box.x + box.w > 0 && box.y < tallest && box.y + box.h > 0 && alive(el) && !lost(el); };
  const isLandmark = el => LANDMARKS.includes(nameOf(el)), loose = el => shadow(el) || [...nodes(el)].some(node => node.nodeType === 3 && node.data.trim());
  const split = (el, whole) => {
    const own = [...kids(el)], parts = own.filter(isPart);
    if (loose(el) || !parts.length || isLandmark(el)) return [el];
    const css = getComputedStyle(el), stacked = /^(block|flow-root|contents)$/.test(css.display) || css.display === 'flex' && css.flexDirection.startsWith('column');
    if (parts.length === 1 ? isLandmark(parts[0]) && !whole : !whole && nameOf(el) !== 'main' && parts.filter(isLandmark).length < 2 && !(nameOf(el) === 'div' && stacked && spanOf(el).h > .6 * page && page > 1600)) return [el];
    const found = parts.length === 1 ? split(parts[0], whole) : parts.flatMap(one => split(one, false));
    if (found.length === 1 && el !== body) return [el];
    aside.push(...own.filter(one => !isPart(one)));
    return found;
  };
  const holds = el => counted.some(one => el.contains(one) && (PICTURES.includes(nameOf(one)) || isFrame(one) || paints(getComputedStyle(one)))) || words.some(([home]) => el.contains(home));
  const nameFor = el => `${nameOf(el)} ${el.getAttribute('class') ?? ''}`, high = group => joined(group.els.map(spanOf)).h;
  let groups = [];
  // Small things go with what follows them; a ground of its own or a good height makes a part.
  split(body, true).forEach(el => {
    const own = holds(el) && (isLandmark(el) || paints(getComputedStyle(el)) || spanOf(el).h >= 160), last = groups.at(-1);
    if (last && !last.whole) { last.els.push(el); last.whole = own; last.name = null; } else groups.push({ els: [el], whole: own, name: nameFor(el) });
  });
  if (groups.length > 1 && !groups.at(-1).els.some(holds)) { const { els } = groups.pop(); groups.at(-1).els.push(...els); }
  const alike = (a, b) => a.name !== null && a.name === b.name, join = i => groups.splice(i, 2, { els: [...groups[i].els, ...groups[i + 1].els], whole: true, name: alike(groups[i], groups[i + 1]) ? groups[i].name : null });
  for (let i = 0; i < groups.length - 1;) if (alike(groups[i], groups[i + 1]) && high(groups[i]) + high(groups[i + 1]) <= 700) join(i); else i++;
  while (groups.length > most) { const cost = groups.slice(1).map((one, i) => high(groups[i]) + high(one) + (alike(groups[i], one) ? 0 : 1e6)); join(cost.indexOf(Math.min(...cost))); }
  aside.forEach(el => { const home = groups.find(({ els }) => el.compareDocumentPosition(els[0]) & 4) ?? groups.at(-1); (home.aside ??= []).push(el); });
  const partOf = new Map(), deep = (el, paint) => { paint(el); inner(el).forEach(one => deep(one, paint)); };
  const told = new Set(words.map(([home]) => home)), silent = new Set(window.ezRead.pieces.filter(({ el, how }) => how === 'text' && !told.has(homeOf(el))).map(({ el }) => homeOf(el)));
  const place = (el, k, there) => deep(el, one => { partOf.set(one, k); one.setAttribute('data-ez-part', k); one.setAttribute('data-ez-seen', ['option', 'optgroup'].includes(nameOf(one)) ? 'yes' : !there || !alive(one) || lost(one) ? 'none' : seen(one) && !silent.has(one) ? 'yes' : 'no'); });
  groups.forEach(({ els, aside = [] }, k) => { els.forEach(el => place(el, k, true)); aside.forEach(el => place(el, k, false)); });
  [document.documentElement, body, ...all.filter(el => body.contains(el))].forEach(el => { if (!partOf.has(el)) { partOf.set(el, 0); el.setAttribute('data-ez-part', 0); el.setAttribute('data-ez-seen', 'yes'); } });
  const pictured = counted.filter(el => PICTURES.includes(nameOf(el)) || getComputedStyle(el).backgroundImage.includes('url(')), linked = counted.filter(el => nameOf(el) === 'a' && el.getAttribute('href') !== null);
  window.ezParts = groups.map(({ els }) => els);
  return groups.map(({ els, name }, k) => {
    const mine = list => list.filter(el => partOf.get(el) === k && el.getAttribute('data-ez-seen') !== 'none'), has = said => els.some(el => el.matches(said) || el.querySelector(said)), first = els.length === 1 || name !== null ? els[0] : null, tag = first && nameOf(first);
    return {
      tag, marks: els.map(el => [nameOf(el), +(window.ezMarks.get(el) ?? -1)]), many: els.length,
      kind: ['header', 'nav', 'footer'].includes(tag) ? tag : has('h1') ? 'title' : has('form') ? 'form' : has('table') ? 'table' : 'part',
      count: { elements: mine(counted).length, letters: words.reduce((sum, [home, n]) => sum + (mine([home]).length ? n : 0), 0), pictures: mine(pictured).length, links: mine(linked).length },
      // What scripts have written onto the elements themselves counts as a style of theirs too.
      styled: [...new Set(mine(all).filter(el => el !== document.documentElement).flatMap(el => [...el.style ?? []].map(name => (ofLayout.test(name) ? 1 : 2))))],
      shots: mine(pictured).filter(el => el !== body).map(el => boxOf(el.getBoundingClientRect())).filter(({ w, h }) => w >= 8 && h >= 8).sort((a, b) => b.w * b.h - a.w * a.h).slice(0, 8),
    };
  });
}"""

# The rules that style something to be seen here, asked of the browser itself, and in which parts.
MATCHES = "([rules, hidden]) => {" + HELP + """
  const holds = { media: said => matchMedia(said).matches, supports: said => CSS.supports(said), layer: () => true };
  return rules.map(([said, when]) => {
    if (!when.every(([kind, asked]) => holds[kind]?.(asked))) return [];
    // A part made by the style sheet belongs to the element it is made for.
    const plain = said.replace(/(^|[\\s,>+~(])::?(?:before|after|marker|placeholder|first-line|first-letter)\\b/g, '$1*').replace(/::?(?:before|after|marker|placeholder|first-line|first-letter)\\b/g, '');
    try { return [...new Set([...document.querySelectorAll(plain)].filter(el => hidden || seen(el)).map(el => +(el.getAttribute('data-ez-part') ?? 0)))]; } catch { return []; }
  });
}"""

# The markup of every part as events in the order of the file: a tag by its number, words, an end, lines without anything to tell.
WRITTEN = "() => {" + HELP + """
  // The page itself holds letters of the same width in place of what is covered.
  const said = new Map(window.ezRead.pieces.map(({ el, told }) => [el, told])), known = new Set(window.ezRead.words.map(([, , node]) => node)), breaks = said => (said.match(/\\n/g) ?? []).length;
  return window.ezParts.map(els => {
    const out = [];
    let last = -1;
    const visit = node => {
      if (node.nodeType === 3) return out.push(['words', known.has(node) ? said.get(node) : !node.data.trim() ? node.data : node.data.replace(/[^\\s](?:.*[^\\s])?/g, '…')]);
      if (node.nodeType === 8) return out.push(['skip', breaks(node.data)]);
      const mark = node.nodeType === 1 ? +(window.ezMarks.get(node) ?? -1) : -1;
      // The browser adds parts the file leaves out, such as a table's body; what a script has moved is out of its line.
      if (mark < 0) return node.nodeType === 1 ? [...kids(node)].forEach(visit) : undefined;
      if (mark <= last) return;
      last = mark;
      out.push(['tag', mark, seen(node)]);
      if (['script', 'style', 'svg', 'template', 'noscript', 'textarea', 'select'].includes(nameOf(node))) out.push(['words', '…'], ['skip', breaks(node.textContent)]);
      else nodes(node).forEach(visit);
      out.push(['end', nameOf(node)]);
    };
    els.forEach((el, i) => { if (i) out.push(['gap', 0]); visit(el); });
    return out;
  });
}"""

# Takes the page back to an earlier moment. Important rules of the first layer win over every other rule of the page, so of its own only important inline ones have to be taken out.
BACK = "([levels, layout]) => {" + HELP + """
  const { all } = window.ezRead, ofLayout = new RegExp(layout), known = new Set(getComputedStyle(document.body)), kept = window.ezBack ??= [];
  for (const name in document.body.style) known.add(name.replace(/^webkit/, 'Webkit').replace(/[A-Z]/g, one => `-${one.toLowerCase()}`));
  const every = said => `${said}, ${said}::before, ${said}::after, ${said}::marker, ${said}::placeholder, ${said}::first-line, ${said}::first-letter`;
  const rulesOf = (k, stage) => {
    const mine = `[data-ez-part="${k}"]`, own = all.filter(el => el.getAttribute('data-ez-part') === String(k)), css = [];
    if (!stage) return [`${mine} { display: none !important; }`];
    if (stage === 'pictures') return css;
    if (stage === 'look') own.forEach((el, i) => ['', '::before', '::after'].forEach(part => {
      const ground = getComputedStyle(el, part || null).backgroundImage;
      if (!ground.includes('url(')) return;
      el.setAttribute('data-ez-ground', i);
      css.push(`${mine}[data-ez-ground="${i}"]${part} { background-image: ${ground.replace(/url\\((?:"(?:[^"\\\\]|\\\\.)*"|[^)]*)\\)/g, 'none')} !important; }`);
    }));
    else {
      const gone = stage === 'markup' ? ['all'] : [...known].filter(name => name !== 'all' && !name.startsWith('--') && !ofLayout.test(name) && name !== 'visibility' && CSS.supports(name, 'revert'));
      css.push(`${every(mine)} { ${gone.map(name => `${name}: revert !important;`).join(' ')} }`);
      // What cannot be seen on the finished page stays unseen while its styles are missing.
      css.push(`${mine}[data-ez-seen="yes"] { visibility: visible !important; }`, `${mine}:not([data-ez-seen="yes"]) { visibility: hidden !important; }`);
      if (stage === 'markup') css.push(`${mine}[data-ez-seen="none"] { display: none !important; }`, `${mine}:is(td, th) { padding: 1px !important; }`);
      own.filter(el => (el.getAttribute('style') ?? '').includes('important')).forEach(el => (stage === 'markup' ? el.removeAttribute('style') : [...el.style].forEach(name => ofLayout.test(name) || el.style.removeProperty(name))));
    }
    css.push(`${mine}${mine}${mine}:is(${[...PICTURES, 'svg *', ...FRAMES].join()}) { ${stage === 'markup' ? 'display: none' : 'visibility: hidden'} !important; }`);
    return css;
  };
  levels.forEach((stage, k) => { if (kept[k]?.stage !== stage) kept[k] = { stage, css: rulesOf(k, stage) }; });
  const css = kept.flatMap(({ css }) => css);
  [document.head, ...all.flatMap(el => shadow(el) ?? [])].forEach(home => {
    let style = home.querySelector(':scope > style[data-ez-back]') ?? document.createElement('style');
    if (!style.isConnected) { style.setAttribute('data-ez-back', ''); home.prepend(style); }
    style.textContent = `@layer ez-bare { ${css.join('\\n')} }`;
  });
}"""

# Where part `k` stands now, and the room its layout keeps: padding, and the gaps between neighbours in a row or grid.
STANDS = "k => {" + HELP + """
  const els = window.ezParts[k], some = ({ w, h }) => w > 0 && h > 0, room = [], count = css => [css.rowGap, css.columnGap].map(one => parseFloat(one) || 0);
  const spansOf = el => { const own = boxOf(el.getBoundingClientRect()); return some(own) ? [own] : inner(el).flatMap(spansOf); };
  const boxes = els.flatMap(spansOf), x = Math.min(...boxes.map(one => one.x)), y = Math.min(...boxes.map(one => one.y));
  const deep = el => [el, ...inner(el).flatMap(deep)], inside = els.flatMap(deep).filter(seen).map(el => ({ el, css: getComputedStyle(el), ...boxOf(el.getBoundingClientRect()) })).filter(some).sort((a, b) => b.w * b.h - a.w * a.h);
  const sides = css => ['Top', 'Right', 'Bottom', 'Left'].map(side => parseFloat(css[`padding${side}`]));
  inside.filter(({ css }) => sides(css).some(one => one >= 4) && css.display !== 'inline').slice(0, 8).forEach(({ css, x, y, w, h }) => {
    const [top, right, bottom, left] = sides(css);
    [[x, y, w, top], [x, y + h - bottom, w, bottom], [x, y + top, left, h - top - bottom], [x + w - right, y + top, right, h - top - bottom]].forEach(one => one[2] >= 4 && one[3] >= 4 && room.push(['padding', ...one.map(Math.round)]));
  });
  inside.filter(({ el, css }) => /flex|grid/.test(css.display) && count(css).some(one => one >= 4) && kids(el).length > 1).slice(0, 6).forEach(({ el, css, x, w }) => {
    const [down, across] = count(css), near = (a, b) => Math.abs(a - b) < 2, items = [...kids(el)].filter(seen).map(one => boxOf(one.getBoundingClientRect())).filter(some);
    items.slice(1).forEach((b, i) => {
      const a = items[i], bottom = Math.max(...items.filter(one => one.y < a.y + a.h && one.y + one.h > a.y).map(one => one.y + one.h));
      if (across >= 4 && near(b.x - a.x - a.w, across)) room.push(['gap', ...[a.x + a.w, Math.min(a.y, b.y), across, Math.max(a.y + a.h, b.y + b.h) - Math.min(a.y, b.y)].map(Math.round)]);
      else if (down >= 4 && near(b.y - bottom, down)) room.push(['gap', ...[x, bottom, w, down].map(Math.round)]);
    });
  });
  return { box: boxes.length ? [x, y, Math.max(...boxes.map(one => one.x + one.w)) - x, Math.max(...boxes.map(one => one.y + one.h)) - y].map(Math.round) : [0, 0, 0, 0], room: room.slice(0, 48) };
}"""


class Refused(Exception):
    """The page cannot be read; the message tells the user why."""


class Tags(html.parser.HTMLParser):
    """Where every tag stands in the file, and the page with its start tags numbered."""
    RAW = {"title", "textarea", "iframe", "noembed", "noframes", "noscript", "xmp"}

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.tags, self.ends, self.raw = [], collections.Counter(), None
        starts, cuts = [0], []
        for found in re.finditer("\n", text):
            starts.append(found.end())
        self.at = lambda: starts[self.getpos()[0] - 1] + self.getpos()[1]
        self.cuts = cuts
        self.feed(text)
        parts = [text[a:b] for a, b in zip([0, *cuts], [*cuts, len(text)])]
        # A part closed in the file itself could not be looked into.
        self.numbered = re.sub(r"""(<template\b[^>]*\bshadowrootmode\s*=\s*["']?)closed""", r"\1open", parts[0] + "".join(f' data-ez-tag="{i}"{part}' for i, part in enumerate(parts[1:])), flags=re.I)

    def handle_starttag(self, tag, attrs):
        if self.raw:
            return
        whole = self.get_starttag_text()
        self.cuts.append(self.at() + 1 + len(re.match(r"[^\s/>]*", whole[1:])[0]))
        self.tags.append((self.getpos()[0], tag, attrs, whole.count("\n")))
        self.raw = tag if tag in self.RAW else None

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        self.ends[self.getpos()[0], tag] += 1
        self.raw = None if tag == self.raw else self.raw


STRING = r""""(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?"""
STYLE_TOKENS = re.compile(rf"(/\*.*?(?:\*/|$))|(url\(\s*(?:{STRING}|(?:\\.|[^)\\])*)\s*\)?)|({STRING})|([{{}};])|[^{{}};/\"'u]+|.", re.S | re.I)


def rules_in(text, line):
    """The rules of a style sheet in its order: what each selects, under which conditions, and its pieces with their lines and stages; comments, addresses and strings left out."""
    rules, around, raw, told, start = [], [], "", "", None
    for token in STYLE_TOKENS.finditer(text):
        said, (comment, address, string, mark) = token[0], token.groups()
        if not mark:
            if not comment:
                if start is None and said.strip():
                    start = line + said[:len(said) - len(said.lstrip())].count("\n")
                raw, told = raw + said, told + ("url(…)" if address else "“…”" if string else said)
            line += said.count("\n")
            continue
        raw, told, rule = raw.strip(), " ".join(told.split()), around[-1] if around else {"selector": None, "when": [], "parts": None}
        if mark == "{":
            condition = re.match(r"@([\w-]+)\s*(.*)", raw, re.S)
            inner = {"selector": rule["selector"], "when": rule["when"] + [[condition[1].lower(), condition[2]]]} if condition else {
                "when": rule["when"], "selector": raw if rule["selector"] is None else raw.replace("&", f":is({rule['selector']})") if "&" in raw else f":is({rule['selector']}) {raw}"}
            around.append(inner | {"parts": [[start or line, told + " {", 0]]})
            rules.append(around[-1])
        elif rule["selector"] and ":" in raw:
            rule["parts"].append([start, told + ";", 1 if re.match(LAYOUT, raw.partition(":")[0].strip().lower()) else 2])
        if mark == "}" and around:
            around.pop()["parts"].append([line, "}", 0])
        raw, told, start = "", "", None
    return [rule for rule in rules if rule["selector"] and any(stage for *_, stage in rule["parts"])]


def read_text(raw):
    """The file's letters, by its mark, its own word for it, or what fits, as a browser decides."""
    declared = re.search(rb"""<meta[^>]+charset\s*=\s*["']?\s*([\w-]+)""", raw[:2048], re.I)
    names = ["utf-8-sig"] if raw[:3] == codecs.BOM_UTF8 else ["utf-16"] if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE) else [declared[1].decode().lower() if declared else "utf-8", "utf-8", "cp950"]
    for name in names:
        try:
            return raw.decode({"big5": "big5hkscs", "gb2312": "gb18030", "gbk": "gb18030", "iso-8859-1": "cp1252"}.get(name, name))
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def pixelated(image, box, most=1000):
    """Blocks grow with the type, so that large letters do not show through."""
    x, y, w, h = box["x"] - 2, box["y"] - 1, box["w"] + 4, box["h"] + 2
    area = tuple(round(side) for side in (max(0, x), max(0, y), min(image.width, x + w), min(image.height, y + h)))
    if area[2] > area[0] and area[3] > area[1]:
        part, size = image.crop(area), max(10, min(most, .4 * min(w, h)))
        image.paste(part.resize((max(1, round(part.width / size)), max(1, round(part.height / size))), Image.BOX).resize(part.size, Image.NEAREST), area)


def photo(tab, w, h):
    return Image.open(io.BytesIO(tab.screenshot(full_page=True, clip={"x": 0, "y": 0, "width": w, "height": h}))).convert("RGB")


def shot(tab, w, h, spots):
    image = photo(tab, w, h)
    for box in spots["rects"]:
        pixelated(image, box)
    for box in spots["frames"] + spots["fields"]:
        pixelated(image, box, 40)
    return image


def unseen_in(tab):
    """Which letters of which text a visitor cannot see: cut off, without colour, or under something else."""
    places, h = tab.evaluate(LETTERS), min(max(tab.evaluate(SPOTS)["h"], 800), TALLEST)
    clear = np.asarray(photo(tab, WIDE, h), int)
    tab.evaluate(BARE, True)
    ink = np.abs(clear - np.asarray(photo(tab, WIDE, h), int)).max(2) > 6
    tab.evaluate(BARE, False)
    sums = np.pad(ink.cumsum(0).cumsum(1), ((1, 0), (1, 0)))

    def unseen(box):
        if box is None or box[1] >= h:
            return False
        (x0, x1), (y0, y1) = ((min(max(math.floor(a), 0), most), min(max(math.ceil(b), 0), most)) for a, b, most in ((box[0], box[2], WIDE), (box[1], box[3], h)))
        return bool(sums[y1, x1] - sums[y0, x1] - sums[y1, x0] + sums[y0, x0] == 0)
    return [[unseen(box) for box in one or []] for one in places]


def encoded(image):
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def tiles(image):
    return [encoded(image.crop((0, top, image.width, min(image.height, top + TILE)))) for top in range(0, image.height, TILE)]


UNSEEN = "\u00ad\u200b\u200c\u200d\u2060\ufeff"


def letters_of(word):
    """The word however it is spaced: a line may end within it."""
    return re.compile(rf"[\s{UNSEEN}]*".join(re.escape(one) for one in word if not one.isspace()), re.I)


def covered_in(texts, hide, show, headings=()):
    """Which letters of which text are private. What flows together is read as one, once with and once without the parts set in a box of their own."""
    hidden = [[named and not one.isspace() for one in text] for (*_, text), named in itertools.zip_longest(texts, (any(map(is_label, heads[1:])) and not is_label(heads[0]) for heads in headings), fillvalue=False)]
    for level in (0, 1):
        said, places = [], []
        for spots in flowing(texts, level):
            letters = []
            for i, n in spots:
                one = texts[i][2][n]
                if one not in UNSEEN and not (one.isspace() and letters and letters[-1][0] == " "):
                    letters.append((" " if one.isspace() else one, i, n))
            said.append("".join(one for one, *_ in letters))
            places.append([spot for _, *spot in letters])
        for text, spots, masked in zip(said, places, masked_words(said)):
            for one, kept, (i, n) in zip(text, masked, spots):
                hidden[i][n] |= one != kept
    # A name may be set in two lines or cells, so words to hide are looked for in the page as a whole.
    for words, cover, flows in ((show, False, flowing(texts, 0)), (hide, True, [[(i, n) for i, piece in enumerate(texts) for n in range(len(piece[2]))]])):
        for spots, text in ((spots, "".join(texts[i][2][n] for i, n in spots)) for spots in flows):
            for found in (found for word in words if word.strip() for found in letters_of(word).finditer(text)):
                for i, n in spots[found.start():found.end()]:
                    hidden[i][n] = cover
    return hidden


def flowing(texts, level):
    flows = collections.OrderedDict()
    for i, piece in enumerate(texts):
        flows.setdefault(piece[level], []).extend((i, n) for n in range(len(piece[2])))
    return flows.values()


def told_styles(rules, named):
    """The style lines with private words covered; sizes and colours are numbers that tell nothing."""
    out, rules = [], [OWN_VALUE.sub(lambda found: found[0] if PLAIN_VALUE.fullmatch(found[2]) else f"{found[1]}…", text) for text in rules]
    for text, masked in zip(rules, masked_words([MEASURES.sub(lambda found: "x" * len(found[0]), text) for text in rules])):
        kept = list(masked)
        for found in MEASURES.finditer(text):
            kept[slice(*found.span())] = found[0]
        out.append(named("".join(kept))[:LONGEST])
    return out


def told_as(text, hidden):
    return "".join("•" if covered and not one.isspace() else one for one, covered in zip(text, hidden))


def opened(browser, path, tags, **screen):
    """The page as a double click shows it, brought to rest, with nothing private left in it, and what stands where."""
    context = browser.new_context(bypass_csp=True, **screen)
    context.add_init_script(EARLY)
    tab, uri, lost, sheets = context.new_page(), path.resolve().as_uri(), {"image": set(), "stylesheet": set(), "script": set(), "font": set()}, []
    tab.on("requestfailed", lambda one: one.resource_type in lost and one.failure != "net::ERR_ABORTED" and lost[one.resource_type].add(one.url))
    tab.route(uri, lambda route: route.fulfill(body=tags.numbered, content_type="text/html; charset=utf-8"))
    try:
        tab.goto(uri, wait_until="load", timeout=min(30000, PATIENCE))
    except TimeoutError:
        pass
    except Error:
        raise Refused(f"瀏覽器打不開這個檔案：{path}，請確認它能正常打開") from None
    try:
        tab.wait_for_function("() => true", timeout=5000)
        try:
            tab.wait_for_load_state("networkidle", timeout=10000)
        except TimeoutError:
            pass
        moving = tab.wait_for_function(SETTLE, arg=REST, timeout=PATIENCE).json_value() == "moving"
    except TimeoutError:
        raise Refused(f"網頁一直在忙或一直重新整理，停不下來：{path}，請先拿掉這段程式") from None
    tools = context.new_cdp_session(tab)
    # From here on nothing of the page's own can move or write any more.
    tools.send("Emulation.setScriptExecutionDisabled", {"value": True})
    if tab.url.partition("#")[0] != uri:
        raise Refused(f"網頁一打開就自己換到別的網頁：{path}，請改給最後看到的那一頁")
    # The browser also opens style files that a page beside them may not look into.
    tools.on("CSS.styleSheetAdded", lambda found: sheets.append(found["header"]))
    tools.send("DOM.enable")
    tools.send("CSS.enable")
    media = {**{line: dict(attrs).get("media") for line, tag, attrs, _ in tags.tags if tag == "style"}, **dict(tab.evaluate("() => [...document.querySelectorAll('link[rel~=stylesheet i]')].map(one => [one.href, one.media])"))}
    rules = []
    # The browser tells of them in any order.
    for sheet in sorted(sheets, key=lambda one: (not one["isInline"], one["sourceURL"], one["startLine"], one["startColumn"])):
        if sheet["origin"] != "regular" or sheet["disabled"]:
            continue
        inline, found = sheet["isInline"], tools.send("CSS.getStyleSheetText", {"styleSheetId": sheet["styleSheetId"]})["text"].replace("\r\n", "\n")
        written = rules_in(found, sheet["startLine"] + 1 if inline else 1)
        by_script = not inline and sheet["sourceURL"] in ("", uri)
        asked = media.get(sheet["startLine"] + 1 if inline else sheet["sourceURL"])
        rules += [rule | {"when": [["media", asked], *rule["when"]] if asked else rule["when"], "by_script": by_script, "place": (sheet["sourceURL"], sheet["startLine"], sheet["startColumn"], n)} for n, rule in enumerate(written)]
    return tab, tab.evaluate(TEXTS) | {"lost": len(lost.pop("image")), "unread": sum(map(len, lost.values())), "moving": moving, "sheets": rules}


def covered_page(tab, read, words, unseen=()):
    hidden = covered_in([piece[1:] for piece in read["pieces"]], *words, read["headings"])
    flows = {read["pieces"][i][1] for i, letters in enumerate(hidden) if any(letters)}
    marks = [[1 if private else 2 if n < len(dark) and dark[n] else 0 for n, private in enumerate(letters)] for letters, dark in itertools.zip_longest(hidden, unseen, fillvalue=())]
    tab.evaluate(COVER, [[i, "".join(map(str, letters))] for i, letters in enumerate(marks) if any(letters)])
    tab.evaluate("told => told.forEach(([i, said]) => { window.ezRead.pieces[i].told = said; })", [[i, told_as(piece[3], letters)] for i, (piece, letters) in enumerate(zip(read["pieces"], marks))])
    seen = tab.evaluate(MEASURE)
    return seen, len(flows) + seen["fields"]


def colours_of(image):
    """The colours that cover most of the page, near-equal ones joined."""
    small = image.resize((160, max(1, round(image.height * 160 / image.width)))).quantize(24).convert("RGB")
    kept = []
    for _, colour in sorted(small.getcolors(), reverse=True):
        if all(sum((a - b) ** 2 for a, b in zip(colour, other)) > 700 for other in kept):
            kept.append(colour)
    return ["#{:02x}{:02x}{:02x}".format(*colour) for colour in kept[:MOST_COLOURS]]


def written(tag, attrs, covered):
    """The start tag without anything a visitor would not see: other values become …."""
    out = [tag]
    for name, value in attrs:
        if name.startswith(("on", "data-")) or not re.fullmatch(r"[a-z][\w:.-]*", name, re.A):
            continue
        plain = name in KEPT or name == "href" and (value or "").startswith("#")
        out.append(name if value is None else f'{name}="{covered(value) if plain else "…"}"')
    return "<" + " ".join(out) + ">"


def name_of(tag, attrs, covered):
    """What an inspector calls an element: its tag with its classes, or else its id."""
    return tag + ("".join("." + covered(one) for one in (attrs.get("class") or "").split()[:3]) or "".join("#" + covered(one) for one in (attrs.get("id") or "").split()[:1]))


def lines_of(events, tags, covered):
    """The lines of the file that hold a part, each with what belongs to the part, and the first and last of them."""
    rows, line, ends = {}, None, tags.ends.copy()
    for kind, said, *_ in events:
        if kind == "tag":
            line, tag, attrs, more = tags.tags[said]
            rows[line] = rows.get(line, "") + written(tag, attrs, covered)
            line += more
        elif kind == "words" and line:
            for n, text in enumerate(said.replace("\t", "  ").replace("&", "&amp;").replace("<", "&lt;").split("\n")):
                line += n > 0
                rows[line] = rows.get(line, "") + text
        elif kind == "skip" and line:
            line += said
        elif kind == "end" and ends[line, said]:
            ends[line, said] -= 1
            rows[line] = rows.get(line, "") + f"</{said}>"
    whole = [[at, text if len(text) <= LONGEST else text[:LONGEST] + "…"] for at, text in ((at, text.rstrip()) for at, text in sorted(rows.items()))]
    while whole and not whole[-1][1]:
        whole.pop()
    return whole[:MOST_LINES], [whole[0][0], whole[-1][0]] if whole else None


def differences(before, after):
    """The rectangles in which the later picture of the page is another one, each with that picture; past its end a page goes on in its ground colour."""
    tall = max(before[0].height, after[0].height)
    first, second = (np.concatenate([np.asarray(image), np.full((tall - image.height, image.width, 3), ground, np.uint8)]) for image, ground in (before, after))
    other = (first != second).any(2)
    rows, out = np.flatnonzero(other.any(1)), []
    for band in np.split(rows, np.flatnonzero(np.diff(rows) > 48) + 1) if len(rows) else []:
        top, end, columns = int(band[0]), int(band[-1]) + 1, np.flatnonzero(other[band[0]:band[-1] + 1].any(0))
        left, right = int(columns[0]), int(columns[-1]) + 1
        out.append([left, top, right - left, end - top, encoded(Image.fromarray(second[top:end, left:right]))])
    return out


def states_of(tab, full, parts):
    """The page at every step on the way, photographed while it is taken back from its finished state to an empty window. A part begins one step
    after the one above it, so several are under way at once. Only what the page has rules or pictures for is a step."""
    levels = ["pictures"] * len(parts)

    def pictured():
        spots = tab.evaluate(SPOTS, levels)
        return shot(tab, WIDE, min(max(spots["h"], 800), TALLEST), spots), spots["ground"], min(spots["h"], TALLEST)

    steps = []
    for k, part in enumerate(parts):
        stages = [stage for stage, there in (("markup", True), ("layout", 1 in part["styled"]), ("look", 2 in part["styled"]), ("pictures", part["count"]["pictures"])) if there]
        # Without rules for its look, a part that is laid out lacks nothing but its pictures.
        steps += [(k + n, k, stage, "look" if before == "layout" and 2 not in part["styled"] else before) for n, (before, stage) in enumerate(zip([None, *stages], stages))]
    out, now = [], (full, *pictured()[1:])
    for _, k, stage, before in sorted(steps, key=lambda step: (-step[0], step[1])):
        stands = [tab.evaluate(STANDS, i) if level else None for i, level in enumerate(levels)]
        levels[k] = before
        tab.evaluate(BACK, [levels, LAYOUT])
        earlier = pictured() if any(levels) else (Image.new("RGB", (WIDE, 800), "white"), [255, 255, 255], 800)
        patches = differences(earlier[:2], now[:2])
        if patches or now[2] != earlier[2]:
            out.insert(0, {"part": k, "stage": stage, "h": now[2], "ground": "#{:02x}{:02x}{:02x}".format(*now[1]), "boxes": [one and one["box"] for one in stands], "room": stands[k]["room"] if stage == "layout" else [], "patches": patches})
        now = earlier
    for k in range(len(parts)):
        first = next((state for state in out if state["part"] == k), None)
        # Pictures that stand alone come with their markup.
        if first and first["stage"] == "pictures":
            first["stage"] = "markup"
    return out


def read_page(path, hide=(), show=()):
    path = pathlib.Path(path)
    if not path.is_file():
        raise Refused(f"找不到檔案：{path}，請檢查路徑和檔名")
    if path.suffix.lower() not in (".html", ".htm"):
        raise Refused(f"這不是網頁檔：{path}，請給 .html 檔")
    raw = path.read_bytes()
    markup = read_text(raw).replace("\r\n", "\n").replace("\r", "\n")
    tags = Tags(markup)
    # A page may print the place it was opened from.
    hide = [*hide, *(said for one in (path.resolve(), path.resolve().parent) for said in (one.as_uri(), one.as_uri().removeprefix("file://"), one.as_posix(), str(one)))]
    words = hide, show

    @functools.cache
    def covered(text):
        return told_as(text, covered_in([[0, 0, text]], *words)[0])

    def named(text):
        """Only the words to hide: a colour code looks like a number."""
        for word in filter(str.strip, hide):
            text = letters_of(word).sub(lambda found: "•" * len(found[0]), text)
        return text

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-gpu", "--disable-lcd-text"])
        try:
            tab, read = opened(browser, path, tags, viewport={"width": WIDE, "height": 800})
            seen, hidden = covered_page(tab, read, words, unseen_in(tab))
            if seen["empty"]:
                raise Refused(f"網頁是空的：{path}，打開後看不到任何內容")
            h = min(seen["h"], TALLEST)
            full = shot(tab, WIDE, h, tab.evaluate(SPOTS))
            parts, sheets = tab.evaluate(PARTS, [TALLEST, LAYOUT, MOST_PARTS]), read["sheets"]
            asked = [[rule["selector"], rule["when"]] for rule in sheets]
            matched, events = tab.evaluate(MATCHES, [asked, False]), tab.evaluate(WRITTEN)
            wide_rules = {rule["place"] for rule, where in zip(sheets, tab.evaluate(MATCHES, [asked, True])) if where}
            for k, part in enumerate(parts):
                part["styled"] += [stage for rule, where in zip(sheets, matched) if k in where for *_, stage in rule["parts"]]
            states = states_of(tab, full, parts)
            if not states:
                raise Refused(f"網頁是空的：{path}，打開後看不到任何內容")
            pocket, read_small = opened(browser, path, tags, viewport={"width": PHONE_WIDE, "height": 844}, is_mobile=True, has_touch=True)
            covered_page(pocket, read_small, words)
            asked = [[rule["selector"], rule["when"]] for rule in read_small["sheets"]]
            narrow_rules = {rule["place"] for rule, where in zip(read_small["sheets"], pocket.evaluate(MATCHES, [asked, True])) if where} - wide_rules

            def narrow(w, most, least=0):
                """A page that says nothing about phones is laid out wide and shown smaller there."""
                wide, spots = max(w, pocket.evaluate("innerWidth")), pocket.evaluate(SPOTS)
                image = shot(pocket, wide, max(least, min(spots["h"], most * wide // w)), spots)
                return image.resize((w, round(image.height * w / wide)), Image.LANCZOS) if wide > w else image

            phone, between = narrow(PHONE_WIDE, PHONE_TALLEST), []
            for w in NARROWER:
                pocket.set_viewport_size({"width": w, "height": 844})
                pocket.evaluate("() => document.getAnimations().forEach(one => { try { one.finish(); } catch { one.pause(); } })")
                # Another width may show what no other does.
                covered_page(pocket, pocket.evaluate(TEXTS), words)
                between.append([w, encoded(narrow(w, NARROW_TALL))])
        except Error:
            raise Refused(f"瀏覽器讀這個網頁讀到一半就停了：{path}，請確認它能正常打開") from None
        finally:
            browser.close()

    sections, rules, places = [], [], {}
    for k, (part, told) in enumerate(zip(parts, events)):
        source, lines = lines_of(told, tags, covered)
        own = [rule["parts"] for rule, where in zip(sheets, matched) if k in where and not rule["by_script"]]
        for kind, mark, *seen_there in told:
            style = dict(tags.tags[mark][2]).get("style") if kind == "tag" and seen_there[0] else None
            own += [[[line, "element.style {" if text == "x {" else text, stage] for line, text, stage in rule["parts"]] for rule in rules_in(f"x{{{style}}}", tags.tags[mark][0])] if style else []
        for one in own:
            if id(one) not in places:
                places[id(one)] = len(rules)
                rules.append(one)
        names = list(dict.fromkeys(name_of(tag, dict(tags.tags[mark][2]) if mark >= 0 else {}, covered) for tag, mark in part["marks"]))
        sections.append({"kind": part["kind"], "name": names[0] if part["tag"] else " + ".join(names[:2]) + " …" * (len(names) > 2), "many": part["many"] if part["tag"] else 1, "lines": lines, "source": source, "rules": sorted((places[id(one)] for one in own), key=lambda i: rules[i][0][0]),
                         "count": part["count"], "shots": [[round(box[side]) for side in "xywh"] for box in part["shots"]]})
    said = iter(told_styles([text for rule in rules for _, text, _ in rule], named))
    unwritten, broken = sum(section["lines"] is None for section in sections), max(seen["broken"], read["lost"])
    missing = [said for said, true in ((f"第 {TALLEST} 點以下的頁面", seen["h"] > TALLEST), (f"第 {WIDE} 點以右的頁面", seen["w"] > WIDE + 40),
                                       (f"{seen['inside']} 個要在裡面捲動的區塊（只有開頭）", seen["inside"]), (f"{seen['frames']} 個內嵌的頁面（已模糊）", seen["frames"]),
                                       (f"{broken} 張讀不到的圖片", broken), (f"{read['unread']} 個讀不到的樣式、程式或字型檔", read["unread"]), ("一直在動的部分（停在某一刻的樣子）", read["moving"]),
                                       (f"{unwritten} 個區塊的原始碼（檔案裡找不到對應的標記）", unwritten), ("由程式加上的樣式規則", any(where and rule["by_script"] for rule, where in zip(sheets, matched)))) if true]
    data = {"page": {"w": WIDE, "h": h, "lines": markup.count("\n") + (not markup.endswith("\n")), "bytes": len(raw), "cut": seen["h"] > TALLEST},
            "full": {"h": TILE, "tiles": tiles(full)}, "phone": {"w": PHONE_WIDE, "h": phone.height, "tile": TILE, "tiles": tiles(phone), "rules": len(narrow_rules)}, "narrower": between,
            "sections": sections, "states": states, "rules": [[[line, next(said), stage] for line, _, stage in rule] for rule in rules], "colours": colours_of(full),
            "total": {**{key: sum(part["count"][key] for part in parts) for key in ("elements", "letters", "pictures", "links")}, "sections": sum(section["many"] for section in sections), "rules": read["rules"], "hidden": hidden}}
    return data, missing
