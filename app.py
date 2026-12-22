import os
import json
from datetime import datetime, timezone
import psycopg2
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI(title="Cloud Agentic AI Demo")

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_NAME = os.getenv("DB_NAME", "agent_db")
DB_USER = os.getenv("DB_USER", "agent_user")
DB_PASS = os.getenv("DB_PASS", "StrongDbPassword123!")

def get_conn():
    return psycopg2.connect(
        host=DB_HOST, dbname=DB_NAME, user=DB_USER, password=DB_PASS
    )

def init_db():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS agent_runs (
                    id SERIAL PRIMARY KEY,
                    prompt TEXT NOT NULL,
                    tools_used TEXT NOT NULL,
                    result TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
        conn.commit()

def calculate_expression(expr: str) -> str:
    allowed = set("0123456789+-*/(). ")
    if not expr or not set(expr).issubset(allowed):
        return "Unsupported math expression."
    return str(eval(expr, {"__builtins__": {}}))

def get_server_info(topic: str) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    return f"Topic='{topic}' | ServerTime={now}"

class PromptRequest(BaseModel):
    prompt: str

@app.on_event("startup")
def on_startup():
    init_db()

@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <html>
    <head><title>Cloud Agentic AI Service</title></head>
    <body style="font-family: Arial, sans-serif; max-width: 650px; margin: 40px auto;">
      <h2>Cloud-Hosted Agentic AI Service</h2>
      <p>Enter an instruction below to trigger the AI Agent tools:</p>
      <input id="prompt" style="width: 75%; padding: 8px;" value="calculate 25 * 4 and check time" />
      <button onclick="sendPrompt()" style="padding: 8px 14px;">Run Agent</button>
      <pre id="output" style="background: #f4f4f4; padding: 12px; margin-top: 16px;"></pre>
      <script>
        async function sendPrompt() {
          const prompt = document.getElementById('prompt').value;
          const res = await fetch('/run-agent', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({prompt})
          });
          const data = await res.json();
          document.getElementById('output').textContent = JSON.stringify(data, null, 2);
        }
      </script>
    </body>
    </html>
    """

@app.post("/run-agent")
def run_agent(req: PromptRequest):
    text = req.prompt.strip()
    lower = text.lower()
    tools_used = []
    outputs = []

    if any(k in lower for k in ["calc", "math", "+", "-", "*", "/", "calculate"]):
        cleaned = "".join(ch for ch in text if ch in "0123456789+-*/(). ")
        if any(op in cleaned for op in "+-*/"):
            ans = calculate_expression(cleaned.strip())
            tools_used.append("calculate_expression")
            outputs.append(f"Math result: {ans}")

    if any(k in lower for k in ["time", "date", "status", "server", "check"]):
        info = get_server_info(text[:60])
        tools_used.append("get_server_info")
        outputs.append(info)

    if not tools_used:
        tools_used.append("get_server_info")
        outputs.append(get_server_info(text[:60]))

    final_result = " | ".join(outputs)

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO agent_runs (prompt, tools_used, result) VALUES (%s, %s, %s) RETURNING id;",
                (text, json.dumps(tools_used), final_result),
            )
            run_id = cur.fetchone()[0]
        conn.commit()

    return {
        "run_id": run_id,
        "prompt": text,
        "tools_used": tools_used,
        "result": final_result,
    }
