() => {
  // a11y-audit scan: automated WCAG 2.2 checks on the current page. Pass it unchanged. Read-only, except the
  // focus checks at the end (they move focus, then restore scroll). window.__a11yOptions = { focus: false } skips them.
  // `why` values are short codes; scripts/render_a11y_report.py turns them into sentences.
  const T0 = performance.now(), D = document, O = window.__a11yOptions || {}, R = {}, ERR = [];
  let truncated = false;
  const cs = (e, p) => getComputedStyle(e, p), norm = s => String(s || '').replace(/\s+/g, ' ').trim();
  const esc = s => (window.CSS && CSS.escape ? CSS.escape(s) : String(s).replace(/[^\w-]/g, '\\$&'));
  const uniq = s => { try { return D.querySelectorAll(s).length === 1; } catch (x) { return false; } };
  const sel = e => {  // the same in all three collectors, so an element has one selector across the report
    if (e.id && uniq('#' + esc(e.id))) return '#' + esc(e.id);
    const parts = [];
    for (let el = e; el && el.nodeType === 1; el = el.parentElement) {
      if (el !== e && el.id && uniq('#' + esc(el.id))) { parts.unshift('#' + esc(el.id)); break; }
      const tid = el.getAttribute('data-testid'), par = el.parentElement;
      let p = el.localName;
      if (tid) p += '[data-testid="' + tid.replace(/"/g, '\\"') + '"]';
      if (par) {  // its position too, unless its tag or its test id already tells it from its siblings
        const sib = [...par.children].filter(c => c.localName === el.localName);
        if (sib.length > 1 && (!tid || sib.some(c => c !== el && c.getAttribute('data-testid') === tid))) p += ':nth-of-type(' + (sib.indexOf(el) + 1) + ')';
      }
      parts.unshift(p);
      if (el.localName === 'body' || ((tid || parts.length >= 6) && uniq(parts.join(' > ')))) break;
    }
    return parts.join(' > ');
  };
  const snip = e => (e === D.documentElement ? e.outerHTML.slice(0, e.outerHTML.indexOf('>') + 1) : norm(e.outerHTML)).slice(0, 200);
  const rule = id => R[id] || (R[id] = { f: [], r: [], nf: 0, nr: 0, p: 0 });
  const put = (l, e, data, why) => { if (l.length < 20) { const n = { selector: sel(e), snippet: snip(e) }; if (data) n.data = data; if (why) n.why = why; l.push(n); } };
  const fail = (id, e, d, w) => { const r = rule(id); r.nf++; put(r.f, e, d, w); };
  const rev = (id, e, d, w) => { const r = rule(id); r.nr++; put(r.r, e, d, w); };
  const ok = (id, n = 1) => { rule(id).p += n; };
  const run = (id, fn) => { try { rule(id); fn(); } catch (x) { delete R[id]; ERR.push({ rule: id, message: String((x && x.message) || x).slice(0, 200) }); } };
  const shown = e => e.getClientRects().length > 0 && cs(e).visibility !== 'hidden';
  const ah = e => !!e.closest('[aria-hidden="true"]'), vis = e => !ah(e) && shown(e);
  const roleOf = e => (e.getAttribute('role') || '').trim().toLowerCase().split(/\s+/)[0];
  const $$ = s => [...D.querySelectorAll(s)], roles = l => l.split(' ').map(r => '[role=' + r + ']').join(', ');

  // simplified accessible name: see references/wcag-map.md
  const pseudo = (e, w) => { const c = cs(e, w).content; if (!c || c[0] !== '"') return ''; const t = c.slice(1, -1); return /^[\uE000-\uF8FF\s]*$/.test(t) ? '' : t; };
  const textOf = (e, d = 0) => {
    let out = pseudo(e, '::before');
    for (const c of e.childNodes) {
      if (c.nodeType === 3) { out += c.data; continue; }
      if (c.nodeType !== 1 || d > 20) continue;
      const s = cs(c), tag = c.localName, al = norm(c.getAttribute('aria-label'));
      if (c.getAttribute('aria-hidden') === 'true' || c.hidden || s.display === 'none' || s.visibility === 'hidden') continue;
      const sp = s.display.startsWith('inline') ? '' : ' ';
      if (al) out += ' ' + al + ' ';
      else if (tag === 'img' || tag === 'area' || (tag === 'input' && c.type === 'image')) out += ' ' + (c.getAttribute('alt') || '') + ' ';
      else if (tag === 'svg') { const t = c.querySelector('title'); out += ' ' + (t ? t.textContent : '') + ' '; }
      else if (/^(input|select|textarea)$/.test(tag)) out += ' ';
      else out += sp + textOf(c, d + 1) + sp;
    }
    return out + pseudo(e, '::after');
  };
  const NFC = /^(button|link|menuitem|menuitemcheckbox|menuitemradio|tab|option|checkbox|radio|switch|treeitem|cell|gridcell|columnheader|rowheader|heading|tooltip|row)$/;
  const nameOf = e => {
    const lb = e.getAttribute('aria-labelledby');
    if (lb) { const t = norm(lb.trim().split(/\s+/).map(i => D.getElementById(i)).filter(Boolean).map(n => n.getAttribute('aria-label') || textOf(n)).join(' ')); if (t) return [t, 'aria-labelledby']; }
    const al = norm(e.getAttribute('aria-label'));
    if (al) return [al, 'aria-label'];
    const tag = e.localName, type = (e.getAttribute('type') || '').toLowerCase(), at = a => norm(e.getAttribute(a));
    if (tag === 'img' || tag === 'area' || (tag === 'input' && type === 'image')) {
      if (e.hasAttribute('alt') && (tag !== 'input' || at('alt'))) return [at('alt'), 'alt'];
    } else if (tag === 'input' && /^(submit|reset|button)$/.test(type)) {
      if (at('value')) return [at('value'), 'value'];
      if (type !== 'button') return [type === 'submit' ? 'Submit' : 'Reset', 'default'];
    } else if (/^(input|select|textarea|meter|progress|output)$/.test(tag)) {
      const t = norm([...(e.labels || [])].map(l => textOf(l)).join(' '));
      if (t) return [t, 'label'];
    } else if (tag === 'svg') {
      const t = e.querySelector(':scope > title');
      if (t && norm(t.textContent)) return [norm(t.textContent), 'title-element'];
    } else if (tag === 'button' || tag === 'a' || tag === 'summary' || NFC.test(roleOf(e))) {
      const t = norm(textOf(e));
      if (t) return [t, 'content'];
    }
    if (at('title')) return [at('title'), 'title'];
    if ((tag === 'input' || tag === 'textarea') && at('placeholder')) return [at('placeholder'), 'placeholder'];
    return ['', null];
  };

  run('image-alt', () => $$('img, input[type=image i], area[href], svg[role=img], [role=img]:not(svg):not(img)').forEach(e => {
    const tag = e.localName, r = roleOf(e);
    if (ah(e) || (tag === 'img' && (r === 'none' || r === 'presentation')) || (tag !== 'area' && !shown(e))) return;
    const [n, src] = nameOf(e);
    n || (tag === 'img' && src === 'alt') ? ok('image-alt') : fail('image-alt', e, null, tag === 'img' ? 'no-alt' : 'no-name');
  }));
  run('label', () => $$('input:not([type=hidden i]):not([type=submit i]):not([type=reset i]):not([type=button i]):not([type=image i]), select, textarea, ' + roles('textbox combobox checkbox radio switch slider spinbutton listbox searchbox')).forEach(e => {
    if (!vis(e)) return;
    const [n, src] = nameOf(e);
    !n ? fail('label', e, null, 'no-name') : src === 'placeholder' ? rev('label', e, null, 'placeholder-only') : ok('label');
  }));
  const named = (id, s, skip) => run(id, () => $$(s).forEach(e => { if (vis(e) && !(skip && skip(e))) nameOf(e)[0] ? ok(id) : fail(id, e, null, 'no-name'); }));
  named('button-name', 'button, [role=button], input[type=submit i], input[type=reset i], input[type=button i]');
  named('link-name', 'a[href], [role=link]', e => e.localName === 'a' && roleOf(e) && roleOf(e) !== 'link');
  named('frame-title', 'iframe, frame');

  // colour contrast, WCAG 2.x relative luminance
  const cv = D.createElement('canvas'); cv.width = cv.height = 1;
  const g2 = cv.getContext('2d', { willReadFrequently: true }), CC = new Map();
  const rgba = s => {
    if (CC.has(s)) return CC.get(s);
    let v = null;
    const m = /^rgba?\(([^)]+)\)$/.exec(s || '');
    if (m) { const p = m[1].split(/[\s,/]+/).filter(Boolean).map(x => (x.endsWith('%') ? parseFloat(x) / 100 : parseFloat(x))); v = [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; }
    else if (g2 && s) {  // other colour syntaxes: let the browser convert to sRGB
      g2.fillStyle = '#010203'; g2.fillStyle = s;
      if (g2.fillStyle !== '#010203' || s === '#010203') { g2.clearRect(0, 0, 1, 1); g2.fillRect(0, 0, 1, 1); const d = g2.getImageData(0, 0, 1, 1).data; v = [d[0], d[1], d[2], d[3] / 255]; }
    }
    CC.set(s, v);
    return v;
  };
  const lin = c => ((c /= 255) <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
  const lum = c => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const blend = (t, b) => [0, 1, 2].map(i => t[i] * t[3] + b[i] * (1 - t[3])).concat(1);
  const hex = c => '#' + c.slice(0, 3).map(v => Math.round(v).toString(16).padStart(2, '0')).join('');
  const darkCanvas = matchMedia('(prefers-color-scheme: dark)').matches && /dark/.test(cs(D.documentElement).colorScheme || '');
  const bgOf = e => {
    let list = null, why = null;
    const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
    if (x >= 0 && y >= 0 && x < innerWidth && y < innerHeight && cs(e).pointerEvents !== 'none') {
      const st = D.elementsFromPoint(x, y), i = st.indexOf(e);
      if (i >= 0) list = st.slice(i);  // what is painted under the text, positioned layers included
    }
    if (!list) { list = []; for (let n = e; n; n = n.parentElement) list.push(n); }
    const layers = [];
    for (const n of list) {
      const s = cs(n);
      if (s.backgroundImage && s.backgroundImage !== 'none') { why = 'bg-image'; break; }
      const c = rgba(s.backgroundColor);
      if (c && c[3] > 0) { layers.push(c); if (c[3] >= 1) break; }
    }
    if (!why && darkCanvas && (!layers.length || layers[layers.length - 1][3] < 1)) why = 'bg-scheme';
    let bg = [255, 255, 255, 1];
    for (let k = layers.length - 1; k >= 0; k--) bg = blend(layers[k], bg);
    return [bg, why];
  };
  run('color-contrast', () => {
    const seen = new Set(), w = D.createTreeWalker(D.body || D.documentElement, NodeFilter.SHOW_TEXT);
    let t, k = 0;
    while ((t = w.nextNode())) {
      const e = t.parentElement;
      if (!e || seen.has(e) || !t.data.trim()) continue;
      seen.add(e);
      if (/^(script|style|noscript|template|option|title)$/.test(e.localName) || e.closest('select, svg')) continue;
      if (++k > 2000) { truncated = true; break; }
      const s = cs(e);
      if (s.visibility === 'hidden' || !e.getClientRects().length) continue;
      const rc = e.getBoundingClientRect();
      if (rc.width <= 1 || rc.height <= 1 || e.closest(':disabled, [aria-disabled="true"]')) continue;  // visually hidden or inactive
      const fg0 = rgba(s.color);
      if (!fg0 || fg0[3] === 0) continue;
      const px = parseFloat(s.fontSize), bold = (parseInt(s.fontWeight, 10) || 400) >= 700, large = px >= 24 || (bold && px >= 18.66), req = large ? 3 : 4.5;
      let op = 1;
      for (let n = e; n && op > 0; n = n.parentElement) op *= parseFloat(cs(n).opacity);
      const [bg, bw] = bgOf(e), fg = blend([fg0[0], fg0[1], fg0[2], fg0[3] * op], bg), raw = ratio(fg, bg);
      const data = { ratio: Math.floor(raw * 100) / 100, required: req, fg: hex(fg), bg: hex(bg), font_px: Math.round(px * 10) / 10, bold, large };
      if (bw) rev('color-contrast', e, data, bw);
      else if (raw >= req) ok('color-contrast');
      else if (op < 1) rev('color-contrast', e, data, 'opacity');
      else if (s.textShadow && s.textShadow !== 'none') rev('color-contrast', e, data, 'text-shadow');
      else fail('color-contrast', e, data);
    }
  });

  const H = D.documentElement, lang = norm(H.getAttribute('lang') || H.getAttribute('xml:lang'));
  run('document-title', () => (norm(D.title) ? ok('document-title') : fail('document-title', H, null, 'no-title')));
  run('html-has-lang', () => (lang ? ok('html-has-lang') : fail('html-has-lang', H, null, 'no-lang')));
  run('html-lang-valid', () => { if (lang) /^([a-z]{2,3}|[a-z]{5,8}|[ix])(-[a-z0-9]{1,8})*$/i.test(lang) ? ok('html-lang-valid') : fail('html-lang-valid', H, { lang }); });
  run('meta-viewport', () => $$('meta[name=viewport i]').forEach(m => {
    const c = (m.getAttribute('content') || '').toLowerCase(), us = /user-scalable\s*=\s*(no|0)\b/.test(c), mx = /maximum-scale\s*=\s*([\d.]+)/.exec(c);
    us || (mx && parseFloat(mx[1]) < 2) ? fail('meta-viewport', m, { content: c.slice(0, 120) }, us ? 'zoom-disabled' : 'max-scale') : ok('meta-viewport');
  }));

  const FOC = 'a[href], area[href], button, input:not([type=hidden i]), select, textarea, iframe, summary, [tabindex], [contenteditable]:not([contenteditable=false i]), audio[controls], video[controls]';
  const tabbable = e => !e.matches(':disabled') && !e.closest('[inert]') && shown(e) && !(parseInt(e.getAttribute('tabindex'), 10) < 0);
  run('aria-hidden-focus', () => {
    const seen = new Set();
    $$('[aria-hidden="true"]').forEach(h => [h, ...h.querySelectorAll(FOC)].forEach(e => {
      if (seen.has(e) || !e.matches(FOC)) return;
      seen.add(e);
      tabbable(e) ? fail('aria-hidden-focus', e, null, 'hidden-focusable') : ok('aria-hidden-focus');
    }));
  });
  const ROLES = new Set(('alert alertdialog application article banner blockquote button caption cell checkbox code columnheader combobox comment complementary ' +
    'contentinfo definition deletion dialog directory document emphasis feed figure form generic grid gridcell group heading image img insertion link list listbox ' +
    'listitem log main mark marquee math menu menubar menuitem menuitemcheckbox menuitemradio meter navigation none note option paragraph presentation progressbar ' +
    'radio radiogroup region row rowgroup rowheader scrollbar search searchbox separator slider spinbutton status strong subscript suggestion superscript switch ' +
    'tab table tablist tabpanel term textbox time timer toolbar tooltip tree treegrid treeitem').split(' '));
  run('aria-roles', () => $$('[role]').forEach(e => {
    const t = e.getAttribute('role').trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (!t.length) return;
    t.some(r => ROLES.has(r) || /^(doc|graphics)-/.test(r)) ? ok('aria-roles')
      : fail('aria-roles', e, { role: t.join(' ') }, /^(command|composite|input|landmark|range|roletype|section|sectionhead|select|structure|widget|window)$/.test(t[0]) ? 'abstract-role' : 'unknown-role');
  }));
  const ATTRS = new Set(('activedescendant atomic autocomplete braillelabel brailleroledescription busy checked colcount colindex colindextext colspan controls ' +
    'current describedby description details disabled dropeffect errormessage expanded flowto grabbed haspopup hidden invalid keyshortcuts label labelledby level ' +
    'live modal multiline multiselectable orientation owns placeholder posinset pressed readonly relevant required roledescription rowcount rowindex rowindextext ' +
    'rowspan selected setsize sort valuemax valuemin valuenow valuetext').split(' '));
  run('aria-valid-attr', () => {
    let k = 0;
    for (const e of D.querySelectorAll('*')) {
      if (++k > 6000) { truncated = true; break; }
      for (const a of e.attributes) if (a.name.startsWith('aria-')) ATTRS.has(a.name.slice(5)) ? ok('aria-valid-attr') : fail('aria-valid-attr', e, { attribute: a.name });
    }
  });
  run('aria-reference', () => $$('[aria-labelledby], [aria-describedby], [aria-controls], label[for]').forEach(e => {
    for (const at of ['aria-labelledby', 'aria-describedby', 'aria-controls', 'for']) {
      const v = (e.getAttribute(at) || '').trim();
      if (!v || (at === 'for' && e.localName !== 'label')) continue;
      for (const id of v.split(/\s+/)) {
        const n = D.querySelectorAll('#' + esc(id)).length;
        n === 1 ? ok('aria-reference') : rev('aria-reference', e, { attribute: at, id, matches: n }, n ? 'duplicate-id' : 'missing-id');
      }
    }
  }));
  const words = s => norm(String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' '));
  run('label-content-name-mismatch', () => $$('button, a[href], ' + roles('button link menuitem tab checkbox radio switch option')).forEach(e => {
    if ((!e.hasAttribute('aria-label') && !e.hasAttribute('aria-labelledby')) || !vis(e)) return;
    const v = words(textOf(e)), [n, src] = nameOf(e);
    if (v.replace(/\s/g, '').length < 2 || (src !== 'aria-label' && src !== 'aria-labelledby')) return;
    words(n).includes(v) ? ok('label-content-name-mismatch') : fail('label-content-name-mismatch', e, { visible: norm(textOf(e)).slice(0, 80), name: n.slice(0, 80) });
  }));
  run('bypass', () => {
    const any = s => $$(s).some(vis);
    const skip = $$('a[href^="#"]').some(a => {
      let id = a.getAttribute('href').slice(1);
      try { id = decodeURIComponent(id); } catch (x) { /* keep it raw */ }
      return id && (D.getElementById(id) || D.getElementsByName(id).length);
    });
    any('main, [role=main]') || any('h1, h2, h3, h4, h5, h6, [role=heading]') || skip ? ok('bypass') : fail('bypass', H, null, 'no-bypass');
  });

  // target size (2.5.8): 24 x 24 CSS px, or the spacing exception
  const exempt = e => {
    const s = cs(e), tag = e.localName;
    if ((tag === 'select' || (tag === 'input' && /^(checkbox|radio|range|color|date|time|datetime-local|month|week|file)$/.test(e.type))) && s.appearance !== 'none') return true;  // user agent control
    if ((tag === 'a' || roleOf(e) === 'link') && s.display.startsWith('inline')) { const p = e.parentElement; return !!p && norm(p.textContent).length > norm(e.textContent).length + 10; }  // inline in text
    return false;
  };
  run('target-size', () => {
    const T = $$('a[href], button, input:not([type=hidden i]), select, textarea, summary, [tabindex]:not([tabindex^="-"]), ' + roles('button link checkbox radio switch tab menuitem option'))
      .filter(e => !e.matches(':disabled') && vis(e)).map(e => ({ e, r: e.getBoundingClientRect() })).filter(t => t.r.width > 0 && t.r.height > 0);
    if (T.length > 400) { truncated = true; T.length = 400; }
    const small = new Set(T.filter(t => (t.r.width < 24 || t.r.height < 24) && !exempt(t.e)));
    const cen = r => [r.left + r.width / 2, r.top + r.height / 2];
    const hits = (c, r) => { const dx = Math.max(r.left - c[0], 0, c[0] - r.right), dy = Math.max(r.top - c[1], 0, c[1] - r.bottom); return dx * dx + dy * dy < 144; };
    ok('target-size', T.length - small.size);
    for (const t of small) {
      const c = cen(t.r);
      const near = T.find(o => o !== t && !o.e.contains(t.e) && !t.e.contains(o.e) && (hits(c, o.r) || (small.has(o) && Math.hypot(c[0] - cen(o.r)[0], c[1] - cen(o.r)[1]) < 24)));
      near ? fail('target-size', t.e, { width: Math.round(t.r.width * 10) / 10, height: Math.round(t.r.height * 10) / 10, near: sel(near.e) }, 'too-close') : ok('target-size');
    }
  });
  run('tabindex', () => $$('[tabindex]').forEach(e => (parseInt(e.getAttribute('tabindex'), 10) > 0 ? rev('tabindex', e, { tabindex: e.getAttribute('tabindex') }, 'positive-tabindex') : ok('tabindex'))));
  run('heading-order', () => {
    const lv = e => parseInt(e.getAttribute('aria-level'), 10) || (/^h[1-6]$/.test(e.localName) ? +e.localName[1] : 2);
    const hs = $$('h1, h2, h3, h4, h5, h6, [role=heading]').filter(vis);
    if (hs.length && !hs.some(e => lv(e) === 1)) rev('heading-order', hs[0], { level: lv(hs[0]) }, 'no-h1');
    let prev = 0;
    for (const e of hs) { const l = lv(e); prev && l > prev + 1 ? rev('heading-order', e, { level: l, previous: prev }, 'skipped-level') : ok('heading-order'); prev = l; }
  });
  run('autoplay-media', () => $$('video[autoplay], audio[autoplay]').forEach(e => {
    !e.muted && !(e.duration <= 3) ? rev('autoplay-media', e, { duration: isFinite(e.duration) ? Math.round(e.duration) : null }, 'autoplay-sound') : ok('autoplay-media');
  }));
  const INTER = 'a[href], button, input, select, textarea, summary, label, details, [tabindex], [contenteditable], ' + roles('button link checkbox radio switch tab menuitem menuitemcheckbox menuitemradio option treeitem slider combobox textbox');
  run('pointer-only', () => {
    let k = 0;
    for (const e of D.querySelectorAll('body *')) {
      if (++k > 4000) { truncated = true; break; }
      if (/^(option|path|use|br)$/.test(e.localName) || cs(e).cursor !== 'pointer') continue;
      if (e.closest(INTER)) { if (e.matches(INTER)) ok('pointer-only'); continue; }
      const p = e.parentElement;
      if ((p && cs(p).cursor === 'pointer' && !p.closest(INTER)) || !vis(e)) continue;  // outermost only
      rev('pointer-only', e, null, 'pointer-cursor');
    }
  });

  // focus checks: last, because they move focus
  if (O.focus !== false) {
    const sx = scrollX, sy = scrollY, before = D.activeElement;
    const P = ['outlineStyle', 'outlineWidth', 'outlineColor', 'boxShadow', 'borderTopColor', 'borderBottomColor', 'borderTopWidth', 'borderBottomWidth', 'backgroundColor', 'color', 'textDecorationLine'];
    const snap = e => { const s = cs(e); return P.map(p => s[p]).join('|'); };
    const cover = (e, r) => {
      if (r.bottom <= 0 || r.right <= 0 || r.top >= innerHeight || r.left >= innerWidth) return null;
      let by = null;
      for (const [a, b] of [[0.5, 0.5], [0.1, 0.1], [0.9, 0.1], [0.1, 0.9], [0.9, 0.9]]) {
        const x = r.left + r.width * a, y = r.top + r.height * b;
        if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) continue;
        const t = D.elementFromPoint(x, y);
        if (!t || t === e || e.contains(t) || t.contains(e)) return undefined;
        by = t;
      }
      for (let n = by; n; n = n.parentElement) { const p = cs(n).position; if (p === 'fixed' || p === 'sticky') return n; }
      return undefined;
    };
    try {
      rule('focus-visible'); rule('focus-obscured');
      const F = $$(FOC).filter(e => e.localName !== 'iframe' && tabbable(e) && !ah(e));
      if (F.length > 60) truncated = true;
      if (D.activeElement && D.activeElement.blur) D.activeElement.blur();
      for (const e of F.slice(0, 60)) {
        const p = e.parentElement, b1 = snap(e), b2 = p ? snap(p) : '';
        try { e.focus({ preventScroll: false, focusVisible: true }); } catch (x) { e.focus(); }
        if (D.activeElement !== e) continue;
        if (snap(e) !== b1 || (p && snap(p) !== b2)) ok('focus-visible');
        else if (e.matches(':focus-visible')) rev('focus-visible', e, null, 'no-focus-change');  // else: :focus-visible styles cannot be judged here
        const by = cover(e, e.getBoundingClientRect());
        by === undefined ? ok('focus-obscured') : rev('focus-obscured', e, by ? { by: sel(by) } : null, by ? 'covered' : 'offscreen');
        e.blur();
      }
    } catch (x) {
      delete R['focus-visible']; delete R['focus-obscured'];
      ERR.push({ rule: 'focus-visible', message: String((x && x.message) || x).slice(0, 200) });
    }
    scrollTo(sx, sy);
    if (before && before !== D.body && before.focus) { try { before.focus({ preventScroll: true }); } catch (x) { /* ignore */ } }
  }

  const results = [];
  for (const [id, r] of Object.entries(R)) {
    if (r.nf) results.push({ rule: id, outcome: 'fail', count: r.nf, nodes: r.f });
    if (r.nr) results.push({ rule: id, outcome: 'review', count: r.nr, nodes: r.r });
    results.push({ rule: id, outcome: 'pass', count: r.p, nodes: [] });
  }
  return {
    collector: 'a11y-scan', version: 1, url: location.href, title: D.title, lang, viewport: { w: innerWidth, h: innerHeight }, ua: navigator.userAgent,
    hidden: D.visibilityState === 'hidden', truncated, focus_checked: O.focus !== false, elapsed_ms: Math.round(performance.now() - T0), errors: ERR, results
  };
}
