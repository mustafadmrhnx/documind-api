const API_BASE = "/api/v1";

const state = {
  activeDocumentId: null,
  activeDocumentText: "",
  activeTitle: "Hızlı AI Sohbet",
  documents: [],
  messages: [],
  useWebSearch: false,
  useStream: true,  // Streaming varsayılan açık
  busy: false,
};

// DOM elements
const dropZone = document.getElementById("dropZone");
const mainDropTarget = document.getElementById("mainDropTarget");
const dragOverlay = document.getElementById("dragOverlay");
const fileInput = document.getElementById("fileInput");
const attachBtn = document.getElementById("attachBtn");
const webSearchToggle = document.getElementById("webSearchToggle");
const streamToggle = document.getElementById("streamToggle");
const documentList = document.getElementById("documentList");
const docCount = document.getElementById("docCount");
const generalChatBtn = document.getElementById("generalChatBtn");
const activeTitle = document.getElementById("activeTitle");
const activeSubtitle = document.getElementById("activeSubtitle");
const deleteActiveBtn = document.getElementById("deleteActiveBtn");
const exportChatBtn = document.getElementById("exportChatBtn");
const themeToggleBtn = document.getElementById("themeToggleBtn");
const messagesEl = document.getElementById("messages");
const welcomeCard = document.getElementById("welcomeCard");
const docQuickPrompts = document.getElementById("docQuickPrompts");
const chatForm = document.getElementById("chatForm");
const promptInput = document.getElementById("promptInput");
const sendBtn = document.getElementById("sendBtn");
const toastEl = document.getElementById("toast");
const sourceModal = document.getElementById("sourceModal");
const sourceModalTitle = document.getElementById("sourceModalTitle");
const sourceModalSubtitle = document.getElementById("sourceModalSubtitle");
const sourceModalBody = document.getElementById("sourceModalBody");
const closeSourceModal = document.getElementById("closeSourceModal");

let toastTimer = null;

// Theme initialization
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  themeToggleBtn.textContent = theme === "dark" ? "☀️" : "🌙";
  localStorage.setItem("documind-theme", theme);
}

const savedTheme = localStorage.getItem("documind-theme");
const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
applyTheme(savedTheme || (prefersDark ? "dark" : "light"));

themeToggleBtn.addEventListener("click", () => {
  const current = document.documentElement.getAttribute("data-theme") || "light";
  applyTheme(current === "dark" ? "light" : "dark");
});

webSearchToggle.addEventListener("click", () => {
  state.useWebSearch = !state.useWebSearch;
  webSearchToggle.classList.toggle("active", state.useWebSearch);
  webSearchToggle.setAttribute("aria-pressed", String(state.useWebSearch));
  showToast(
    state.useWebSearch
      ? "Google Web Araması açıldı — internet kaynakları gösterilecek."
      : "Google Web Araması kapatıldı."
  );
});

streamToggle.addEventListener("click", () => {
  state.useStream = !state.useStream;
  streamToggle.classList.toggle("active", state.useStream);
  streamToggle.setAttribute("aria-pressed", String(state.useStream));
  showToast(
    state.useStream
      ? "Streaming modu açık — yanıt token token gelecek."
      : "Streaming modu kapalı — yanıt tamamlanınca gelecek."
  );
});

function showToast(message, isError = false) {
  toastEl.textContent = message;
  toastEl.classList.toggle("error", isError);
  toastEl.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.add("hidden"), 4000);
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function renderMarkdown(text) {
  const escaped = escapeHtml(text || "");

  const withCodeBlocks = escaped.replace(
    /```[\w-]*\n([\s\S]*?)```/g,
    (_, code) => `<pre><code>${code.trimEnd()}</code></pre>`
  );

  const lines = withCodeBlocks.split("\n");
  let html = "";
  let inList = false;

  for (const line of lines) {
    if (line.startsWith("### ")) {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<h3>${formatInline(line.slice(4))}</h3>`;
    } else if (line.startsWith("## ")) {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<h2>${formatInline(line.slice(3))}</h2>`;
    } else if (line.startsWith("# ")) {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<h1>${formatInline(line.slice(2))}</h1>`;
    } else if (/^[-*]\s+/.test(line)) {
      if (!inList) { html += "<ul>"; inList = true; }
      html += `<li>${formatInline(line.replace(/^[-*]\s+/, ""))}</li>`;
    } else if (line.trim() === "") {
      if (inList) { html += "</ul>"; inList = false; }
    } else {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<p>${formatInline(line)}</p>`;
    }
  }
  if (inList) html += "</ul>";
  return html;
}

