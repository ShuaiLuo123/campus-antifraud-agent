(async () => {
  "use strict";

  const list = document.getElementById("knowledge-list");

  function showEmpty(message) {
    list.innerHTML = "";
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = message;
    list.appendChild(empty);
  }

  try {
    const response = await fetch("/api/knowledge");
    const data = await response.json();

    if (!response.ok) {
      throw new Error("load failed");
    }

    const documents = Array.isArray(data.documents) ? data.documents : [];
    if (documents.length === 0) {
      showEmpty("知识库为空。");
      return;
    }

    list.innerHTML = "";

    documents.forEach((doc) => {
      const card = document.createElement("article");
      card.className = "doc-card";

      const head = document.createElement("div");
      head.className = "doc-head";

      const left = document.createElement("div");

      const title = document.createElement("h2");
      title.className = "doc-title";
      title.textContent = doc.title || doc.file || "资料";
      left.appendChild(title);

      const meta = document.createElement("div");
      meta.className = "doc-meta";
      meta.textContent = `${doc.file || "未知文件"} · ${(doc.chunks || []).length} 个片段`;
      left.appendChild(meta);

      head.appendChild(left);

      if (doc.url) {
        const link = document.createElement("a");
        link.className = "source-link";
        link.href = doc.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "原始来源";
        head.appendChild(link);
      }

      card.appendChild(head);

      if (doc.source_note) {
        const note = document.createElement("p");
        note.className = "doc-note";
        note.textContent = doc.source_note;
        card.appendChild(note);
      }

      const chunks = Array.isArray(doc.chunks) ? doc.chunks : [];
      const visibleChunks = chunks.slice(0, 6);
      const chunkList = document.createElement("div");
      chunkList.className = "chunk-list";

      visibleChunks.forEach((text, index) => {
        const chunk = document.createElement("div");
        chunk.className = "chunk";
        chunk.textContent = `${index + 1}. ${text}`;
        chunkList.appendChild(chunk);
      });

      card.appendChild(chunkList);

      if (chunks.length > visibleChunks.length) {
        const more = document.createElement("p");
        more.className = "more-chunks";
        more.textContent = `还有 ${chunks.length - visibleChunks.length} 个片段，完整内容见项目 data/knowledge 目录。`;
        card.appendChild(more);
      }

      list.appendChild(card);
    });
  } catch (error) {
    showEmpty("知识库加载失败，请刷新重试。");
  }
})();
