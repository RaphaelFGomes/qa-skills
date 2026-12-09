# Manual fallback: no Python 3

The parser and the report renderer need Python 3.9 or newer. Tell the user you are on the
fallback: **the HTML report is not produced**, and the numbers below come from reading the files
by hand.

1. Read the `--summary-export` file with the Read tool. In the flat export, each metric is an
   object. From `http_req_duration` take `avg`, `med`, `p(90)`, `p(95)` and `p(99)` (the last only
   if the script set `summaryTrendStats`; otherwise say it was not measured). From `http_reqs` take
   `count` and `rate`. From `http_req_failed` take `passes` (the number of failed requests) and
   `value` (the failure rate, 0 to 1). `dropped_iterations.count`, when present, is the number of
   iterations k6 could not start.
2. Error rate = failed requests / `http_reqs.count` x 100. State both numbers.
3. Thresholds: in the flat export a threshold value of `true` means it **failed**. List each one
   with its metric and expression. Checks: `root_group.checks`, passes and fails of each.
4. Failures need the points file, which is large: do not read it whole. If there were failures,
   say so, and that the error kinds and endpoints were not broken down. Offer to Grep the file for
   `"metric":"http_req_failed","type":"Point","data":{"time":"...","value":1` lines and count the
   `status` and `error_code` tags of a sample.
5. Compare p95, p99 and the error rate with the confirmed SLOs. A value over its SLO fails. A value
   within it but above 80 % of it is "near".
6. Staged tests: one row per step in a Markdown table (offered rate, requests per second achieved,
   p95, error rate, dropped iterations). Stress: the first step that fails is where it breaks; the
   step before it is the tested capacity. Scalability: efficiency = (throughput / first step's
   throughput) / (rate / first step's rate) x 100; 85 % or more is linear, and a falling value
   means the system is saturating.
7. Spike and soak need the time series; without the parser, report the whole-run numbers and say
   that drift and recovery were not computed.
8. Add the caveats from the reference: client-side view only, generator and network effects, and
   the ramp-up in the first seconds.

Present everything as a Markdown summary in the conversation. Offer to write it to
`<paths.reports>/perf-k6-<YYYY-MM-DD>.md` after the usual preview.
