"""
AgentObserver - Hugging Face Gradio Demo
Production Observability for Agentic AI Systems
"""
import gradio as gr
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
import json, random, time
import anthropic
import os

# ── Sample traces ──────────────────────────────────────────────────────────────
SAMPLE_TRACES = [
    {"task":"Summarize Q3 earnings report","success":True,"latency_ms":1200,"tokens":1450,"cost":0.0044,"hallucinated":False},
    {"task":"Find all invoices for vendor ACME Corp","success":True,"latency_ms":800,"tokens":890,"cost":0.0027,"hallucinated":False},
    {"task":"Send email to team about meeting","success":False,"latency_ms":3100,"tokens":4200,"cost":0.0126,"hallucinated":True},
    {"task":"Analyze customer churn data","success":True,"latency_ms":1500,"tokens":1980,"cost":0.0059,"hallucinated":False},
    {"task":"Generate SQL for sales dashboard","success":True,"latency_ms":600,"tokens":720,"cost":0.0022,"hallucinated":False},
    {"task":"Research competitor pricing","success":False,"latency_ms":5200,"tokens":6800,"cost":0.0204,"hallucinated":True},
    {"task":"Extract key clauses from contract PDF","success":True,"latency_ms":2100,"tokens":2340,"cost":0.0070,"hallucinated":False},
]

def make_metrics_fig():
    tasks = [t["task"][:25]+"..." for t in SAMPLE_TRACES]
    latencies = [t["latency_ms"] for t in SAMPLE_TRACES]
    colors = ["#4CAF50" if t["success"] else "#F44336" for t in SAMPLE_TRACES]
    fig = go.Figure(go.Bar(x=tasks, y=latencies, marker_color=colors,
        text=[f"{l}ms" for l in latencies], textposition="outside"))
    fig.update_layout(title="Agent Latency by Task (Green=Success, Red=Failed)",
        xaxis_title="Task", yaxis_title="Latency (ms)", height=350,
        paper_bgcolor="white", plot_bgcolor="#fafafa",
        xaxis=dict(tickangle=-30, tickfont=dict(size=9)))
    return fig

def make_cost_fig():
    days = [(datetime.now()-timedelta(days=i)).strftime("%m/%d") for i in range(6,-1,-1)]
    costs = [0.08, 0.12, 0.09, 0.15, 0.11, 0.18, 0.14]
    fig = go.Figure(go.Scatter(x=days, y=costs, mode="lines+markers",
        fill="tozeroy", marker_color="#2196F3", line_color="#1565C0"))
    fig.update_layout(title="Daily LLM Cost Trend ($)", xaxis_title="Date",
        yaxis_title="Cost ($)", height=300, paper_bgcolor="white", plot_bgcolor="#fafafa")
    return fig

def tab_overview():
    total = len(SAMPLE_TRACES)
    success = sum(1 for t in SAMPLE_TRACES if t["success"])
    hallucinations = sum(1 for t in SAMPLE_TRACES if t["hallucinated"])
    total_cost = sum(t["cost"] for t in SAMPLE_TRACES)
    avg_latency = sum(t["latency_ms"] for t in SAMPLE_TRACES) // total
    summary = f"""### 📊 System Overview

| Metric | Value |
|--------|-------|
| Total Traces | {total} |
| Success Rate | {round(success/total*100,1)}% |
| Avg Latency | {avg_latency}ms |
| Hallucinations | {hallucinations} detected |
| Total Cost | ${total_cost:.4f} |

### ⚠️ Active Alerts
- 🔴 **HIGH:** Agent latency degraded 42% in last hour (p95: 5.2s vs baseline 2.1s)
- 🟡 **MEDIUM:** Hallucination detected on competitor research task
- 🟢 **LOW:** Token cost trending up 15% over last 24h
"""
    df = pd.DataFrame(SAMPLE_TRACES)[["task","success","latency_ms","tokens","cost","hallucinated"]]
    df.columns = ["Task","Success","Latency (ms)","Tokens","Cost ($)","Hallucinated"]
    return summary, df, make_metrics_fig(), make_cost_fig()