function formatInline(line) {
  return line
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>");
}

function clearMessages() {
  state.messages = [];
  messagesEl.innerHTML = "";
}

async function openSourcePreview(source) {
  if (!state.activeDocumentText && state.activeDocumentId !== null) {
    try {
      const res = await apiFetch(`${API_BASE}/documents/${state.activeDocumentId}`);
      if (res.ok) {
        const doc = await res.json();
        state.activeDocumentText = doc.extracted_text || "";
      }
    } catch (_) {
      // Ignore fetch errors; fallback to showing snippet only
    }
  }

  sourceModalTitle.textContent = `${state.activeTitle} — ${source.title}`;
  sourceModalSubtitle.textContent = "Dokümandan alınan bölüm aşağıda vurgulandı";

  const fullText = (state.activeDocumentText || "").normalize("NFC");
  const quote = (source.snippet || "").normalize("NFC").trim();

  if (fullText && quote) {
    const trFull = fullText.toLocaleLowerCase("tr-TR");
    const trQuote = quote.toLocaleLowerCase("tr-TR");
    const page = /^Sayfa (\d+)$/.exec(source.title);
    const start = page ? Math.max(0, fullText.indexOf("--- Sayfa " + page[1] + " ---")) : 0;
    let idx = trFull.indexOf(trQuote, start);
    if (idx === -1) {
      idx = trFull.indexOf(trQuote.slice(0, Math.min(50, trQuote.length)), start);
    }
    if (idx !== -1) {
      const matchLen = Math.min(quote.length, fullText.length - idx);
      const before = escapeHtml(fullText.slice(0, idx));
      const match = escapeHtml(fullText.slice(idx, idx + matchLen));
      const after = escapeHtml(fullText.slice(idx + matchLen));
      sourceModalBody.innerHTML = `${before}<mark id="highlightedQuote" class="source-highlight">${match}</mark>${after}`;
    } else {
      sourceModalBody.innerHTML = `<mark id="highlightedQuote" class="source-highlight">${escapeHtml(quote)}</mark>\n\n---\n\n${escapeHtml(fullText)}`;
    }
  } else {
    sourceModalBody.textContent = quote || fullText || "Doküman önizlemesi bulunamadı.";
  }

  sourceModal.classList.remove("hidden");
  const markEl = document.getElementById("highlightedQuote");
  if (markEl) {
    setTimeout(() => markEl.scrollIntoView({ behavior: "smooth", block: "center" }), 60);
  }
}

closeSourceModal.addEventListener("click", () => sourceModal.classList.add("hidden"));
sourceModal.addEventListener("click", (e) => {
  if (e.target === sourceModal) sourceModal.classList.add("hidden");
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") sourceModal.classList.add("hidden");
});

function buildSourcesElement(sources) {
  if (!Array.isArray(sources) || sources.length === 0) return null;

  const box = document.createElement("div");
  box.className = "sources-box";

  const label = document.createElement("div");
  label.className = "sources-label";
  label.textContent = `Kaynaklar (${sources.length})`;
  box.appendChild(label);

  const list = document.createElement("div");
  list.className = "sources-list";

  for (const src of sources) {
    if (src.type === "web" && src.url) {
      const link = document.createElement("a");
      link.className = "source-card";
      link.href = src.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.innerHTML = `
        <div class="source-card-header">
          <span>🌐 ${escapeHtml(src.title || src.url)}</span>
          <span>↗</span>
        </div>
        <div class="source-card-snippet">${escapeHtml(src.url)}</div>
      `;
      list.appendChild(link);
    } else {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "source-card";
      btn.innerHTML = `
        <div class="source-card-header">
          <span>📄 ${escapeHtml(src.title || "Doküman Bölümü")}</span>
          <span>Dokümanda gör ↗</span>
        </div>
        ${src.snippet ? `<div class="source-card-snippet">"${escapeHtml(src.snippet)}"</div>` : ""}
      `;
      btn.addEventListener("click", () => openSourcePreview(src));
      list.appendChild(btn);
    }
  }

  box.appendChild(list);
  return box;
}

