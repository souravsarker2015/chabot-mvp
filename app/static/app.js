const STORAGE_KEY = "bealiv-rag-chat-sessions";

const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const sendButton = document.querySelector("#send-button");
const messages = document.querySelector("#messages");
const emptyState = document.querySelector("#empty-state");
const statusPill = document.querySelector("#status");
const historyList = document.querySelector("#history-list");
const conversationTitle = document.querySelector("#conversation-title");
const newChatButton = document.querySelector("#new-chat-button");
const mobileNewChatButton = document.querySelector("#mobile-new-chat-button");
const clearHistoryButton = document.querySelector("#clear-history-button");
const themeToggle = document.querySelector("#theme-toggle");
const sidebarOpenButton = document.querySelector("#sidebar-open-button");
const sidebarCloseButton = document.querySelector("#sidebar-close-button");
const sidebarOverlay = document.querySelector("#sidebar-overlay");

let sessions = loadSessions();
let activeSessionId = sessions[0]?.id || createSession().id;
let currentTheme = loadTheme();

function loadTheme() {
  try {
    return localStorage.getItem("bealiv-rag-theme") || "light";
  } catch {
    return "light";
  }
}

function createId() {
  if (window.crypto?.randomUUID) {
    return window.crypto.randomUUID();
  }

  return `session-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function loadSessions() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

function saveSessions() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
  } catch {
    // The chat still works if storage is unavailable; history just will not persist.
  }
}

function createSession() {
  const session = {
    id: createId(),
    title: "New conversation",
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
    messages: [],
  };
  sessions.unshift(session);
  saveSessions();
  return session;
}

function getActiveSession() {
  return sessions.find((session) => session.id === activeSessionId);
}

function setStatus(text, mode = "ready") {
  const classes = {
    ready: "inline-flex min-w-24 items-center justify-center rounded-full bg-emerald-50 px-3 py-1.5 text-sm font-semibold text-emerald-700",
    loading: "inline-flex min-w-24 items-center justify-center rounded-full bg-amber-50 px-3 py-1.5 text-sm font-semibold text-amber-700",
    error: "inline-flex min-w-24 items-center justify-center rounded-full bg-red-50 px-3 py-1.5 text-sm font-semibold text-red-700",
  };
  statusPill.textContent = text;
  statusPill.className = classes[mode] || classes.ready;
}

function applyTheme(theme) {
  currentTheme = theme === "dark" ? "dark" : "light";
  document.body.classList.toggle("dark", currentTheme === "dark");
  try {
    localStorage.setItem("bealiv-rag-theme", currentTheme);
  } catch {
    // Ignore storage errors; the active theme can still apply for this page load.
  }

  if (themeToggle) {
    const isDark = currentTheme === "dark";
    themeToggle.textContent = isDark ? "☀" : "☾";
    themeToggle.setAttribute("aria-label", isDark ? "Switch to light theme" : "Switch to dark theme");
  }
}

function openSidebar() {
  document.body.classList.add("sidebar-open");
}

function closeSidebar() {
  document.body.classList.remove("sidebar-open");
}

function titleFromMessage(message) {
  const clean = message.trim().replace(/\s+/g, " ");
  if (!clean) return "New conversation";
  return clean.length > 44 ? `${clean.slice(0, 44)}...` : clean;
}

function formatTimestamp(value) {
  const date = new Date(value);
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function renderHistory() {
  historyList.innerHTML = "";

  if (!sessions.length) {
    const empty = document.createElement("p");
    empty.className = "px-2 py-3 text-sm text-slate-500";
    empty.textContent = "No conversations yet.";
    historyList.appendChild(empty);
    return;
  }

  sessions.forEach((session) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = [
      "history-item w-full rounded-lg border border-transparent px-3 py-3 text-left transition hover:border-slate-200 hover:bg-slate-50",
      session.id === activeSessionId ? "active" : "",
    ].join(" ");
    button.dataset.sessionId = session.id;

    const title = document.createElement("p");
    title.className = "history-title truncate text-sm font-semibold text-slate-800";
    title.textContent = session.title;

    const meta = document.createElement("p");
    meta.className = "mt-1 truncate text-xs text-slate-500";
    meta.textContent = `${session.messages.length} messages · ${formatTimestamp(session.updatedAt)}`;

    button.append(title, meta);
    historyList.appendChild(button);
  });
}

function renderMessages() {
  const session = getActiveSession();
  messages.querySelectorAll(".chat-message").forEach((node) => node.remove());

  conversationTitle.textContent = session?.title || "New conversation";
  emptyState.classList.toggle("hidden", Boolean(session?.messages.length));

  session?.messages.forEach((message) => {
    appendMessage(message.role, message.content, { persist: false });
  });

  messages.scrollTop = messages.scrollHeight;
}

function appendMessage(role, content, options = { persist: true }) {
  emptyState.classList.add("hidden");

  const article = document.createElement("article");
  article.className = `chat-message ${role}`;

  const bubble = document.createElement("div");
  bubble.className = "chat-bubble";
  bubble.textContent = content;

  article.appendChild(bubble);
  messages.appendChild(article);
  messages.scrollTop = messages.scrollHeight;

  if (options.persist) {
    const session = getActiveSession();
    session.messages.push({ role, content, createdAt: new Date().toISOString() });
    session.updatedAt = new Date().toISOString();
    if (role === "user" && session.title === "New conversation") {
      session.title = titleFromMessage(content);
      conversationTitle.textContent = session.title;
    }
    sessions = [session, ...sessions.filter((item) => item.id !== session.id)];
    saveSessions();
    renderHistory();
  }
}

function showLoadingMessage() {
  emptyState.classList.add("hidden");

  const article = document.createElement("article");
  article.className = "chat-message assistant loading";
  article.dataset.loadingMessage = "true";

  const bubble = document.createElement("div");
  bubble.className = "chat-bubble";
  bubble.setAttribute("aria-label", "Assistant is thinking");
  bubble.innerHTML = `
    <div class="typing-dots" aria-hidden="true">
      <span></span>
      <span></span>
      <span></span>
    </div>
  `;

  article.appendChild(bubble);
  messages.appendChild(article);
  messages.scrollTop = messages.scrollHeight;
  return article;
}

function removeLoadingMessage(node) {
  node?.remove();
}

async function sendMessage(message) {
  const response = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: activeSessionId }),
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "The chat request failed.");
  }

  return payload.answer;
}

function startNewChat() {
  activeSessionId = createSession().id;
  renderHistory();
  renderMessages();
  closeSidebar();
  input.focus();
}

function activateSession(sessionId) {
  activeSessionId = sessionId;
  renderHistory();
  renderMessages();
  closeSidebar();
  input.focus();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  await submitCurrentMessage();
});

async function submitCurrentMessage() {
  const message = input.value.trim();
  if (!message) return;

  appendMessage("user", message);
  input.value = "";
  input.disabled = true;
  sendButton.disabled = true;
  setStatus("Thinking", "loading");
  const loadingMessage = showLoadingMessage();

  try {
    const answer = await sendMessage(message);
    removeLoadingMessage(loadingMessage);
    appendMessage("assistant", answer);
    setStatus("Ready");
  } catch (error) {
    removeLoadingMessage(loadingMessage);
    appendMessage("assistant", error.message);
    setStatus("Error", "error");
  } finally {
    input.disabled = false;
    sendButton.disabled = false;
    input.focus();
  }
}

historyList.addEventListener("click", (event) => {
  const button = event.target.closest("[data-session-id]");
  if (!button) return;
  activateSession(button.dataset.sessionId);
});

newChatButton?.addEventListener("click", startNewChat);
mobileNewChatButton?.addEventListener("click", startNewChat);

clearHistoryButton?.addEventListener("click", () => {
  sessions = [];
  activeSessionId = createSession().id;
  renderHistory();
  renderMessages();
});

themeToggle?.addEventListener("click", () => {
  applyTheme(currentTheme === "dark" ? "light" : "dark");
});

sidebarOpenButton?.addEventListener("click", openSidebar);
sidebarCloseButton?.addEventListener("click", closeSidebar);
sidebarOverlay?.addEventListener("click", closeSidebar);

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closeSidebar();
  }
});

document.querySelectorAll(".suggestion").forEach((button) => {
  button.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    input.value = button.textContent.trim();
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.focus();
  });
});

renderHistory();
renderMessages();
applyTheme(currentTheme);
setStatus("Ready");
