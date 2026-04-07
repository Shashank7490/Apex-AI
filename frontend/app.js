const API_BASE = "http://localhost:8000";
const APP_NAME = "APEX";
let conversationHistory = [];
let isWaiting = false;

// ── Status check ──────────────────────────────────────────────────────

async function checkStatus() {
  try {
    const res = await fetch(`${API_BASE}/health`);
    const data = await res.json();
    const dot = document.getElementById("statusDot");
    const label = document.getElementById("statusLabel");

    if (data.ollama_running && data.model_ready) {
      dot.className = "status-dot online";
      label.textContent = "Model Ready";
    } else if (data.ollama_running) {
      dot.className = "status-dot offline";
      label.textContent = "Model Not Loaded";
    } else {
      dot.className = "status-dot offline";
      label.textContent = "Ollama Offline";
    }
  } catch {
    document.getElementById("statusDot").className = "status-dot offline";
    document.getElementById("statusLabel").textContent = "Backend Offline";
  }
}

// Check status on load and every 10 seconds
checkStatus();
setInterval(checkStatus, 10000);

// ── Send message ──────────────────────────────────────────────────────
async function sendMessage() {
  const input = document.getElementById("userInput");
  const message = input.value.trim();

  if (!message || isWaiting) return;

  input.value = "";
  input.style.height = "auto";
  isWaiting = true;
  document.getElementById("sendBtn").disabled = true;

  // Add user message
  appendMessage("user", message);

  // Add empty AI bubble that we'll stream into
  const aiMessageId = "ai-" + Date.now();
  appendStreamingMessage(aiMessageId);

  let fullResponse = "";

  try {
    const response = await fetch(`${API_BASE}/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: message,
        history: conversationHistory
      })
    });

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop(); // Keep incomplete line in buffer

      for (const line of lines) {
        if (line.startsWith("data: ")) {
          try {
            const data = JSON.parse(line.slice(6));

            if (data.error) {
              updateStreamingMessage(aiMessageId, "Something went wrong: " + data.error);
              break;
            }

            if (data.token) {
              fullResponse += data.token;
              updateStreamingMessage(aiMessageId, fullResponse);
            }

            if (data.done) {
              // Update conversation history
              conversationHistory = conversationHistory.concat([
                { role: "user", content: message },
                { role: "assistant", content: fullResponse }
              ]);
              finalizeStreamingMessage(aiMessageId, fullResponse);
            }

          } catch (e) {
            // Skip malformed events
          }
        }
      }
    }

  } catch (err) {
    updateStreamingMessage(aiMessageId, "Connection error. Make sure the backend is running.");
  }

  isWaiting = false;
  document.getElementById("sendBtn").disabled = false;
  input.focus();
}

// ── UI helpers ────────────────────────────────────────────────────────

function appendMessage(role, content) {
  const messages = document.getElementById("messages");

  const wrapper = document.createElement("div");
  wrapper.className = `message ${role}`;

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  bubble.innerHTML = formatMessage(content);

  wrapper.appendChild(bubble);
  messages.appendChild(wrapper);
  scrollToBottom();
}

function appendStreamingMessage(id) {
  const messages = document.getElementById("messages");
  const wrapper = document.createElement("div");
  wrapper.className = "message ai";
  wrapper.id = id;

  const bubble = document.createElement("div");
  bubble.className = "message-bubble streaming";
  bubble.innerHTML = `<div class="typing-indicator">
    <span></span><span></span><span></span>
  </div>`;

  wrapper.appendChild(bubble);
  messages.appendChild(wrapper);
  scrollToBottom();
}

function updateStreamingMessage(id, content) {
  const wrapper = document.getElementById(id);
  if (!wrapper) return;
  const bubble = wrapper.querySelector(".message-bubble");
  if (!bubble) return;
  bubble.innerHTML = formatMessage(content) + `<span class="cursor">▋</span>`;
  scrollToBottom();
}

function finalizeStreamingMessage(id, content) {
  const wrapper = document.getElementById(id);
  if (!wrapper) return;
  const bubble = wrapper.querySelector(".message-bubble");
  if (!bubble) return;
  bubble.classList.remove("streaming");
  bubble.innerHTML = formatMessage(content);
  scrollToBottom();
}

function formatMessage(text) {
  // Basic formatting — bold, line breaks
  return text
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.*?)\*/g, "<em>$1</em>")
    .replace(/\n\n/g, "</p><p>")
    .replace(/\n/g, "<br>")
    .replace(/^/, "<p>")
    .replace(/$/, "</p>");
}

function appendTyping() {
  const messages = document.getElementById("messages");
  const id = "typing-" + Date.now();

  const wrapper = document.createElement("div");
  wrapper.className = "message ai";
  wrapper.id = id;

  const bubble = document.createElement("div");
  bubble.className = "message-bubble";
  bubble.innerHTML = `
    <div class="typing-indicator">
      <span></span><span></span><span></span>
    </div>`;

  wrapper.appendChild(bubble);
  messages.appendChild(wrapper);
  scrollToBottom();
  return id;
}

function removeTyping(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
}

function scrollToBottom() {
  const messages = document.getElementById("messages");
  messages.scrollTop = messages.scrollHeight;
}

// ── Keyboard shortcut ─────────────────────────────────────────────────

document.getElementById("userInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

// Auto-resize textarea as user types
document.getElementById("userInput").addEventListener("input", function () {
  this.style.height = "auto";
  this.style.height = Math.min(this.scrollHeight, 140) + "px";
});