function appendMessage(role, content, meta = "", sources = [], track = true) {
  if (welcomeCard && welcomeCard.parentElement === messagesEl) {
    welcomeCard.remove();
  }
  if (track) {
    state.messages.push({ role, content, meta, sources: sources || [] });
  }
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  if (role === "ai") {
    div.innerHTML = renderMarkdown(content);
    const sourcesEl = buildSourcesElement(sources);
    if (sourcesEl) div.appendChild(sourcesEl);
  } else {
    div.textContent = content;
  }
  if (meta) {
    const metaEl = document.createElement("div");
    metaEl.className = "msg-meta";
    metaEl.textContent = meta;
    div.appendChild(metaEl);
  }
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return div;
}

function appendLoading(label = "Gemini düşünüyor...") {
  if (welcomeCard && welcomeCard.parentElement === messagesEl) {
    welcomeCard.remove();
  }
  const div = document.createElement("div");
  div.className = "msg ai";
  div.innerHTML = `<div class="typing"><span class="dot"></span><span class="dot"></span><span class="dot"></span><span>${escapeHtml(label)}</span></div>`;
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return div;
}

function setBusy(isBusy) {
  state.busy = isBusy;
  sendBtn.disabled = isBusy;
  promptInput.disabled = isBusy;
}

// Export current conversation as Markdown (.md)
function exportChatAsMarkdown() {
  if (state.messages.length === 0) {
    showToast("Dışa aktarılacak sohbet mesajı bulunamadı.", true);
    return;
  }

  const lines = [
    `# DocuMind AI — ${state.activeTitle}`,
    "",
    `_Dışa aktarma tarihi: ${new Date().toLocaleString("tr-TR")}_`,
    "",
    "---",
    "",
  ];

  for (const msg of state.messages) {
    const heading = msg.role === "user" ? "## Kullanıcı" : `## DocuMind AI${msg.meta ? ` (${msg.meta})` : ""}`;
    lines.push(heading, "", msg.content, "");
    if (msg.sources && msg.sources.length > 0) {
      lines.push("**Kaynaklar:**");
      for (const s of msg.sources) {
        if (s.type === "web" && s.url) {
          lines.push(`- 🌐 [${s.title}](${s.url})`);
        } else {
          lines.push(`- 📄 **${s.title}**: "${s.snippet || ""}"`);
        }
      }
      lines.push("");
    }
    lines.push("---", "");
  }

  const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const safeName = state.activeTitle
    .toLowerCase()
    .replace(/[^a-z0-9çğıöşü._-]+/gi, "-")
    .replace(/^-+|-+$/g, "") || "sohbet";

  const a = document.createElement("a");
  a.href = url;
  a.download = `documind-${safeName}.md`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  showToast("Sohbet kaynaklarıyla birlikte Markdown (.md) olarak indirildi.");
}

async function fetchDocuments() {
  try {
    const res = await apiFetch(`${API_BASE}/documents`);
    if (!res.ok) throw new Error("Doküman listesi alınamadı.");
    state.documents = await res.json();
    renderDocumentList();
  } catch (err) {
    showToast(err.message, true);
  }
}

function renderDocumentList() {
  docCount.textContent = String(state.documents.length);
  if (state.documents.length === 0) {
    documentList.innerHTML = `<div class="empty-docs">Henüz yüklenmiş doküman yok.</div>`;
    return;
  }

  documentList.innerHTML = "";
  for (const doc of state.documents) {
    const item = document.createElement("div");
    item.className = `doc-item ${state.activeDocumentId === doc.id ? "active" : ""}`;
    item.innerHTML = `
      <div class="doc-item-main">
        <div class="doc-name" title="${escapeHtml(doc.filename)}">📄 ${escapeHtml(doc.filename)}</div>
        <div class="doc-meta">${doc.character_count.toLocaleString("tr-TR")} karakter</div>
      </div>
      <button class="doc-del-btn" type="button" title="Sil">✕</button>
    `;

    item.addEventListener("click", (e) => {
      if (e.target.closest(".doc-del-btn")) return;
      selectDocument(doc.id);
    });

    item.querySelector(".doc-del-btn").addEventListener("click", async (e) => {
      e.stopPropagation();
      await deleteDocument(doc.id);
    });

    documentList.appendChild(item);
  }
}

