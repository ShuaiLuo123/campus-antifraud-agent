(() => {
  "use strict";

  const tabs = document.querySelectorAll(".tab");
  const panels = document.querySelectorAll(".tab-panel");
  const reportForm = document.getElementById("report-form");
  const reportInput = document.getElementById("report-input");
  const reportBtn = document.getElementById("report-btn");
  const reportClearBtn = document.getElementById("report-clear-btn");
  const reportResult = document.getElementById("report-result");
  const exampleButtons = document.querySelectorAll(".example-btn");
  const clearChatBtn = document.getElementById("clear-btn");

  const EXAMPLES = {
    "刷单返利":
      "您好，我们是XX兼职平台，招聘线上刷单员，动动手指日赚300元。先做小任务返现，大额任务需要先垫付，完成任务后连本带利返还。",
    "冒充客服":
      "您好，您购买的商品有质量问题，我们将为您三倍退款，请点击链接填写银行卡信息，客服会联系您办理理赔。",
    "冒充公检法":
      "我是XX市公安局民警，你涉嫌一起洗钱案件，请配合调查，将资金转入安全账户，否则将冻结你的账户。",
    "注销校园贷":
      "我是XX金融平台客服，你学生时期注册过校园贷，不注销会影响征信，请把额度提现后转到指定账户注销。",
  };

  const RISK_LABELS = { 高: "高风险", 中: "中风险", 低: "低风险" };
  const RISK_CLASSES = { 高: "risk-high", 中: "risk-medium", 低: "risk-low" };
  const MODE_LABELS = {
    mock: "演示模式",
    fallback: "知识库兜底",
    guardrail: "安全拦截",
  };

  let currentReport = null;

  function switchTab(name) {
    tabs.forEach((tab) => {
      const active = tab.dataset.tab === name;
      tab.classList.toggle("active", active);
      tab.setAttribute("aria-selected", active ? "true" : "false");
    });
    panels.forEach((panel) => {
      panel.classList.toggle("active", panel.id === `panel-${name}`);
    });
    if (clearChatBtn) {
      clearChatBtn.hidden = name !== "chat";
    }
    if (name === "report") {
      reportInput.focus();
    }
    try {
      history.replaceState(null, "", `#${name}`);
    } catch (error) {
      /* ignore */
    }
  }

  function createSection(title, items, ordered, emptyText) {
    const section = document.createElement("section");
    section.className = "report-section";

    const heading = document.createElement("h3");
    heading.textContent = title;
    section.appendChild(heading);

    if (Array.isArray(items) && items.length > 0) {
      const list = document.createElement(ordered ? "ol" : "ul");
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

  function renderSources(container, sources) {
    if (!Array.isArray(sources) || sources.length === 0) {
      return;
    }
    const box = document.createElement("div");
    box.className = "sources";

    const label = document.createElement("div");
    label.className = "sources-label";
    label.textContent = "参考资料";
    box.appendChild(label);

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

      box.appendChild(item);
    });

    container.appendChild(box);
  }

  function renderReport(data) {
    reportResult.innerHTML = "";
    reportResult.hidden = false;

    const printHeader = document.createElement("div");
    printHeader.className = "report-print-header";
    printHeader.textContent = "校园反诈哨兵 · 可疑信息鉴定报告";
    reportResult.appendChild(printHeader);

    const head = document.createElement("div");
    head.className = "report-head";

    const risk = data.risk_level || "无法判断";
    const riskBadge = document.createElement("span");
    riskBadge.className = `risk-badge ${RISK_CLASSES[risk] || "risk-unknown"}`;
    riskBadge.textContent = RISK_LABELS[risk] || "无法判断";
    head.appendChild(riskBadge);

    const type = document.createElement("span");
    type.className = "report-type";
    type.textContent = `疑似：${data.scam_type || "暂未匹配到明确骗局类型"}`;
    head.appendChild(type);

    const aiTag = document.createElement("span");
    aiTag.className = "ai-tag";
    aiTag.textContent = "AI 生成";
    head.appendChild(aiTag);

    if (MODE_LABELS[data.mode]) {
      const modeTag = document.createElement("span");
      modeTag.className = "report-mode";
      modeTag.textContent = MODE_LABELS[data.mode];
      head.appendChild(modeTag);
    }

    reportResult.appendChild(head);

    const summary = document.createElement("p");
    summary.className = "report-summary";
    summary.textContent = data.summary || "根据现有信息无法给出明确结论，建议通过官方渠道核实。";
    reportResult.appendChild(summary);

    const grid = document.createElement("div");
    grid.className = "report-grid";
    grid.appendChild(
      createSection("可疑点", data.red_flags, false, "暂未发现明显可疑点。")
    );
    grid.appendChild(
      createSection("建议动作", data.actions, true, "请先停止操作，通过官方渠道核实。")
    );
    grid.appendChild(
      createSection(
        "官方核实渠道",
        data.verify_channels,
        false,
        "110 / 96110 / 学校保卫处"
      )
    );
    reportResult.appendChild(grid);

    renderSources(reportResult, data.sources);

    const footer = document.createElement("div");
    footer.className = "report-footer";

    const printBtn = document.createElement("button");
    printBtn.type = "button";
    printBtn.className = "secondary-btn";
    printBtn.textContent = "打印/保存 PDF";
    printBtn.addEventListener("click", () => window.print());
    footer.appendChild(printBtn);

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "secondary-btn";
    copyBtn.textContent = "复制报告";
    copyBtn.addEventListener("click", () => copyReport(data, copyBtn));
    footer.appendChild(copyBtn);

    reportResult.appendChild(footer);
  }

  function copyReport(data, button) {
    const lines = [
      "【可疑信息鉴定报告】",
      `风险等级：${data.risk_level || "无法判断"}`,
      `疑似类型：${data.scam_type || "暂未匹配到明确骗局类型"}`,
      `结论：${data.summary || ""}`,
      "",
      "可疑点：",
      ...(Array.isArray(data.red_flags) && data.red_flags.length
        ? data.red_flags.map((item) => `- ${item}`)
        : ["- 暂未发现明显可疑点"]),
      "",
      "建议动作：",
      ...(Array.isArray(data.actions) && data.actions.length
        ? data.actions.map((item, index) => `${index + 1}. ${item}`)
        : ["1. 请先停止操作，通过官方渠道核实"]),
      "",
      "官方核实渠道：",
      ...(Array.isArray(data.verify_channels) && data.verify_channels.length
        ? data.verify_channels.map((item) => `- ${item}`)
        : ["- 110", "- 96110", "- 学校保卫处"]),
      "",
      "本报告由 AI 生成，仅供反诈宣传教育参考；如遇诈骗或紧急情况，请拨打 110 或 96110。",
    ];

    if (Array.isArray(data.sources) && data.sources.length > 0) {
      lines.push("", "参考资料：");
      data.sources.forEach((source, index) => {
        lines.push(`- [${index + 1}] ${source.title || source.file || "资料"}`);
      });
    }

    const text = lines.join("\n");
    const done = () => {
      if (!button) {
        return;
      }
      const original = button.textContent;
      button.textContent = "已复制";
      setTimeout(() => {
        button.textContent = original;
      }, 1500);
    };

    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
    } else {
      fallbackCopy(text, done);
    }
  }

  function fallbackCopy(text, done) {
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.appendChild(textarea);
    textarea.select();
    try {
      document.execCommand("copy");
      done();
    } catch (error) {
      /* ignore */
    }
    textarea.remove();
  }

  function showError(message) {
    reportResult.hidden = false;
    reportResult.innerHTML = "";
    const error = document.createElement("div");
    error.className = "report-error";
    error.textContent = message;
    reportResult.appendChild(error);
  }

  async function generateReport() {
    const message = reportInput.value.trim();
    if (!message) {
      showError("请先粘贴一段可疑短信、聊天记录或链接文字。");
      return;
    }
    if (message.length > 3000) {
      showError("内容太长了，请控制在 3000 字以内。");
      return;
    }

    reportBtn.disabled = true;
    reportBtn.textContent = "分析中…";
    reportResult.hidden = false;
    reportResult.innerHTML = '<div class="report-loading">正在分析风险信号…</div>';

    try {
      const response = await fetch("/api/report", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        showError(data.error || "生成失败，请稍后重试。");
        return;
      }
      currentReport = data;
      renderReport(data);
    } catch (error) {
      showError("网络异常，请检查服务是否启动后再试。");
    } finally {
      reportBtn.disabled = false;
      reportBtn.textContent = "生成鉴定报告";
    }
  }

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => switchTab(tab.dataset.tab));
  });

  reportForm.addEventListener("submit", (event) => {
    event.preventDefault();
    generateReport();
  });

  reportClearBtn.addEventListener("click", () => {
    reportInput.value = "";
    reportResult.hidden = true;
    reportResult.innerHTML = "";
    currentReport = null;
    reportInput.focus();
  });

  exampleButtons.forEach((button) => {
    button.addEventListener("click", () => {
      reportInput.value = EXAMPLES[button.dataset.example] || "";
      reportResult.hidden = true;
      reportResult.innerHTML = "";
      currentReport = null;
      reportInput.focus();
    });
  });

  const params = new URLSearchParams(window.location.search);
  const hashTab = window.location.hash.replace("#", "");
  const demo = params.get("demo");
  const initialTab = ["chat", "report", "drill"].includes(hashTab)
    ? hashTab
    : demo === "drill"
    ? "drill"
    : demo === "1"
    ? "report"
    : "chat";
  switchTab(initialTab);

  if (demo === "1") {
    reportInput.value = EXAMPLES["刷单返利"];
    generateReport();
  }
})();
