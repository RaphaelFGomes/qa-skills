# Manual fallback: no Python 3

The parser and the report renderer need Python 3.9 or newer. Locust itself needs a newer Python
(3.11 or newer), so a machine that can run the test normally has one; the fallback is for when the
generator runs elsewhere (a container, a CI job) and only the CSV files reached this machine.

Tell the user you are on the fallback: **the HTML report is not produced**, and the numbers below
come from reading the files by hand.

1. Read `<prefix>_stats.csv` with the Read tool. The `Aggregated` row has the totals; every other
   row is one endpoint. Columns: `Request Count`, `Failure Count`, `Average Response Time`,
   `Requests/s`, and the percentile columns `50%`, `95%`, `99%` in milliseconds (`95.0%` style
   labels appear from Locust 2.48).
2. Error rate = `Failure Count` / `Request Count` x 100. State both numbers.
3. If `Failure Count` is above zero, read `<prefix>_failures.csv`: report each `Error`, its
   `Name` and `Occurrences`, and check that the occurrences add up to the failure count. Read
   `<prefix>_exceptions.csv` too: those are errors in the test script, not in the API.
4. Compare p95, p99 and the error rate with the confirmed SLOs. A value over its SLO fails. A value
   within it but above 80 % of it is "near".
5. Staged tests: one row per step in a Markdown table (load, requests per second, p95, error
   rate). Stress: the first step that fails is where it breaks; the step before it is the tested
   capacity. Scalability: efficiency = (throughput / first step's throughput) / (users / first step's
   users) x 100; 85 % or more is linear, and a falling value means the system is saturating.
6. Spike and soak need the time series; without the parser, report the whole-run numbers and say
   that drift and recovery were not computed.
7. Add the caveats from the reference: client-side view only, generator and network effects, TLS
   not verified by `FastHttpUser`, ramp-up in the first seconds.

Present everything as a Markdown summary in the conversation. Offer to write it to
`<paths.reports>/perf-locust-<YYYY-MM-DD>.md` after the usual preview.
