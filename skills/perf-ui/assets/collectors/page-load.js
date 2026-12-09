async () => {
  // perf-ui page-load collector. Pass this whole function, unchanged, to the browser adapter's
  // "evaluate JavaScript" tool right after a navigation. It returns one JSON-serialisable object.
  // A metric the browser cannot measure comes back as null and is listed in `supported`.
  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const ms = (x) => (x == null || !Number.isFinite(x) ? null : Math.max(0, Math.round(x)));
  const kb = (bytes) => Math.round(((bytes || 0) / 1024) * 10) / 10;
  const clean = (url) => { try { const u = new URL(url, location.href); return u.origin + u.pathname; } catch (e) { return String(url).split(/[?#]/)[0]; } };

  // 1. Wait for the load event (at most 15 s), then 1 s more so late LCP candidates and layout
  //    shifts are recorded. The whole call stays well under the 30 s some adapters allow.
  const navEntry = () => performance.getEntriesByType('navigation')[0];
  const started = Date.now();
  while (!(navEntry() && navEntry().loadEventEnd > 0) && Date.now() - started < 15000) await wait(50);
  await wait(1000);

  // 2. LCP, CLS and Event Timing entries are NOT available from getEntriesByType(): they can only
  //    be read with a buffered PerformanceObserver.
  const supportedTypes = (window.PerformanceObserver && PerformanceObserver.supportedEntryTypes) || [];
  const observed = (type) => {
    if (!supportedTypes.includes(type)) return Promise.resolve(null);
    return new Promise((resolve) => {
      const entries = [];
      const po = new PerformanceObserver((list) => entries.push(...list.getEntries()));
      po.observe({ type, buffered: true });
      setTimeout(() => { entries.push(...po.takeRecords()); po.disconnect(); resolve(entries); }, 100);
    });
  };
  const [lcpEntries, shiftEntries] = await Promise.all([observed('largest-contentful-paint'), observed('layout-shift')]);

  // 3. CLS = the largest session window of layout shifts without recent input
  //    (gap < 1 s, window < 5 s), as defined by web.dev and the web-vitals library.
  let cls = null;
  if (shiftEntries) {
    let best = 0, current = 0, first = null, last = null;
    for (const e of shiftEntries) {
      if (e.hadRecentInput) continue;
      if (last && e.startTime - last.startTime < 1000 && e.startTime - first.startTime < 5000) {
        current += e.value;
      } else {
        current = e.value;
        first = e;
      }
      last = e;
      best = Math.max(best, current);
    }
    cls = Math.round(best * 1000) / 1000;
  }

  const nav = navEntry() || {};
  const activation = nav.activationStart || 0;
  const fcpEntry = performance.getEntriesByType('paint').find((p) => p.name === 'first-contentful-paint');
  const lcpEntry = lcpEntries && lcpEntries.length ? lcpEntries[lcpEntries.length - 1] : null;
  const resources = performance.getEntriesByType('resource');

  // 4. Dev-server markers: a hot-reloading dev server makes load timings meaningless.
  const devMarkers = [];
  const urls = resources.map((r) => r.name).concat([...document.scripts].map((s) => s.src));
  if (urls.some((u) => /\/@vite\/client(\?|$)/.test(u))) devMarkers.push('vite-client');
  if (Object.keys(window).some((k) => k.startsWith('webpackHotUpdate'))) devMarkers.push('webpack-hmr');

  const top = resources
    .slice()
    .sort((a, b) => b.duration - a.duration)
    .slice(0, 10)
    .map((r) => ({
      name: clean(r.name),
      type: r.initiatorType,
      ms: ms(r.duration),
      start_ms: ms(r.startTime),
      size_kb: kb(r.transferSize),
      status: r.responseStatus > 0 ? r.responseStatus : null,
    }));

  return {
    collector: 'perf-ui/page-load@1',
    url: clean(location.href),
    ttfb: ms(nav.responseStart - activation),
    fcp: fcpEntry ? ms(fcpEntry.startTime - activation) : null,
    lcp: lcpEntry ? ms(lcpEntry.startTime - activation) : null,
    cls,
    dcl: ms(nav.domContentLoadedEventEnd),
    load: ms(nav.loadEventEnd),
    transfer_kb: kb(resources.reduce((sum, r) => sum + (r.transferSize || 0), nav.transferSize || 0)),
    requests: resources.length + 1,
    cached: resources.filter((r) => r.transferSize === 0 && r.decodedBodySize > 0).length,
    buffer_full: resources.length >= 250,
    top,
    supported: {
      lcp: supportedTypes.includes('largest-contentful-paint'),
      cls: supportedTypes.includes('layout-shift'),
      inp: supportedTypes.includes('event'),
    },
    dev_markers: devMarkers,
    hidden: document.visibilityState !== 'visible',
    viewport: innerWidth + 'x' + innerHeight + '@' + (Math.round(devicePixelRatio * 100) / 100) + 'x',
    ua: navigator.userAgent,
  };
}