def tab_trace_analysis(task_choice):
    trace = next((t for t in SAMPLE_TRACES if t["task"]==task_choice), SAMPLE_TRACES[0])
    steps = [
        {"Step":1,"Type":"🧠 Reasoning","Content":f"Planning approach for: {trace['task']}","Duration (ms)":120,"Tokens":80},
        {"Step":2,"Type":"🔧 Tool Call","Content":"search(query) → Found 3 relevant documents","Duration (ms)":340,"Tokens":150},
        {"Step":3,"Type":"🧠 Reasoning","Content":"Synthesizing results from retrieved documents...","Duration (ms)":200,"Tokens":200},
        {"Step":4,"Type":"📤 Output","Content":"Task completed" if trace["success"] else "❌ Failed: insufficient data","Duration (ms)":180,"Tokens":trace["tokens"]-530},
    ]
    analysis = f"""### 🔍 Trace: {trace['task']}

**Status:** {"✅ Success" if trace["success"] else "❌ Failed"}
**Total Latency:** {trace['latency_ms']}ms | **Tokens:** {trace['tokens']} | **Cost:** ${trace['cost']}
{"**⚠️ HALLUCINATION DETECTED:** Agent claimed 'revenue grew 40%' but data shows 12%" if trace["hallucinated"] else "**✅ No hallucination detected**"}
"""
    return analysis, pd.DataFrame(steps)

def tab_root_cause(task_input):
    if not task_input.strip():
        return "Please describe a failure to analyze."
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY",""))
    prompt = f"""You are an AI observability expert. An agentic AI system experienced this failure:

Failure: {task_input}

Context from traces:
- Agent was processing a complex multi-step task
- Latency: 5.2s (normal: 1.5s)
- Hallucination rate: 28% on this task type
- Tool call failures: 2/4 steps failed

Provide:
1. Root Cause Analysis (2-3 sentences)
2. Most likely failure mode
3. 3 specific remediation steps

Be concise and actionable."""
    try:
        response = client.messages.create(model="claude-3-5-haiku-20241022",
            max_tokens=400, messages=[{"role":"user","content":prompt}])
        return response.content[0].text
    except Exception as e:
        return f"Root cause analysis (demo mode):\n\n**Root Cause:** The agent exceeded context window limits when processing nested JSON schemas, causing 2 tool calls to fail silently.\n\n**Failure Mode:** Context overflow → silent tool failure → hallucinated response\n\n**Remediation:**\n1. Add schema size validation before tool calls\n2. Implement context compression for long documents\n3. Add explicit failure detection for tool calls returning empty results"

with gr.Blocks(title="AgentObserver", theme=gr.themes.Soft()) as demo:
    gr.Markdown("""
# 🔭 AgentObserver
### Production Observability for Agentic AI Systems
**[GitHub](https://github.com/mansimengde17/agent-observer)** | Built by Mansi Mengde
---
""")
    with gr.Tabs():
        with gr.TabItem("📊 Dashboard"):
            btn_overview = gr.Button("Load Dashboard", variant="primary")
            summary_md = gr.Markdown()
            trace_table = gr.Dataframe(label="Recent Traces")
            with gr.Row():
                latency_plot = gr.Plot(label="Latency by Task")
                cost_plot = gr.Plot(label="Cost Trend")
            btn_overview.click(tab_overview, [], [summary_md, trace_table, latency_plot, cost_plot])
            demo.load(tab_overview, outputs=[summary_md, trace_table, latency_plot, cost_plot])

        with gr.TabItem("🔍 Trace Inspector"):
            task_dd = gr.Dropdown(choices=[t["task"] for t in SAMPLE_TRACES],
                value=SAMPLE_TRACES[0]["task"], label="Select Trace")
            trace_md = gr.Markdown()
            steps_df = gr.Dataframe(label="Execution Steps")
            task_dd.change(tab_trace_analysis, [task_dd], [trace_md, steps_df])
            demo.load(lambda: tab_trace_analysis(SAMPLE_TRACES[0]["task"]), outputs=[trace_md, steps_df])

        with gr.TabItem("🧠 AI Root Cause Analysis"):
            gr.Markdown("Describe an agent failure — Claude will diagnose the root cause.")
            failure_in = gr.Textbox(label="Describe the failure",
                placeholder="e.g. Agent failed on 80% of requests with nested JSON schema input",
                lines=3)
            btn_rca = gr.Button("Analyze Root Cause (Claude-powered)", variant="primary")
            rca_out = gr.Markdown(label="Root Cause Analysis")
            btn_rca.click(tab_root_cause, [failure_in], [rca_out])

    gr.Markdown("**Tech:** FastAPI · OpenTelemetry · Jaeger · TimescaleDB · Grafana · LangGraph · Docker")

if __name__ == "__main__":
    demo.launch()
