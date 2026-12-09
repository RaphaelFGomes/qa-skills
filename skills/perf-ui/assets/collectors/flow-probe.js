() => {
  // perf-ui flow probe. Evaluate this function once after every page load, before the first step.
  // It installs window.__perfUi; each step then uses three calls:
  //   1. evaluate  () => window.__perfUi.arm({ "selector": "...", "text": "...", "gone": "..." })
  //   2. the adapter's own click / fill / key tool (real, trusted input)
  //   3. evaluate  async () => window.__perfUi.result()
  // The step's clock starts at the input event's own timestamp and stops when the frame showing
  // the "done" condition has been painted, so the agent's time between calls is never counted.
  if (window.__perfUi) return { installed: true, reused: true };

  const types = (window.PerformanceObserver && PerformanceObserver.supportedEntryTypes) || [];
  const clean = (url) => { try { const u = new URL(url, location.href); return u.origin + u.pathname; } catch (e) { return String(url).split(/[?#]/)[0]; } };
  const visible = (el) => (el.checkVisibility ? el.checkVisibility() : el.getClientRects().length > 0);
  const met = (d) => {
    if (d.gone && document.querySelector(d.gone)) return false;
    if (d.selector) {
      const els = [...document.querySelectorAll(d.selector)].filter(visible);
      if (!els.length) return false;
      if (d.text && !els.some((el) => (el.textContent || '').includes(d.text))) return false;
    } else if (d.text && !(document.body.textContent || '').includes(d.text)) {
      return false;
    }
    return true;
  };
  const INPUTS = ['pointerdown', 'mousedown', 'keydown', 'beforeinput', 'input', 'click', 'change', 'submit'];
  let step = null;

  const stop = (s) => {
    INPUTS.forEach((t) => removeEventListener(t, s.onInput, true));
    if (s.mo) s.mo.disconnect();
  };

  const arm = (done, timeoutMs) => {
    if (document.visibilityState !== 'visible') return { armed: false, hidden: true, error: 'the page is hidden: bring the browser window to the front' };
    if (!done || !(done.selector || done.text || done.gone)) return { armed: false, error: 'the done condition needs selector, text or gone' };
    try { if (met(done)) return { armed: false, error: 'the done condition is already true before the action: pick one that only the step makes true' }; }
    catch (e) { return { armed: false, error: 'invalid done condition: ' + e.message }; }
    if (step) { stop(step); clearTimeout(step.timer); }
    const s = (step = { done, t0: null, trusted: null, domAt: null, paintedAt: null, timedOut: false, events: [], resources: [] });
    s.finished = new Promise((resolve) => { s.resolve = resolve; });
    s.onInput = (e) => { if (s.t0 === null) { s.t0 = e.timeStamp; s.trusted = e.isTrusted; } };
    INPUTS.forEach((t) => addEventListener(t, s.onInput, { capture: true, passive: true }));
    s.mo = new MutationObserver(() => {
      if (s.t0 === null || s.domAt !== null || !met(done)) return;
      s.domAt = performance.now();
      stop(s);
      // Two animation frames: the second callback runs once the frame with the change is painted.
      requestAnimationFrame(() => requestAnimationFrame(() => { s.paintedAt = performance.now(); clearTimeout(s.timer); s.resolve(); }));
    });
    s.mo.observe(document.documentElement, { childList: true, subtree: true, characterData: true, attributes: true });
    if (types.includes('event')) {
      s.eventPo = new PerformanceObserver((list) => s.events.push(...list.getEntries()));
      s.eventPo.observe({ type: 'event', durationThreshold: 16 });
    }
    if (types.includes('resource')) {
      s.resourcePo = new PerformanceObserver((list) => s.resources.push(...list.getEntries()));
      s.resourcePo.observe({ type: 'resource' });
    }
    s.timer = setTimeout(() => { if (s.paintedAt === null) { s.timedOut = true; stop(s); s.resolve(); } }, Math.min(timeoutMs || 15000, 25000));
    return { armed: true };
  };

  const result = async () => {
    const s = step;
    if (!s) return { error: 'no step armed: call arm() before the action' };
    await s.finished;
    await new Promise((r) => setTimeout(r, 150)); // Event Timing entries arrive after the paint
    if (s.eventPo) { s.events.push(...s.eventPo.takeRecords()); s.eventPo.disconnect(); }
    if (s.resourcePo) { s.resources.push(...s.resourcePo.takeRecords()); s.resourcePo.disconnect(); }
    step = null;
    const base = { hidden: document.visibilityState !== 'visible', trusted: s.trusted };
    if (s.t0 === null) return { ...base, result_ms: null, latency_ms: null, api_ms: null, requests: [], no_input: true, timed_out: s.timedOut };
    if (s.paintedAt === null) return { ...base, result_ms: null, latency_ms: null, api_ms: null, requests: [], timed_out: true };
    const calls = s.resources.filter((r) => (r.initiatorType === 'fetch' || r.initiatorType === 'xmlhttprequest') && r.startTime >= s.t0 - 1 && r.responseEnd <= s.paintedAt);
    const apiMs = calls.length ? Math.max(...calls.map((r) => r.responseEnd)) - Math.max(s.t0, Math.min(...calls.map((r) => r.startTime))) : 0;
    const interactions = s.events.filter((e) => e.interactionId > 0 && e.startTime >= s.t0 - 1);
    return {
      ...base,
      collector: 'perf-ui/flow-probe@1',
      result_ms: Math.round(s.paintedAt - s.t0),
      dom_ms: Math.round(s.domAt - s.t0),
      latency_ms: s.trusted && interactions.length ? Math.max(...interactions.map((e) => e.duration)) : null,
      api_ms: Math.round(apiMs),
      requests: calls.map((r) => ({ url: clean(r.name), ms: Math.round(r.duration), start_ms: Math.round(r.startTime - s.t0), status: r.responseStatus > 0 ? r.responseStatus : null })),
      timed_out: false,
    };
  };

  // Fallback only, when the adapter's own click cannot operate a widget: a synthetic pointer and
  // mouse sequence. Synthetic events are untrusted, so the browser reports no interaction latency.
  const click = (selector) => {
    const el = document.querySelector(selector);
    if (!el) return { clicked: false, error: 'no element matches ' + selector };
    const r = el.getBoundingClientRect();
    const opts = { bubbles: true, cancelable: true, composed: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, button: 0 };
    for (const t of ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click']) {
      const C = t.startsWith('pointer') && window.PointerEvent ? PointerEvent : MouseEvent;
      el.dispatchEvent(new C(t, opts));
    }
    return { clicked: true, trusted: false };
  };

  window.__perfUi = { arm, result, click };
  return { installed: true, reused: false, event_timing: types.includes('event') };
}
