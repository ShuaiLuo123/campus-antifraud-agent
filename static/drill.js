(() => {
  "use strict";

  const scenariosEl = document.getElementById("drill-scenarios");
  const roomEl = document.getElementById("drill-room");
  const titleEl = document.getElementById("drill-title");
  const turnEl = document.getElementById("drill-turn");
  const chatEl = document.getElementById("drill-chat");
  const inputEl = document.getElementById("drill-input");
  const sendBtn = document.getElementById("drill-send");
  const endBtn = document.getElementById("drill-end");
  const inputRow = document.getElementById("drill-input-row");
  const debriefEl = document.getElementById("drill-debrief");
  const restartBtn = document.getElementById("drill-restart");

  const MODE_LABELS = {
    mock: "规则复盘",
    llm: "AI 复盘",
    fallback: "规则兜底",
    guardrail: "安全拦截",
  };

  let scenarios = [];
  let current = null;
  let history = [];
  let turn = 0;
  let busy = false;
  let done = false;

  function addDrillMessage(role, text) {
    const messageEl = document.createElement("div");
    messageEl.className = `message ${role === "scammer" ? "scammer" : "user"}`;

    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = role === "scammer" ? "骗" : "你";

    const content = document.createElement("div");
    content.className = "content";

    if (role === "scammer") {
      const meta = document.createElement("div");
      meta.className = "meta";
      const tag = document.createElement("span");
      tag.className = "drill-meta-tag";
      tag.textContent = "模拟骗子（脚本）";
      meta.appendChild(tag);
      content.appendChild(meta);
    }

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = text;
    content.appendChild(bubble);

    messageEl.appendChild(avatar);
    messageEl.appendChild(content);
    chatEl.appendChild(messageEl);
    chatEl.scrollTop = chatEl.scrollHeight;
  }

  function setTurn(value) {
    turn = value;
    turnEl.textContent = `第 ${value} / ${current ? current.max_turns : 3} 轮`;
  }

  function renderScenarios() {
    scenariosEl.innerHTML = "";
    if (!scenarios.length) {
      const empty = document.createElement("p");
      empty.className = "empty";
      empty.textContent = "暂时没有可用的陪练场景。";
      scenariosEl.appendChild(empty);
      return;
    }

    scenarios.forEach((scenario) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "scenario-card";

      const title = document.createElement("h3");
      title.textContent = scenario.title;
      card.appendChild(title);

      const desc = document.createElement("p");
      desc.textContent = scenario.description;
      card.appendChild(desc);

      const start = document.createElement("span");
      start.className = "scenario-start";
      start.textContent = "开始陪练 →";
      card.appendChild(start);

      card.addEventListener("click", () => startScenario(scenario));
      scenariosEl.appendChild(card);
    });
  }

  function startScenario(scenario) {
    current = scenario;
    history = [{ role: "scammer", content: scenario.opening }];
    turn = 0;
    busy = false;
    done = false;

    scenariosEl.hidden = true;
    roomEl.hidden = false;
    inputRow.hidden = false;
    debriefEl.hidden = true;
    debriefEl.innerHTML = "";
    restartBtn.hidden = true;
    titleEl.textContent = scenario.title;
    setTurn(0);
    chatEl.innerHTML = "";
    addDrillMessage("scammer", scenario.opening);
    inputEl.value = "";
    inputEl.focus();
  }

  function resetDrill() {
    current = null;
    history = [];
    turn = 0;
    busy = false;
    done = false;

    scenariosEl.hidden = false;
    roomEl.hidden = true;
    inputRow.hidden = false;
    debriefEl.hidden = true;
    debriefEl.innerHTML = "";
    restartBtn.hidden = true;
    inputEl.value = "";
    chatEl.innerHTML = "";
    renderScenarios();
  }

  function createDebriefSection(title, items, emptyText) {
    const section = document.createElement("section");
    section.className = "report-section";

    const heading = document.createElement("h3");
    heading.textContent = title;
    section.appendChild(heading);

    if (Array.isArray(items) && items.length > 0) {
      const list = document.createElement("ul");
      items.forEach((item) => {
        const li = document.createElement("li");
        li.textContent = item;
        list.appendChild(li);
      });
      section.appendChild(list);
    } else {
      const empty = document.createElement("p");
      empty.className = "report-empty-small";
      empty.textContent = emptyText;
      section.appendChild(empty);
    }

    return section;
  }

  function showDebrief(debrief, mode) {
    if (!debrief) {
      debriefEl.hidden = false;
      debriefEl.innerHTML = '<div class="report-error">没有收到复盘结果，请重新试一次。</div>';
      return;
    }

    debriefEl.innerHTML = "";
    debriefEl.hidden = false;

    const head = document.createElement("div");
    head.className = "debrief-head";

    const score = document.createElement("div");
    score.className = "debrief-score";
    score.textContent = `${debrief.score ?? 0} 分`;
    head.appendChild(score);

    const title = document.createElement("div");
    title.className = "debrief-title";
    title.textContent = "AI 复盘";
    head.appendChild(title);

    if (MODE_LABELS[mode]) {
      const modeTag = document.createElement("span");
      modeTag.className = "report-mode";
      modeTag.textContent = MODE_LABELS[mode];
      head.appendChild(modeTag);
    }

    debriefEl.appendChild(head);

    const summary = document.createElement("p");
    summary.className = "debrief-summary";
    summary.textContent =
      debrief.summary || "根据这次模拟对话，建议先停止操作，通过官方渠道核实。";
    debriefEl.appendChild(summary);

    const grid = document.createElement("div");
    grid.className = "report-grid";
    grid.appendChild(
      createDebriefSection("做得好的地方", debrief.good, "这次没有发现明确的正确动作。")
    );
    grid.appendChild(
      createDebriefSection("需要注意的地方", debrief.risky, "没有发现明显风险，继续保持。")
    );
    grid.appendChild(
      createDebriefSection("正确做法", debrief.correct_actions, "请先停止操作，通过官方渠道核实。")
    );
    debriefEl.appendChild(grid);

    inputRow.hidden = true;
    restartBtn.hidden = false;
    done = true;
    debriefEl.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function sendReply(textOverride) {
    if (busy || done || !current) {
      return;
    }

    const message = (textOverride ?? inputEl.value).trim();
    if (!message) {
      inputEl.focus();
      return;
    }

    busy = true;
    sendBtn.disabled = true;
    endBtn.disabled = true;

    const historyForServer = history.slice();
    addDrillMessage("user", message);
    history.push({ role: "user", content: message });
    inputEl.value = "";

    try {
      const response = await fetch("/api/drill", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scenario: current.id,
          history: historyForServer,
          message,
          end: false,
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        addDrillMessage("scammer", data.error || "请求失败，请稍后重试。");
        return;
      }
      if (data.reply) {
        addDrillMessage("scammer", data.reply);
        history.push({ role: "scammer", content: data.reply });
      }
      setTurn(data.turn ?? turn + 1);
      if (data.done) {
        showDebrief(data.debrief, data.mode);
      }
    } catch (error) {
      addDrillMessage("scammer", "网络异常，请检查服务是否启动后再试。");
    } finally {
      busy = false;
      sendBtn.disabled = false;
      endBtn.disabled = false;
      if (!done) {
        inputEl.focus();
      }
    }
  }

  async function endDrill() {
    if (busy || done || !current) {
      return;
    }

    busy = true;
    sendBtn.disabled = true;
    endBtn.disabled = true;

    try {
      const response = await fetch("/api/drill", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scenario: current.id,
          history: history.slice(),
          message: "",
          end: true,
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        addDrillMessage("scammer", data.error || "请求失败，请稍后重试。");
        return;
      }
      setTurn(data.turn ?? turn);
      showDebrief(data.debrief, data.mode);
    } catch (error) {
      addDrillMessage("scammer", "网络异常，请检查服务是否启动后再试。");
    } finally {
      busy = false;
      sendBtn.disabled = false;
      endBtn.disabled = false;
    }
  }

  async function loadScenarios() {
    try {
      const response = await fetch("/api/drill/scenarios");
      const data = await response.json();
      scenarios = Array.isArray(data.scenarios) ? data.scenarios : [];
    } catch (error) {
      scenarios = [];
    }
    renderScenarios();
  }

  sendBtn.addEventListener("click", () => sendReply());
  endBtn.addEventListener("click", endDrill);
  restartBtn.addEventListener("click", resetDrill);
  inputEl.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendReply();
    }
  });

  const params = new URLSearchParams(window.location.search);
  const autoDemo = params.get("demo") === "drill";

  loadScenarios().then(async () => {
    if (!autoDemo) {
      return;
    }
    const scenario = scenarios.find((item) => item.id === "shuadan") || scenarios[0];
    if (!scenario) {
      return;
    }
    startScenario(scenario);
    await sendReply("我不垫付，我要先核实。");
    await sendReply("我不会继续做任务，我要告诉辅导员。");
    await sendReply("我不转账，再这样我就报警。");
  });
})();
