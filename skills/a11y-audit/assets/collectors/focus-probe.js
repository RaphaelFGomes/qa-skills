() => {
  // a11y-audit focus probe, for the keyboard walk. Evaluate it once per page, before the first Tab: it
  // records how every focusable element looks unfocused. Then, after each real Tab key press, evaluate
  // `() => window.__a11yFocus.info()` and keep the object it returns. Read-only.
  const D = document;
  if (!window.__a11yFocus) {
    const FOC = 'a[href], area[href], button, input:not([type=hidden i]), select, textarea, iframe, summary, [tabindex], [contenteditable]:not([contenteditable=false i]), audio[controls], video[controls]';
    const PROPS = ['outlineStyle', 'outlineWidth', 'outlineColor', 'boxShadow', 'borderTopColor', 'borderBottomColor', 'borderTopWidth', 'borderBottomWidth', 'backgroundColor', 'color', 'textDecorationLine'];
    const norm = s => String(s || '').replace(/\s+/g, ' ').trim();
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
    const snap = e => { const s = getComputedStyle(e); return PROPS.map(p => s[p]).join('|'); };
    const live = e => !e.matches(':disabled') && !e.closest('[inert]') && !e.closest('[aria-hidden="true"]') &&
      e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden' && !(parseInt(e.getAttribute('tabindex'), 10) < 0);
    const radioStop = e => {  // only one radio button per group is in the Tab order: the checked one, else the first
      if (e.localName !== 'input' || e.type !== 'radio' || !e.name) return true;
      const group = [...D.querySelectorAll('input[type=radio i]')].filter(r => r.name === e.name && r.form === e.form && live(r));
      const on = group.find(r => r.checked);
      return on ? on === e : group[0] === e;
    };
    const list = [...D.querySelectorAll(FOC)].filter(e => live(e) && radioStop(e)).slice(0, 300);
    const base = new WeakMap();
    list.forEach(e => base.set(e, [snap(e), e.parentElement ? snap(e.parentElement) : '']));
    const roleOf = e => e.getAttribute('role') || { a: 'link', area: 'link', button: 'button', select: 'combobox', textarea: 'textbox', summary: 'button', iframe: 'iframe' }[e.localName] ||
      (e.localName === 'input' ? { checkbox: 'checkbox', radio: 'radio', range: 'slider', submit: 'button', reset: 'button', button: 'button', image: 'button' }[e.type] || 'textbox' : e.localName);
    const nameOf = e => norm(e.getAttribute('aria-label') ||
      (e.getAttribute('aria-labelledby') || '').split(/\s+/).map(i => (D.getElementById(i) || {}).textContent || '').join(' ') ||
      e.innerText || e.value || e.getAttribute('alt') || e.getAttribute('title') || '').slice(0, 80);
    const cover = (e, r) => {
      if (r.bottom <= 0 || r.right <= 0 || r.top >= innerHeight || r.left >= innerWidth) return null;
      const pts = [[0.5, 0.5], [0.1, 0.1], [0.9, 0.1], [0.1, 0.9], [0.9, 0.9]].map(([a, b]) => [r.left + r.width * a, r.top + r.height * b])
        .filter(([x, y]) => x >= 0 && y >= 0 && x < innerWidth && y < innerHeight);
      let by = null;
      for (const [x, y] of pts) {
        const t = D.elementFromPoint(x, y);
        if (!t || t === e || e.contains(t) || t.contains(e)) return undefined;
        by = t;
      }
      for (let n = by; n; n = n.parentElement) { const p = getComputedStyle(n).position; if (p === 'fixed' || p === 'sticky') return n; }
      return undefined;
    };
    window.__a11yFocus = {
      focusables: list.map(sel),
      info() {
        let e = D.activeElement;
        while (e && e.shadowRoot && e.shadowRoot.activeElement) e = e.shadowRoot.activeElement;
        if (!e || e === D.body || e === D.documentElement) return { is_body: true, selector: null };
        const r = e.getBoundingClientRect(), b = base.get(e), by = cover(e, r);
        let fv = null;
        try { fv = e.matches(':focus-visible'); } catch (x) { /* older browser */ }
        return {
          is_body: false, selector: sel(e), snippet: e.outerHTML.replace(/\s+/g, ' ').trim().slice(0, 200), role: roleOf(e), name: nameOf(e),
          rect: { x: Math.round(r.left + scrollX), y: Math.round(r.top + scrollY), w: Math.round(r.width), h: Math.round(r.height) },
          indicator: b ? snap(e) !== b[0] || (!!e.parentElement && snap(e.parentElement) !== b[1]) : null, focus_visible: fv,
          obscured: by !== undefined, obscured_by: by ? sel(by) : null,
          in_viewport: r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth, tabindex: e.getAttribute('tabindex')
        };
      }
    };
  }
  return { probe: 'focus', installed: true, url: location.href, hidden: D.visibilityState === 'hidden', viewport: { w: innerWidth, h: innerHeight }, focusables: window.__a11yFocus.focusables };
}