function switchToGeneralChat() {
  state.activeDocumentId = null;
  state.activeDocumentText = "";
  state.activeTitle = "Hızlı AI Sohbet";
  generalChatBtn.classList.add("active");
  activeTitle.textContent = "Hızlı AI Sohbet";
  activeSubtitle.textContent = "Doğrudan soru sor veya bir doküman sürükleyip bırak.";
  deleteActiveBtn.classList.add("hidden");
  docQuickPrompts.classList.add("hidden");
  renderDocumentList();
  clearMessages();
  messagesEl.appendChild(welcomeCard);
}

async function selectDocument(docId) {
  try {
    const res = await apiFetch(`${API_BASE}/documents/${docId}`);
    if (!res.ok) throw new Error("Doküman yüklenemedi.");
    const doc = await res.json();

    state.activeDocumentId = doc.id;
    state.activeDocumentText = doc.extracted_text || "";
    state.activeTitle = doc.filename;
    generalChatBtn.classList.remove("active");
    activeTitle.textContent = doc.filename;
    activeSubtitle.textContent = `${doc.character_count.toLocaleString("tr-TR")} karakter • Doküman bazlı sohbet`;
    deleteActiveBtn.classList.remove("hidden");
    docQuickPrompts.classList.remove("hidden");
    renderDocumentList();

    clearMessages();
    const analyses = [...(doc.analyses || [])].reverse();
    if (analyses.length === 0) {
      appendMessage("ai", "Doküman hazır. Aşağıdan bu doküman hakkında soru sorabilirsin.", "", [], false);
    } else {
      for (const rec of analyses) {
        appendMessage("user", rec.prompt);
        appendMessage("ai", rec.response, rec.model_name, rec.sources || []);
      }
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

async function deleteDocument(docId) {
  try {
    const res = await apiFetch(`${API_BASE}/documents/${docId}`, { method: "DELETE" });
    if (!res.ok) throw new Error("Doküman silinemedi.");
    showToast("Doküman silindi.");
    if (state.activeDocumentId === docId) {
      switchToGeneralChat();
    }
    await fetchDocuments();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function uploadFiles(fileList) {
  const files = Array.from(fileList || []);
  if (files.length === 0 || state.busy) return;

  const customPrompt = promptInput.value.trim();
  const prompt = customPrompt || "Bu dokümanın temel noktalarını özetle ve ana çıkarımları listele.";

  setBusy(true);
  promptInput.value = "";
  autoResizeTextarea();

  if (files.length === 1) {
    await uploadSingleFile(files[0], prompt);
  } else {
    await uploadBatchFiles(files, prompt);
  }

  setBusy(false);
  fileInput.value = "";
  promptInput.focus();
}

async function uploadSingleFile(file, prompt) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("prompt", prompt);
  formData.append("use_web_search", String(state.useWebSearch));

  if (state.activeDocumentId !== null) {
    clearMessages();
  }
  appendMessage("user", `📎 ${file.name}\n${prompt}`);
  const loader = appendLoading(`"${file.name}" okunuyor ve analiz ediliyor...`);

  try {
    const res = await apiFetch(`${API_BASE}/documents/analyze`, {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    loader.remove();

    if (!res.ok) {
      throw new Error(data.detail || "Doküman analiz edilemedi.");
    }

    state.activeDocumentId = data.document_id;
    state.activeDocumentText = "";
    state.activeTitle = data.filename;
    generalChatBtn.classList.remove("active");
    activeTitle.textContent = data.filename;
    activeSubtitle.textContent = `${data.character_count.toLocaleString("tr-TR")} karakter • Doküman bazlı sohbet`;
    deleteActiveBtn.classList.remove("hidden");
    docQuickPrompts.classList.remove("hidden");

    appendMessage("ai", data.analysis, data.model_name, data.sources || []);
    showToast(`"${data.filename}" yüklendi ve analiz edildi.`);
    await fetchDocuments();
  } catch (err) {
    loader.remove();
    appendMessage("ai", `**Hata:** ${err.message}`);
    showToast(err.message, true);
  }
}

async function uploadBatchFiles(files, prompt) {
  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }
  formData.append("prompt", prompt);
  formData.append("use_web_search", String(state.useWebSearch));

  clearMessages();
  const names = files.map((f) => f.name).join(", ");
  appendMessage("user", `📎 ${files.length} dosya yüklendi: ${names}\n${prompt}`);
  const loader = appendLoading(`${files.length} dosya toplu analiz ediliyor...`);

  try {
    const res = await apiFetch(`${API_BASE}/documents/analyze/batch`, {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    loader.remove();

    if (!res.ok) {
      throw new Error(data.detail || "Toplu doküman analizi başarısız oldu.");
    }

    for (const item of data.succeeded || []) {
      appendMessage(
        "ai",
        `### 📄 ${item.filename}\n\n${item.analysis}`,
        `${item.model_name} • ${item.character_count.toLocaleString("tr-TR")} karakter`,
        item.sources || []
      );
    }

    for (const fail of data.failed || []) {
      appendMessage("ai", `**Hata (${fail.filename}):** ${fail.error}`);
    }

    const okCount = (data.succeeded || []).length;
    const failCount = (data.failed || []).length;

    if (okCount > 0) {
      const lastDoc = data.succeeded[data.succeeded.length - 1];
      state.activeDocumentId = lastDoc.document_id;
      state.activeDocumentText = "";
      state.activeTitle = lastDoc.filename;
      generalChatBtn.classList.remove("active");
      activeTitle.textContent = lastDoc.filename;
      activeSubtitle.textContent = `${lastDoc.character_count.toLocaleString("tr-TR")} karakter • Doküman bazlı sohbet`;
      deleteActiveBtn.classList.remove("hidden");
      docQuickPrompts.classList.remove("hidden");
    }

    showToast(
      failCount > 0
        ? `${okCount} dosya analiz edildi, ${failCount} dosya başarısız.`
        : `${okCount} dosya başarıyla analiz edildi.`,
      failCount > 0 && okCount === 0
    );
    await fetchDocuments();
  } catch (err) {
    loader.remove();
    appendMessage("ai", `**Hata:** ${err.message}`);
    showToast(err.message, true);
  }
}

async function sendPrompt(text, useStream = true) {
  const prompt = text.trim();
  if (!prompt || state.busy) return;

  setBusy(true);
  promptInput.value = "";
  autoResizeTextarea();

  appendMessage("user", prompt);

  // Streaming için boş AI mesajı oluştur
  let loader = null;
  let aiMessageDiv = null;
  let accumulatedContent = "";
  let sources = [];

  if (useStream) {
    aiMessageDiv = appendMessage("ai", "", "", [], false);
    aiMessageDiv.innerHTML = '<div class="typing"><span class="dot"></span><span class="dot"></span><span class="dot"></span><span>Yanıt alınıyor...</span></div>';
  } else {
    loader = appendLoading(
      state.useWebSearch ? "Web ve doküman kaynakları taranıyor..." : "Gemini düşünüyor..."
    );
  }

  try {
    const isDocMode = state.activeDocumentId !== null;
    const baseUrl = isDocMode
      ? `${API_BASE}/documents/${state.activeDocumentId}/ask`
      : `${API_BASE}/ask`;

    const streamUrl = baseUrl + (useStream ? "/stream" : "");

    if (useStream) {
      // SSE Connection
      const response = await apiFetch(streamUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, use_web_search: state.useWebSearch }),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || "Yanıt alınamadı.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let completed = false;
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            const data = JSON.parse(line.slice(6));

            switch (data.type) {
              case "token":
                accumulatedContent += data.content;
                // Render markdown progressively
                aiMessageDiv.innerHTML = renderMarkdown(accumulatedContent);
                messagesEl.scrollTop = messagesEl.scrollHeight;
                break;
              case "sources":
                sources = data.sources;
                const sourcesEl = buildSourcesElement(sources);
                if (sourcesEl) aiMessageDiv.appendChild(sourcesEl);
                break;
              case "done":
                completed = true;
                accumulatedContent = data.content || accumulatedContent;
                // Final render with complete content
                aiMessageDiv.innerHTML = renderMarkdown(data.content || accumulatedContent);
                if (sources.length > 0) {
                  const sourcesEl = buildSourcesElement(sources);
                  if (sourcesEl) aiMessageDiv.appendChild(sourcesEl);
                }
                break;
              case "error":
                throw new Error(data.error);
            }
          }
        }
      }

      if (!completed) throw new Error("Yanıt akışı kesildi.");
      // Save to state.messages for export
      state.messages.push({ role: "ai", content: accumulatedContent, meta: "", sources });
    } else {
      // Non-streaming (existing logic)
      const res = await apiFetch(baseUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt, use_web_search: state.useWebSearch }),
      });
      const data = await res.json();
      loader.remove();

      if (!res.ok) throw new Error(data.detail || "Yanıt alınamadı.");

      const answer = isDocMode ? data.response : data.answer;
      appendMessage("ai", answer, data.model_name, data.sources || []);
    }
  } catch (err) {
    if (aiMessageDiv) {
      aiMessageDiv.innerHTML = renderMarkdown(`**Hata:** ${err.message}`);
    } else {
      appendMessage("ai", `**Hata:** ${err.message}`);
    }
    showToast(err.message, true);
  } finally {
    loader?.remove();
    setBusy(false);
    promptInput.focus();
  }
}

