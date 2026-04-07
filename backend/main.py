from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import List
import uvicorn
import os
import asyncio
from contextlib import asynccontextmanager
from fastapi.responses import StreamingResponse
import json

from chat import chat_with_ollama, stream_chat_with_ollama, check_ollama_status

async def run_news_pipeline_background():
    """Run news pipeline every 12 hours in the background."""
    import sys
    sys.path.append(os.path.dirname(__file__))

    # Wait for server to fully start before first run
    print("[Scheduler] News pipeline will start in 30 seconds...")
    await asyncio.sleep(30)

    while True:
        try:
            from scrapers.news_scraper import run_news_pipeline
            from embedder import embed_knowledge_base
            print("\n[Scheduler] Running news pipeline...")
            await asyncio.get_event_loop().run_in_executor(
                None, run_news_pipeline
            )
            print("[Scheduler] Re-embedding knowledge base...")
            await asyncio.get_event_loop().run_in_executor(
                None, lambda: embed_knowledge_base(reset=True)
            )
            print("[Scheduler] Done. Next run in 12 hours.")
        except Exception as e:
            print(f"[Scheduler] Error: {e}")
        await asyncio.sleep(12 * 60 * 60)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start news pipeline scheduler on startup
    task = asyncio.create_task(run_news_pipeline_background())
    yield
    task.cancel()


app = FastAPI(
    title="APEX API",
    description="APEX — Automotive Intelligence powered by Ollama",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Serve frontend static files ────────────────────────────────────────
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "../frontend")), name="static")

@app.get("/app")
async def serve_frontend():
    return FileResponse("../frontend/index.html")

# ── Request / Response models ──────────────────────────────────────────

class Message(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    history: List[Message] = []

class ChatResponse(BaseModel):
    response: str
    history: List[Message]

# ── Routes ─────────────────────────────────────────────────────────────

@app.get("/app")
async def serve_frontend():
    return FileResponse(os.path.join(os.path.dirname(__file__), "../frontend/index.html"))

@app.get("/health")
async def health_check():
    status = await check_ollama_status()
    return status

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    history = [{"role": m.role, "content": m.content} for m in request.history]
    response = await chat_with_ollama(request.message, history)

    updated_history = request.history + [
        Message(role="user", content=request.message),
        Message(role="assistant", content=response)
    ]

    return ChatResponse(response=response, history=updated_history)

@app.get("/route")
async def test_routing(q: str):
    """
    Test endpoint to see how a query gets routed.
    Usage: /route?q=what is the latest F1 news
    """
    from router import get_retrieval_strategy
    return get_retrieval_strategy(q)

@app.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """
    Streaming chat endpoint.
    Returns tokens as Server-Sent Events as they are generated.
    """
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    history = [{"role": m.role, "content": m.content} for m in request.history]

    async def event_generator():
        full_response = ""
        try:
            async for token in stream_chat_with_ollama(request.message, history):
                full_response += token
                # Send each token as a Server-Sent Event
                data = json.dumps({"token": token, "done": False})
                yield f"data: {data}\n\n"

            # Send final event with complete response for history update
            final_data = json.dumps({
                "token": "",
                "done": True,
                "full_response": full_response
            })
            yield f"data: {final_data}\n\n"

        except Exception as e:
            error_data = json.dumps({"error": str(e), "done": True})
            yield f"data: {error_data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)