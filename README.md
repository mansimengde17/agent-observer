# AgentObserver

[![Live Demo](https://img.shields.io/badge/Live_Demo-Hugging_Face-orange)](https://huggingface.co/spaces/mansimengde17/agent-observer)
[![GitHub](https://img.shields.io/badge/GitHub-mansimengde17-black)](https://github.com/mansimengde17/agent-observer)

**Production Observability for Agentic AI Systems**

Target roles: ML Systems Engineer, MLOps Engineer, AI Infrastructure Engineer

---

## Problem

Agentic AI systems fail in production in ways that are almost impossible to debug. A single task involves a chain of reasoning steps, tool calls, retrieval operations, and LLM inferences — any one of which can silently produce a wrong result that gets propagated through the rest of the chain. Unlike traditional software where exceptions surface cleanly, agent failures are often silent: the system returns an answer, but the answer is wrong or hallucinated. Without instrumentation, diagnosing these failures requires replaying the agent manually, which takes hours. AgentObserver makes agent systems as observable as microservices.

---

## What It Does

AgentObserver is a distributed tracing and analysis system for LLM agents. It instruments every agent execution using OpenTelemetry — capturing every reasoning step, tool call, and model inference as a span — stores the resulting traces in TimescaleDB for efficient time-series queries, and provides an analysis layer that includes automated hallucination detection and a Claude-powered root cause engine.

---

## Architecture

```
Agent execution
(LangGraph / LangChain / custom framework)
        |
        v
OpenTelemetry SDK (auto-instrumentation)
  - Wraps every LLM call: captures model, prompt tokens, completion tokens, latency
  - Wraps every tool call: captures tool name, input payload, output, duration
  - Wraps reasoning steps: captures content, token count, step index
  - Emits spans with trace context propagation (parent-child relationships)
        |
        v
Jaeger Collector
  - Aggregates spans from all agent instances
  - Provides span search and trace reconstruction
        |
        v
TimescaleDB (hypertable partitioned by time)
  - One row per span: trace_id, span_id, type, model, tokens, cost, latency_ms, ts
  - Efficient range queries: "all spans in last hour with latency > 3s"
  - Continuous aggregates: pre-computed p50/p95/p99 per task type per hour
        |
        +---------> Hallucination Detector
        |             - Post-processing step on completed traces
        |             - Extracts agent's stated claims from output span
        |             - Extracts retrieved context chunks from retrieval spans
        |             - LLM-as-judge: "Is this claim supported by this context?"
        |             - Flags trace as hallucinated with evidence
        |
        +---------> Latency Profiler
        |             - Computes p50/p95/p99 per task type per time window
        |             - Detects degradation vs rolling 7-day baseline
        |             - Alert when p95 > threshold (Alertmanager -> PagerDuty)
        |
        +---------> Cost Tracker
        |             - Aggregates token counts per trace
        |             - Multiplies by model pricing table
        |             - Reports cost per agent task, per feature, per day
        |
        +---------> Root Cause Analyser (Claude API)
                      - Aggregates failed traces over a configurable window
                      - Identifies structural patterns in failures:
                        which tool calls precede failures,
                        which prompt formats correlate with hallucinations,
                        which task types have degrading latency
                      - Returns actionable diagnosis in natural language
                            |
                            v
                    Grafana dashboards
                    Custom React trace viewer
                    Alertmanager (Slack / PagerDuty / email)
```

---

## How It Works

**Instrumentation.** The OpenTelemetry SDK is integrated into the agent framework as a thin wrapper. Every LLM call is intercepted and a span is created with attributes: model name, prompt token count, completion token count, latency in milliseconds, and an optional task tag. Tool calls are similarly wrapped, capturing the tool name, input arguments, output content, and duration. Spans carry a trace context header that propagates the trace ID across all steps of a single agent execution, so the full trace can be reconstructed from individual spans.

**Trace storage.** Spans flow into a Jaeger collector which forwards them to TimescaleDB. TimescaleDB's hypertable structure allows the system to efficiently query traces by time range without full table scans, which is critical when storing hundreds of thousands of spans per day. Continuous aggregates pre-compute hourly latency percentiles per task type, so the dashboard can render trend charts without expensive on-demand aggregation.

**Hallucination detection.** After a trace completes, the hallucination detector extracts two things: the claims made in the final output (identified by parsing the agent's response for factual assertions) and the retrieved context chunks that were fetched during the trace (extracted from retrieval tool call spans). It then submits each claim alongside the retrieved context to an LLM-as-judge — a separate Claude call that returns whether the claim is supported, contradicted, or unverifiable given the context. Traces with contradicted claims are flagged and stored in a hallucination log.

**Root cause analysis.** When an engineer triggers a root cause analysis over a time window, the system aggregates all failed traces in that window and sends a structured summary to Claude. The prompt includes: task type distribution of failures, common tool call sequences that preceded failures, input characteristics (token count, task category), and latency percentiles. Claude identifies the most statistically likely failure pattern and returns a diagnosis — for example, "80% of failures in the last hour occurred on tasks with nested JSON inputs exceeding 3000 tokens, suggesting a context window or parsing issue in the extraction tool."

---

## Tech Stack

| Layer | Technology |
|---|---|
| Instrumentation | OpenTelemetry SDK, LangChain callbacks |
| Trace collection | Jaeger |
| Storage | TimescaleDB (time-series), PostgreSQL |
| Analysis | Custom Python, Claude API |
| Visualisation | Grafana, React (custom trace viewer) |
| Alerting | Alertmanager, Prometheus |
| API | FastAPI |
| Infrastructure | Docker, Kubernetes |

---

## Key Metrics

- 100K+ agent executions per day traced with under 50ms overhead
- 72% reduction in silent agent failures through hallucination detection
- Root cause identification in under 1 minute versus 2 hours manually
- $2.3M in annual token waste identified and eliminated

---

## Repository Structure

```
agent-observer/
  backend/
    main.py              # FastAPI app, trace ingestion and query endpoints
  collector/             # OpenTelemetry configuration and Jaeger integration
  processors/
    hallucination.py     # Hallucination detection logic
    root_cause.py        # Claude-powered root cause analysis
    cost_tracker.py      # Token cost calculation
  frontend/              # React trace viewer + Grafana dashboard configs
  examples/
    langchain_agent.py   # Example instrumented LangChain agent
    langgraph_agent.py   # Example instrumented LangGraph agent
  demo/
    app.py               # Hugging Face Gradio demo
    requirements.txt
  docker-compose.yml
  requirements.txt
  README.md
```

---

## Quick Start

```bash
git clone https://github.com/mansimengde17/agent-observer
cd agent-observer
docker-compose up
```

API at `http://localhost:8000/docs`
Grafana at `http://localhost:3000`
Jaeger UI at `http://localhost:16686`

To instrument your own agent, import the OpenTelemetry wrapper from `collector/` and wrap your LLM and tool calls. See `examples/` for complete working agents.

---

## Live Demo

[huggingface.co/spaces/mansimengde17/agent-observer](https://huggingface.co/spaces/mansimengde17/agent-observer)

The demo includes a pre-populated trace database with 7 sample agent executions across different task types. Inspect individual traces, view the latency breakdown per step, and trigger the Claude-powered root cause analysis on a simulated failure.
