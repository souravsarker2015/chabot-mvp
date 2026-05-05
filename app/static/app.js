const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const sendButton = document.querySelector("#send-button");
const messages = document.querySelector("#messages");
const statusPill = document.querySelector("#status");

function setStatus(text, mode = "ready") {
  statusPill.textContent = text;
  statusPill.className = `status ${mode === "ready" ? "" : mode}`;
}

function appendMessage(role, content) {
  const article = document.createElement("article");
  article.className = `message ${role}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = content;

  article.appendChild(bubble);
  messages.appendChild(article);
  messages.scrollTop = messages.scrollHeight;
}

async function sendMessage(message) {
  const response = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });

  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "The chat request failed.");
  }

  return payload.answer;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const message = input.value.trim();
  if (!message) return;

  appendMessage("user", message);
  input.value = "";
  input.disabled = true;
  sendButton.disabled = true;
  setStatus("Thinking", "loading");

  try {
    const answer = await sendMessage(message);
    appendMessage("assistant", answer);
    setStatus("Ready");
  } catch (error) {
    appendMessage("assistant", error.message);
    setStatus("Error", "error");
  } finally {
    input.disabled = false;
    sendButton.disabled = false;
    input.focus();
  }
});
