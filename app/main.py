"""Demo service that emits metrics, structured logs and traces."""
import json
import logging
import os
import random
import time

from flask import Flask, Response, g, jsonify, request
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

# ---- Tracing: send spans over OTLP/HTTP (endpoint comes from OTEL_EXPORTER_OTLP_ENDPOINT)
resource = Resource.create({"service.name": os.getenv("OTEL_SERVICE_NAME", "demo-app")})
provider = TracerProvider(resource=resource)
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("demo-app")


# ---- Logging: one JSON object per line, with trace and span IDs when available
class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "message": record.getMessage(),
        }
        ctx = trace.get_current_span().get_span_context()
        if ctx.is_valid:
            payload["trace_id"] = format(ctx.trace_id, "032x")
            payload["span_id"] = format(ctx.span_id, "016x")
        return json.dumps(payload)


handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
log = logging.getLogger("demo-app")
log.setLevel(logging.INFO)
log.addHandler(handler)
log.propagate = False

# ---- Metrics
REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram("http_request_duration_seconds", "HTTP request latency in seconds", ["path"])

app = Flask(__name__)
FlaskInstrumentor().instrument_app(app, excluded_urls="metrics,health")


@app.before_request
def start_timer():
    g.start = time.perf_counter()


@app.after_request
def record_metrics(response):
    path = request.url_rule.rule if request.url_rule else "unmatched"
    if path != "/metrics":
        REQUESTS.labels(request.method, path, str(response.status_code)).inc()
        LATENCY.labels(path).observe(time.perf_counter() - g.start)
    return response


@app.get("/")
def index():
    log.info("index requested")
    return jsonify(service="demo-app", status="running")


@app.get("/work")
def work():
    with tracer.start_as_current_span("db-query"):
        time.sleep(random.uniform(0.02, 0.12))
    log.info("work completed")
    return jsonify(result="done")


@app.get("/slow")
def slow():
    with tracer.start_as_current_span("inventory-lookup"):
        log.warning("inventory lookup is slow")
        time.sleep(2)
    return jsonify(result="slow but ok")


@app.get("/error")
def error():
    log.error("simulated failure while processing request")
    return jsonify(error="simulated failure"), 500


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
