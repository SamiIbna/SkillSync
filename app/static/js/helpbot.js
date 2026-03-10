let isOpen = false;
let conversationId = null;

const btn = document.getElementById("ss-helpbot-btn");
const panel = document.getElementById("ss-helpbot-panel");
const closeBtn = document.getElementById("ss-helpbot-close");
const form = document.getElementById("ss-helpbot-form");
const input = document.getElementById("ss-helpbot-input");
const messagesEl = document.getElementById("ss-helpbot-messages");
const sourcesEl = document.getElementById("ss-helpbot-sources");
const quickEl = document.getElementById("ss-helpbot-quick");
const csrfToken = document.getElementById("ss-helpbot-csrf")?.value || "";

function togglePanel(open) {
  isOpen = open;
  if (!panel) return;
  panel.hidden = !open;
  btn?.setAttribute("aria-expanded", open ? "true" : "false");
  panel.setAttribute("aria-hidden", open ? "false" : "true");
  if (open && input) input.focus();
}

function addMessage(role, text) {
  if (!messagesEl) return null;
  const node = document.createElement("div");
  node.className = `ss-helpbot-msg ${role === "user" ? "ss-helpbot-msg--user" : "ss-helpbot-msg--bot"}`;
  node.textContent = text;
  messagesEl.appendChild(node);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return node;
}

function renderSources(sources) {
  if (!sourcesEl) return;
  if (!sources || !sources.length) {
    sourcesEl.hidden = true;
    sourcesEl.innerHTML = "";
    return;
  }

  const items = sources.map((item) => `<li>${item.title}</li>`).join("");
  sourcesEl.innerHTML = `<div class="ss-helpbot-sources__title">Used Help Articles</div><ul>${items}</ul>`;
  sourcesEl.hidden = false;
}

function renderQuickActions(actions) {
  if (!quickEl) return;
  quickEl.innerHTML = "";
  if (!actions || !actions.length) return;

  actions.forEach((action) => {
    const link = document.createElement("a");
    link.className = "btn btn--secondary btn--sm";
    link.href = action.href;
    link.textContent = action.label;
    quickEl.appendChild(link);
  });
}

btn?.addEventListener("click", () => togglePanel(!isOpen));
closeBtn?.addEventListener("click", () => togglePanel(false));

// Always start minimized, even if stale DOM/cache state renders it open.
togglePanel(false);

// Close on Escape.
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && isOpen) {
    togglePanel(false);
  }
});

// Close when clicking outside the widget.
document.addEventListener("click", (event) => {
  if (!isOpen) return;
  const target = event.target;
  if (!(target instanceof Node)) return;
  const insidePanel = panel?.contains(target);
  const insideButton = btn?.contains(target);
  if (!insidePanel && !insideButton) {
    togglePanel(false);
  }
});

form?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = (input?.value || "").trim();
  if (!text) return;

  addMessage("user", text);
  if (input) input.value = "";
  const pending = addMessage("assistant", "Thinking...");

  try {
    const res = await fetch("/api/help/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken,
      },
      body: JSON.stringify({
        message: text,
        conversation_id: conversationId,
        page: window.location.pathname,
      }),
    });

    const data = await res.json();
    if (!res.ok) {
      const msg = data?.error || "Unable to get a response right now.";
      if (pending) pending.textContent = msg;
      return;
    }

    conversationId = data.conversation_id || conversationId;
    if (pending) pending.textContent = data.answer || "No response.";
    renderSources(data.sources || []);
    renderQuickActions(data.quick_actions || []);
  } catch (_err) {
    if (pending) pending.textContent = "Error contacting help assistant.";
  }
});
