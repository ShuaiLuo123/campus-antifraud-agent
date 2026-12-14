(() => {
  "use strict";

  const chat = document.getElementById("chat");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("message-input");
  const sendBtn = document.getElementById("send-btn");
  const clearBtn = document.getElementById("clear-btn");
  const quickButtons = document.querySelectorAll(".quick-btn");

  const WELCOME =
    "你好，我是“校园反诈哨兵”。你可以把遇到的可疑短信、聊天记录或链接文字发给我，也可以直接问常见诈骗类型、被骗后怎么办。请不要输入密码、验证码、身份证号、银行卡号等敏感信息。";

  let history = [];
  let loading = false;

  function escapeHtml(text) {
    return text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function formatText(text) {
    return escapeHtml(text)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");
  }

  function scrollToBottom() {
    chat.scrollTop = chat.scrollHeight;
  }

  function addMessage(role, text, sources) {
    const messageEl = document.createElement("div");
    messageEl.className = `message ${role}`;

    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = role === "user" ? "你" : "AI";

    const content = document.createElement("div");
    content.className = "content";

    if (role === "bot") {
      const meta = document.createElement("div");
      meta.className = "meta";
      const tag = document.createElement("span");
      tag.className = "ai-tag";
      tag.textContent = "AI 生成";
      meta.appendChild(tag);
      content.appendChild(meta);
    }

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    if (role === "bot") {
      bubble.innerHTML = formatText(text);
    } else {
      bubble.textContent = text;
    }
    content.appendChild(bubble);

    if (role === "bot" && Array.isArray(sources) && sources.length > 0) {
      const sourceBox = document.createElement("div");
      sourceBox.className = "sources";

      const label = document.createElement("div");
      label.className = "sources-label";
      label.textContent = "参考资料";
      sourceBox.appendChild(label);

      sources.forEach((source, index) => {
        const item = document.createElement("div");
        item.className = "source-item";

        const title = document.createElement("div");
        title.className = "source-title";
        title.textContent = `[${index + 1}] ${source.title || source.file || "资料"}`;
        item.appendChild(title);

        if (source.source_note) {
          const note = document.createElement("div");
          note.className = "source-note";
          note.textContent = source.source_note;
          item.appendChild(note);
        }

        if (source.snippet) {
          const snippet = document.createElement("div");
          snippet.className = "source-snippet";
          snippet.textContent = source.snippet;
          item.appendChild(snippet);
        }

        if (source.url) {
          const link = document.createElement("a");
          link.className = "source-link";
          link.href = source.url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = "查看来源";
          item.appendChild(link);
        }

        sourceBox.appendChild(item);
      });

      content.appendChild(sourceBox);
    }

    messageEl.appendChild(avatar);
    messageEl.appendChild(content);
    chat.appendChild(messageEl);
    scrollToBottom();
  }

  function addLoading() {
    const messageEl = document.createElement("div");
    messageEl.className = "message bot loading";
    messageEl.innerHTML =
      '<div class="avatar">AI</div><div class="content"><div class="bubble">正在检索资料并生成回答' +
      '<span class="dots"><span>.</span><span>.</span><span>.</span></span></div></div>';
    chat.appendChild(messageEl);
    scrollToBottom();
    return messageEl;
  }

  function resetChat() {
    chat.innerHTML = "";
    history = [];
    addMessage("bot", WELCOME, []);
  }

  function resetInputHeight() {
    input.style.height = "auto";
  }

  async function sendMessage(text) {
    const message = (text || "").trim();
    if (!message || loading) {
      return;
    }

    loading = true;
    sendBtn.disabled = true;
    input.disabled = true;

    const priorHistory = history.slice(-6);
    addMessage("user", message, []);
    history.push({ role: "user", content: message });

    input.value = "";
    resetInputHeight();

    const loadingEl = addLoading();

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, history: priorHistory }),
      });

      const data = await response.json().catch(() => ({}));
      loadingEl.remove();

      if (!response.ok) {
        addMessage("bot", `请求失败：${data.error || "请稍后重试"}`, []);
        return;
      }

      addMessage("bot", data.answer || "没有收到回答，请稍后重试。", data.sources || []);
      history.push({ role: "assistant", content: data.answer || "" });
    } catch (error) {
      loadingEl.remove();
      addMessage("bot", "网络异常，请检查服务是否启动后再试。", []);
    } finally {
      loading = false;
      sendBtn.disabled = false;
      input.disabled = false;
      input.focus();
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage(input.value);
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendMessage(input.value);
    }
  });

  input.addEventListener("input", () => {
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 140)}px`;
  });

  quickButtons.forEach((button) => {
    button.addEventListener("click", () => {
      if (loading) {
        return;
      }
      input.value = button.dataset.prompt || "";
      sendMessage(input.value);
    });
  });

  clearBtn.addEventListener("click", () => {
    if (loading) {
      return;
    }
    resetChat();
    input.focus();
  });

  resetChat();
  input.focus();
})();
