import json
from pathlib import Path
from threading import Lock

from chromadb.config import Settings as ChromaSettings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import Settings
from app.memory import ChatMessage

# system prompt here
SYSTEM_PROMPT = (
    "You are a helpful assistant. Answer using only the provided context when possible. "
    "If the answer is not in the context, say you do not know based on the provided documents. "
    "Use the chat history only to maintain conversation continuity. When the user asks about "
    "products, pricing, FAQs, or comparisons, combine relevant facts from all provided context "
    "snippets. Do not mention file names, source labels, retrieval snippets, or internal storage "
    "details unless the user explicitly asks for sources. Do not ask whether you should show file "
    "contents; answer the user's question directly from the relevant context. Do not invent "
    "product details, prices, policies, discounts, or availability."
)

NO_CONTEXT_ANSWER = (
    "I do not know based on the provided documents. The available context does not contain "
    "enough information to answer that."
)

ACKNOWLEDGEMENT_ANSWERS = {
    "ok": "Got it. Ask me anything else about the provided documents.",
    "okay": "Got it. Ask me anything else about the provided documents.",
    "thanks": "You're welcome. Ask me anything else about the provided documents.",
    "thank you": "You're welcome. Ask me anything else about the provided documents.",
}

FOLLOW_UP_TERMS = {
    "yes",
    "yeah",
    "yep",
    "sure",
    "please",
    "show me",
    "tell me more",
    "more",
}


class RagInitializationError(RuntimeError):
    pass


