# Local RAG Chatbot MVP

This is a small local RAG chatbot built with FastAPI, LangChain, ChromaDB, and
Ollama. The backend serves a simple static chat UI and exposes a `/chat` API.

## Stack

- Backend: FastAPI
- Frontend: static HTML/CSS/JS served by FastAPI
- RAG: LangChain
- LLM: Ollama with `llama3.2:3b` by default
- Embeddings: Ollama with `nomic-embed-text`
- Vector store: ChromaDB
- Runtime: Docker Compose

## Project Structure

```text
chatbot-mvp/
  app/
    main.py
    rag.py
    memory.py
    config.py
    static/
      index.html
      style.css
      app.js
  data/
    sample.txt
    faqs.txt
    pricing.txt
    products.txt
  chroma_db/
  requirements.txt
  Dockerfile
  docker-compose.yml
  README.md
  .env.example
```

## Run Locally

Clone the project:

```bash
git clone https://github.com/souravsarker2015/chabot-mvp.git
cd chabot-mvp
```

Start the services:

```bash
docker compose up --build
```

In another terminal, pull the required Ollama models:

```bash
docker exec -it chatbot-mvp-ollama ollama pull llama3.2:3b
docker exec -it chatbot-mvp-ollama ollama pull nomic-embed-text
```

Optional alternative chat models:

```bash
docker exec -it chatbot-mvp-ollama ollama pull llama3.1
```

To use another model, set `CHAT_MODEL` in your environment and restart the app.

Open the app:

```text
http://localhost:8000
```

Ollama is exposed at:

```text
http://localhost:11434
```

## API

### `POST /chat`

Request:

```json
{
  "message": "What model does this chatbot use?"
}
```

Response:

```json
{
  "answer": "The chatbot uses llama3.2:3b as the chat model."
}
```

## Documents

Put one or many `.txt` files in the `data/` directory. On startup, the app loads
all `.txt` files, splits them into chunks, embeds them with `nomic-embed-text`,
and stores the chunks in ChromaDB. The included demo data separates general
sample information, FAQs, pricing, and product details so you can test
multi-document retrieval.

The app stores an index manifest in the Chroma volume. If the `.txt` files and
chunking settings have not changed, restarts reuse the existing Chroma index
instead of re-embedding every document.

For this MVP, only `.txt` files are supported.

## Performance Notes

Local Ollama responses depend heavily on your machine, model size, and whether
the model is already loaded. This MVP keeps the Ollama model warm for 10 minutes,
limits generated answers to 512 tokens, retrieves 4 chunks by default, and caps
the context sent to the model.

The default model is `llama3.2:3b` because it gives a good balance of local
speed and answer quality. `llama3.1` can be stronger but slower.

Useful tuning options in `.env.example`:

```text
CHAT_MODEL=llama3.2:3b
RETRIEVAL_K=4
MAX_CONTEXT_CHARS=3500
OLLAMA_KEEP_ALIVE=10m
OLLAMA_NUM_CTX=4096
OLLAMA_NUM_PREDICT=512
```

For faster but less detailed answers, lower `RETRIEVAL_K`,
`MAX_CONTEXT_CHARS`, or `OLLAMA_NUM_PREDICT`. The first answer after starting
Ollama can still be slower while the model loads into memory.

## Chat History

The app uses a static user id:

```text
demo_user
```

Chat history is stored in memory and resets when the app restarts. The
`InMemoryChatHistory` class is intentionally small so it can be replaced later
with Redis or Postgres.

## Troubleshooting

If `/chat` returns an Ollama error, confirm the Ollama container is running and
both models are pulled:

```bash
docker ps
docker exec -it chatbot-mvp-ollama ollama list
```

If you add or change documents, restart the app service so the vector store is
rebuilt:

```bash
docker compose restart app
```

For larger changes to the demo documents, you can also rebuild and restart:

```bash
docker compose up -d --build
```
