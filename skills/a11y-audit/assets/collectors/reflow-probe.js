() => {
  // a11y-audit reflow probe (WCAG 1.4.10). Run it after the viewport was resized to 320 CSS px wide;
  // the agent restores the viewport afterwards. Read-only.
  const D = document, de = D.documentElement, W = de.clientWidth;
  const sw = Math.max(de.scrollWidth, D.body ? D.body.scrollWidth : 0);
  const TWO_D = 'table, pre, canvas, svg, video, iframe, object, embed, map, [role=grid], [role=treegrid], [role=application], [role=img]';
  const esc = s => (window.CSS && CSS.escape ? CSS.escape(s) : String(s).replace(/[^\w-]/g, '\\$&'));
  const uniq = s => { try { return D.querySelectorAll(s).length === 1; } catch (x) { return false; } };
  const sel = e => {
    if (e.id && uniq('#' + esc(e.id))) return '#' + esc(e.id);
    const parts = [];
    for (let el = e, i = 0; el && el.nodeType === 1 && i < 6; el = el.parentElement, i++) {
      if (el !== e && el.id && uniq('#' + esc(el.id))) { parts.unshift('#' + esc(el.id)); break; }
      let p = el.localName;
      if (el.parentElement) {
        const sib = [...el.parentElement.children].filter(c => c.localName === el.localName);
        if (sib.length > 1) p += ':nth-of-type(' + (sib.indexOf(el) + 1) + ')';
      }
      parts.unshift(p);
      if (el.localName === 'body') break;
    }
    return parts.join(' > ');
  };
  const offenders = [];
  if (sw > W + 1 && D.body) {
    const found = [];
    for (const e of D.body.querySelectorAll('*')) {
      const r = e.getBoundingClientRect();
      if (r.width === 0 || r.right <= W + 1 || found.some(o => o.contains(e))) continue;
      const s = getComputedStyle(e);
      if (s.visibility === 'hidden' || s.position === 'fixed') continue;
      let clipped = false;  // a scrolling or clipping ancestor keeps it out of the page's own scroll
      for (let p = e.parentElement; p && p !== D.body; p = p.parentElement) {
        if (getComputedStyle(p).overflowX !== 'visible') { clipped = true; break; }
      }
      if (clipped) continue;
      found.push(e);
      const twoD = e.matches(TWO_D) || !!e.closest(TWO_D) || [...e.querySelectorAll(TWO_D)].some(c => c.getBoundingClientRect().right > W + 1);
      offenders.push({ selector: sel(e), snippet: e.outerHTML.replace(/\s+/g, ' ').trim().slice(0, 200), right: Math.round(r.right), width: Math.round(r.width), two_d: twoD });
      if (offenders.length >= 15) break;
    }
  }
  return { probe: 'reflow', url: location.href, width: W, viewport_width: innerWidth, scroll_width: sw, overflow: sw > W + 1, hidden: D.visibilityState === 'hidden', offenders };
}
