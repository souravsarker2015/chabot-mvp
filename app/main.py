from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import settings
from app.memory import InMemoryChatHistory
from app.rag import NO_CONTEXT_ANSWER, RagInitializationError, RagService


memory = InMemoryChatHistory(max_messages=settings.max_history_messages)
rag_service = RagService(settings=settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        rag_service.initialize()
    except RagInitializationError:
        # Keep the UI available. /chat will retry and return a clear error if Ollama
        # or the required models are still unavailable.
        pass
    yield


app = FastAPI(title="Local RAG Chatbot MVP", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    session_id: str = Field(default="default", min_length=1, max_length=100)


class ChatResponse(BaseModel):
    answer: str


@app.get("/")
def index() -> FileResponse:
    return FileResponse("app/static/index.html")


@app.get("/health")
def health() -> dict[str, str | bool | None]:
    return {
        "status": "ok",
        "rag_ready": rag_service.ready,
        "rag_error": rag_service.last_error,
    }


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    message = request.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    history_key = f"{settings.user_id}:{request.session_id.strip() or 'default'}"

    try:
        history = memory.get_history(history_key)
        answer = rag_service.answer(message, history)
    except RagInitializationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ConnectionError as exc:
        raise HTTPException(
            status_code=503,
            detail="Could not connect to Ollama. Confirm the ollama service is running.",
        ) from exc
    except Exception as exc:
        error_text = str(exc).lower()
        if "ollama" in error_text or "connection" in error_text:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Ollama is unavailable or a required model is missing. "
                    f"Pull {settings.chat_model} and {settings.embedding_model}, then try again."
                ),
            ) from exc
        raise HTTPException(status_code=500, detail="Failed to generate an answer.") from exc

    if not answer:
        answer = NO_CONTEXT_ANSWER

    memory.add_exchange(history_key, message, answer)
    return ChatResponse(answer=answer)