class RagService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._vector_store: Chroma | None = None
        self._chat_model: ChatOllama | None = None
        self._ready = False
        self._last_error: str | None = None
        self._lock = Lock()

    @property
    def ready(self) -> bool:
        return self._ready

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def initialize(self) -> None:
        """Load local documents, embed chunks, and prepare Chroma retrieval."""
        with self._lock:
            try:
                self.settings.data_dir.mkdir(parents=True, exist_ok=True)
                self.settings.chroma_dir.mkdir(parents=True, exist_ok=True)

                embeddings = OllamaEmbeddings(
                    model=self.settings.embedding_model,
                    base_url=self.settings.ollama_base_url,
                )
                self._chat_model = ChatOllama(
                    model=self.settings.chat_model,
                    base_url=self.settings.ollama_base_url,
                    temperature=0,
                    keep_alive=self.settings.ollama_keep_alive,
                    num_ctx=self.settings.ollama_num_ctx,
                    num_predict=self.settings.ollama_num_predict,
                )

                self._vector_store = Chroma(
                    collection_name=self.settings.chroma_collection,
                    embedding_function=embeddings,
                    persist_directory=str(self.settings.chroma_dir),
                    client_settings=ChromaSettings(anonymized_telemetry=False),
                )

                manifest = self._data_manifest(self.settings.data_dir)
                if self._index_is_current(manifest):
                    self._ready = True
                    self._last_error = None
                    return

                documents = self._load_documents(self.settings.data_dir)
                chunks = self._split_documents(documents)

                if chunks:
                    self._vector_store.reset_collection()
                    self._vector_store.add_documents(chunks)
                    self._write_manifest(manifest)

                self._ready = True
                self._last_error = None
            except Exception as exc:  # Ollama/model errors surface from embedding calls.
                self._ready = False
                self._last_error = str(exc)
                raise RagInitializationError(
                    "RAG initialization failed. Confirm Ollama is running and the "
                    f"{self.settings.chat_model!r} and {self.settings.embedding_model!r} "
                    "models are pulled."
                ) from exc

    def answer(self, question: str, history: list[ChatMessage]) -> str:
        quick_answer = self._quick_conversational_answer(question)
        if quick_answer:
            return quick_answer

        retrieval_question = self._expand_follow_up_question(question, history)

        if not self._ready:
            self.initialize()

        if self._vector_store is None or self._chat_model is None:
            raise RagInitializationError("RAG service is not initialized.")

        context = self._retrieve_context(retrieval_question)
        if not context:
            return NO_CONTEXT_ANSWER

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=f"Provided context:\n{context}"),
        ]
        messages.extend(self._format_history(history))
        messages.append(HumanMessage(content=question))

        response = self._chat_model.invoke(messages)
        return str(response.content).strip()

    def _quick_conversational_answer(self, question: str) -> str | None:
        normalized = question.strip().lower().strip(".! ")
        return ACKNOWLEDGEMENT_ANSWERS.get(normalized)

    def _expand_follow_up_question(self, question: str, history: list[ChatMessage]) -> str:
        normalized = question.strip().lower().strip(".! ")
        if normalized not in FOLLOW_UP_TERMS:
            return question

        last_user_message = self._last_user_message(history)
        if not last_user_message:
            return question

        return (
            f"The user replied '{question}' as a follow-up to this previous request: "
            f"{last_user_message}. Answer the previous request using the provided context."
        )

    def _last_user_message(self, history: list[ChatMessage]) -> str | None:
        for message in reversed(history):
            if message.role == "user" and message.content.strip():
                return message.content
        return None

    def _load_documents(self, data_dir: Path) -> list[Document]:
        docs: list[Document] = []
        for path in sorted(data_dir.glob("*.txt")):
            text = path.read_text(encoding="utf-8").strip()
            if text:
                docs.append(Document(page_content=text, metadata={"source": path.name}))
        return docs

    def _split_documents(self, documents: list[Document]) -> list[Document]:
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.settings.chunk_size,
            chunk_overlap=self.settings.chunk_overlap,
        )
        return splitter.split_documents(documents)

    def _data_manifest(self, data_dir: Path) -> dict[str, object]:
        files = []
        for path in sorted(data_dir.glob("*.txt")):
            stat = path.stat()
            files.append(
                {
                    "name": path.name,
                    "size": stat.st_size,
                    "mtime_ns": stat.st_mtime_ns,
                }
            )
        return {
            "collection": self.settings.chroma_collection,
            "chunk_size": self.settings.chunk_size,
            "chunk_overlap": self.settings.chunk_overlap,
            "files": files,
        }

    def _manifest_path(self) -> Path:
        return self.settings.chroma_dir / "index_manifest.json"

    def _index_is_current(self, manifest: dict[str, object]) -> bool:
        if self._vector_store is None or not self._manifest_path().exists():
            return False

        try:
            saved_manifest = json.loads(self._manifest_path().read_text(encoding="utf-8"))
            indexed_count = self._vector_store._collection.count()
        except Exception:
            return False

        return saved_manifest == manifest and indexed_count > 0

    def _write_manifest(self, manifest: dict[str, object]) -> None:
        self._manifest_path().write_text(
            json.dumps(manifest, indent=2, sort_keys=True),
            encoding="utf-8",
        )

    def _retrieve_context(self, question: str) -> str:
        if self._vector_store is None:
            return ""

        results = self._vector_store.similarity_search_with_relevance_scores(
            question,
            k=self.settings.retrieval_k,
        )
        relevant_docs = [
            doc
            for doc, score in results
            if score is None or score >= self.settings.min_relevance_score
        ]
        if not relevant_docs:
            return ""

        context_blocks = []
        total_chars = 0
        for index, doc in enumerate(relevant_docs, start=1):
            block = f"Context section {index}:\n{doc.page_content}"
            if total_chars + len(block) > self.settings.max_context_chars:
                break
            context_blocks.append(block)
            total_chars += len(block)
        return "\n\n".join(context_blocks)

    def _format_history(self, history: list[ChatMessage]) -> list[HumanMessage | AIMessage]:
        formatted: list[HumanMessage | AIMessage] = []
        for message in history:
            if message.role == "user":
                formatted.append(HumanMessage(content=message.content))
            elif message.role == "assistant":
                formatted.append(AIMessage(content=message.content))
        return formatted
