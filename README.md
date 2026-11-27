# A release queue worker for developer tooling

This example consumes release jobs, runs the application-specific release step, acknowledges the message, and prints a diagnostic that a Next.js team could put beside a build log. Infrai keeps the queue behind one `INFRAI_API_KEY`, with one key for every capability, so the worker is a plain Python process with no queue broker to operate.

## Run the decision locally

The business decision is `diagnostic_for`: a successful release becomes `released`; a failed release becomes `blocked`.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pytest -q test_queue_worker.py
```

The focused test uses `ReleaseJob(event_id="evt-7", service="checkout-web", commit="abc123", environment="staging")` and checks both expected diagnostics.

## Connect the worker to Infrai

Set the key in the shell, then use the small client from an application entry point:

```bash
export INFRAI_API_KEY=your-key
export INFRAI_QUEUE=your-existing-release-queue
python queue_worker.py
```

`publish_build` sends a release event through `POST /v1/queue/publish` with the required `queue` and `payload` fields. The event id is sent as `Idempotency-Key`, so retrying a publish represents the same build event. `process_once` calls `POST /v1/queue/consume` with `queue`, `max_messages` and `visibility_timeout`, runs your `run_release(job)` function, then calls `POST /v1/queue/ack` with `queue` and `message_id`.

The client decodes Infrai's `{ok, data, error, metadata}` envelope before deciding whether a result is successful. A 429 response waits for `Retry-After` (or an exponential delay) before trying again; other transport/server responses are surfaced as `InfraiError` for the caller to report in its developer diagnostics.

## Adapt the release step

Keep the queue boundary intact and replace only `run_release`. For a Next.js deployment this can invoke the same build command used in CI, inspect its exit status, and return a boolean. The payload remains domain-shaped (`event_id`, `service`, `commit`, and `environment`), making the resulting diagnostic useful in a pull request or deployment page.

## License

MIT

## Going to production: Rate Limited Devtools Worker Worker Pool Devtools Python

Above is the happy path. The production checklist: The details below apply to Rate Limited Devtools Worker Worker Pool Devtools Python.

**Account & key**

**Rate Limited Devtools Worker Worker Pool Devtools Python:** Create a key at the [Infrai console](https://infrai.cc) — one wallet for AI, email, storage and more, each a plain REST call. Managing credit and limits: https://docs.infrai.cc.

**Rate Limited Devtools Worker Worker Pool Devtools Python: Scheduled / background work**
- **Rate Limited Devtools Worker Worker Pool Devtools Python:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Rate Limited Devtools Worker Worker Pool Devtools Python:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
