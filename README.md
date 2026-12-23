# Panther Observability Demo

A small, independent observability stack that shows how **metrics, logs and traces** flow from an application into Grafana, and how to use all three to investigate a problem.

> **Independent project.** Built from scratch to practise and demonstrate observability concepts I used professionally. It contains no employer code, configuration, dashboards, infrastructure details or data.

## Architecture

```mermaid
flowchart LR
    APP[Demo app] -- OTLP traces --> ALLOY[Grafana Alloy]
    APP -- /metrics scrape --> ALLOY
    DOCKER[Container logs] --> ALLOY
    ALLOY -- remote_write --> PROM[Prometheus]
    ALLOY -- push --> LOKI[Loki]
    ALLOY -- OTLP --> TEMPO[Tempo]
    PROM --> GRAFANA[Grafana]
    LOKI --> GRAFANA
    TEMPO --> GRAFANA
```

## The three signals

| Signal | What it answers | How it flows here |
|---|---|---|
| Metrics | *That* something is wrong (rate, errors, latency) | Alloy scrapes `/metrics` and remote-writes to Prometheus |
| Logs | *What* happened | App writes JSON to stdout, Alloy reads Docker container logs and pushes to Loki |
| Traces | *Where* the time went | App sends OTLP/HTTP to Alloy, Alloy forwards to Tempo |

Logs include the `trace_id`, and Grafana is configured so a log line links to its trace.

## Components

| Component | Version |
|---|---|
| Grafana Alloy | v1.23.0 |
| Prometheus | v3.17.0 |
| Loki | 3.7.0 |
| Tempo | 2.9.0 |
| Grafana | 13.4.1 |
| Demo app | Python 3.12, Flask, Gunicorn, OpenTelemetry |

## Run it

Requirements: Docker with Docker Compose.

```bash
cp .env.example .env        # then set your own GRAFANA_ADMIN_PASSWORD
docker compose up -d --build
./scripts/generate-load.sh  # Ctrl+C to stop
```

- Grafana: http://localhost:3000 (user `admin`, password from `.env`)
- Prometheus: http://localhost:9090
- Alloy UI: http://localhost:12345
- Demo app: http://localhost:8081

Stop with `docker compose down` (add `-v` to delete stored data).

## What I verified

Tested locally on Windows 11 (WSL 2 and Docker Desktop):

- Metrics reach Prometheus (`up{job="demo-app"}` and `http_requests_total` return data)
- Logs reach Loki and can be queried with `{service_name="app"} | json`
- Traces reach Tempo and show request spans with a child span
- The provisioned dashboard shows request rate, error ratio, p95 latency and warning/error logs
- A Loki log line links to its trace in Tempo

## Troubleshooting scenario: slow requests

I generated steady traffic plus a burst of 15 concurrent calls to the `/slow` endpoint, then investigated using all three signals. The slowness is a simulated fault built into the demo app.

![Dashboard](docs/screenshots/01-dashboard.png)

**1. Metrics: which endpoint is slow?** The p95 latency panel showed `/slow` standing out well above the other endpoints, at 2 seconds or more.

**2. Traces: which step is slow?** Searching Tempo for traces longer than one second returned `GET /slow` requests. In the slowest trace, the `inventory-lookup` child span accounted for most of the request time.

![Slow trace](docs/screenshots/02-slow-trace.png)

**3. Logs: what did the application report?** Using the trace ID from that trace in Loki returned the application's own warning, `inventory lookup is slow`, for the same request.

![Trace logs](docs/screenshots/03-trace-logs.png)

**Conclusion.** The delay came from the simulated inventory lookup in `/slow`, which sleeps for 2 seconds by design. The metric identified the endpoint, the trace identified the step, and the log confirmed what the application reported.

**How the signals work together.** The metric showed *which endpoint* was slow, the trace showed *which step* was slow, and the log for the same trace ID showed *what the application reported*.

## Limitations

- Single-node local demo. Nothing here is production-ready.
- No alerting rules.
- No authentication on Prometheus, Loki or Tempo (ports are bound to localhost only).
- Alloy reads the Docker socket to collect logs, which grants broad access to the Docker API. Acceptable for a local demo, but not for production.
- The demo app is synthetic, with simulated slow and failing endpoints.
- Telemetry retention and storage sizing are not tuned.

## Possible next steps

- Alert rules for error ratio and latency
- Exemplars linking metrics directly to traces
- Run the stack on Kubernetes with Helm
- Collect logs without the Docker socket

## Licence

MIT
