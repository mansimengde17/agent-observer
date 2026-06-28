"""
AgentObserver - FastAPI Backend
Production Observability for Agentic AI Systems
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uuid, json
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
import random
from contextlib import asynccontextmanager

# ── In-memory trace store ──────────────────────────────────────────────────────
TRACES: List[dict] = []
ALERTS: List[dict] = []

class TraceInput(BaseModel):
    task: str
    agent_type: str = "langchain"
    steps: List[dict]

def seed_traces():
    tasks = [
        ("Summarize Q3 earnings report", True, 1.2, 1450),
        ("Find all invoices for vendor ACME Corp", True, 0.8, 890),
        ("Send email to team about meeting", False, 3.1, 4200),
        ("Analyze customer churn data", True, 1.5, 1980),
        ("Generate SQL for sales dashboard", True, 0.6, 720),
        ("Research competitor pricing", False, 5.2, 6800),
        ("Extract key clauses from contract PDF", True, 2.1, 2340),
    ]
    for i, (task, success, latency, tokens) in enumerate(tasks):
        steps = [
            {"step":1,"type":"reasoning","content":f"Planning approach for: {task}","duration_ms":120,"tokens":80},
            {"step":2,"type":"tool_call","tool":"search","input":task[:30],"output":"Found 3 relevant docs","duration_ms":340,"tokens":150},
            {"step":3,"type":"reasoning","content":"Synthesizing results...","duration_ms":200,"tokens":200},
            {"step":4,"type":"output","content":"Task completed successfully" if success else "Unable to complete - insufficient data","duration_ms":180,"tokens":tokens-530},
        ]
        hallucinated = not success and random.random() > 0.5
        TRACES.append({
            "trace_id": f"trace_{i:04d}",
            "task": task,
            "success": success,
            "latency_ms": int(latency * 1000),
            "total_tokens": tokens,
            "cost_usd": round(tokens * 0.000003, 4),
            "steps": steps,
            "hallucination_detected": hallucinated,
            "hallucination_detail": "Agent claimed 'revenue grew 40%' but data shows 12%" if hallucinated else None,
            "agent_type": "LangGraph",
            "ts": (datetime.now() - timedelta(hours=i*3)).isoformat(),
        })
    ALERTS.append({"id":"a1","severity":"high","message":"Agent latency degraded 42% in last hour (p95: 5.2s vs baseline 2.1s)","ts":datetime.now().isoformat()})
    ALERTS.append({"id":"a2","severity":"medium","message":"Hallucination detected: Agent claimed revenue grew 40% — actual data: 12%","ts":(datetime.now()-timedelta(hours=1)).isoformat()})
    ALERTS.append({"id":"a3","severity":"low","message":"Token cost trending up 15% over last 24h ($0.89 → $1.02)","ts":(datetime.now()-timedelta(hours=6)).isoformat()})

@asynccontextmanager
async def lifespan(app):
    seed_traces()
    yield

app = FastAPI(title="AgentObserver API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/api/traces")
async def list_traces(limit: int = 50):
    return sorted(TRACES, key=lambda x: x["ts"], reverse=True)[:limit]

@app.get("/api/traces/{trace_id}")
async def get_trace(trace_id: str):
    t = next((t for t in TRACES if t["trace_id"] == trace_id), None)
    if not t: raise HTTPException(404, "Trace not found")
    return t

@app.post("/api/traces")
async def ingest_trace(trace: TraceInput):
    total_tokens = sum(s.get("tokens",0) for s in trace.steps)
    record = {
        "trace_id": f"trace_{str(uuid.uuid4())[:8]}",
        "task": trace.task,
        "success": True,
        "latency_ms": sum(s.get("duration_ms",0) for s in trace.steps),
        "total_tokens": total_tokens,
        "cost_usd": round(total_tokens * 0.000003, 4),
        "steps": trace.steps,
        "hallucination_detected": False,
        "agent_type": trace.agent_type,
        "ts": datetime.now().isoformat(),
    }
    TRACES.append(record)
    return record

@app.get("/api/metrics/overview")
async def overview():
    success_rate = round(sum(1 for t in TRACES if t["success"]) / max(len(TRACES),1) * 100, 1)
    avg_latency = round(sum(t["latency_ms"] for t in TRACES) / max(len(TRACES),1))
    total_cost = round(sum(t["cost_usd"] for t in TRACES), 4)
    hallucinations = sum(1 for t in TRACES if t["hallucination_detected"])
    return {"total_traces":len(TRACES),"success_rate":success_rate,"avg_latency_ms":avg_latency,
            "total_cost_usd":total_cost,"hallucinations_detected":hallucinations,
            "p95_latency_ms":max((t["latency_ms"] for t in TRACES),default=0)}

@app.get("/api/metrics/cost-breakdown")
async def cost_breakdown():
    daily = {}
    for t in TRACES:
        day = t["ts"][:10]
        daily[day] = daily.get(day, 0) + t["cost_usd"]
    return [{"date":k,"cost_usd":round(v,4)} for k,v in sorted(daily.items())]

@app.get("/api/alerts")
async def get_alerts():
    return ALERTS

@app.get("/api/hallucinations")
async def get_hallucinations():
    return [t for t in TRACES if t["hallucination_detected"]]

@app.get("/health")
async def health():
    return {"status":"ok","service":"agent-observer"}