function autoResizeTextarea() {
  promptInput.style.height = "auto";
  promptInput.style.height = `${Math.min(promptInput.scrollHeight, 150)}px`;
}

// Event bindings
generalChatBtn.addEventListener("click", switchToGeneralChat);
exportChatBtn.addEventListener("click", exportChatAsMarkdown);
deleteActiveBtn.addEventListener("click", () => {
  if (state.activeDocumentId !== null) deleteDocument(state.activeDocumentId);
});

dropZone.addEventListener("click", () => fileInput.click());
attachBtn.addEventListener("click", () => fileInput.click());

dropZone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    fileInput.click();
  }
});

fileInput.addEventListener("change", () => {
  if (fileInput.files && fileInput.files.length > 0) {
    uploadFiles(fileInput.files);
  }
});

// Drag & Drop on sidebar dropZone
["dragenter", "dragover"].forEach((evt) => {
  dropZone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropZone.classList.add("drag-over");
  });
});

["dragleave", "drop"].forEach((evt) => {
  dropZone.addEventListener(evt, (e) => {
    e.preventDefault();
    dropZone.classList.remove("drag-over");
  });
});

dropZone.addEventListener("drop", (e) => {
  if (e.dataTransfer?.files?.length) uploadFiles(e.dataTransfer.files);
});

// Full-main-area Drag & Drop
let dragCounter = 0;
mainDropTarget.addEventListener("dragenter", (e) => {
  e.preventDefault();
  dragCounter++;
  dragOverlay.classList.remove("hidden");
});

mainDropTarget.addEventListener("dragover", (e) => {
  e.preventDefault();
});

mainDropTarget.addEventListener("dragleave", () => {
  dragCounter = Math.max(0, dragCounter - 1);
  if (dragCounter === 0) dragOverlay.classList.add("hidden");
});

mainDropTarget.addEventListener("drop", (e) => {
  e.preventDefault();
  dragCounter = 0;
  dragOverlay.classList.add("hidden");
  if (e.dataTransfer?.files?.length) uploadFiles(e.dataTransfer.files);
});

// Quick prompt chips
document.addEventListener("click", (e) => {
  const chip = e.target.closest(".chip");
  if (chip && chip.dataset.prompt) {
    sendPrompt(chip.dataset.prompt, state.useStream);
  }
});

// Chat form
chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendPrompt(promptInput.value, state.useStream);
});

promptInput.addEventListener("input", autoResizeTextarea);
promptInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendPrompt(promptInput.value, state.useStream);
  }
});

// Initial load
startSession(fetchDocuments);
