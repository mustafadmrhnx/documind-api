const API_BASE = "/api/v1";

const state = {
  activeDocumentId: null,
  activeTitle: "Hızlı AI Sohbet",
  documents: [],
  messages: [],
  busy: false,
};

// DOM elements
const dropZone = document.getElementById("dropZone");
const mainDropTarget = document.getElementById("mainDropTarget");
const dragOverlay = document.getElementById("dragOverlay");
const fileInput = document.getElementById("fileInput");
const attachBtn = document.getElementById("attachBtn");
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

function showToast(message, isError = false) {
  toastEl.textContent = message;
  toastEl.classList.toggle("error", isError);
  toastEl.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.add("hidden"), 4000);
}

function escapeHtml(str) {
  return str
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

function appendMessage(role, content, meta = "", track = true) {
  if (welcomeCard && welcomeCard.parentElement === messagesEl) {
    welcomeCard.remove();
  }
  if (track) {
    state.messages.push({ role, content, meta });
  }
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  if (role === "ai") {
    div.innerHTML = renderMarkdown(content);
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
    lines.push(heading, "", msg.content, "", "---", "");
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
  showToast("Sohbet Markdown (.md) olarak indirildi.");
}

async function fetchDocuments() {
  try {
    const res = await fetch(`${API_BASE}/documents`);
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
    const res = await fetch(`${API_BASE}/documents/${docId}`);
    if (!res.ok) throw new Error("Doküman yüklenemedi.");
    const doc = await res.json();

    state.activeDocumentId = doc.id;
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
      appendMessage("ai", "Doküman hazır. Aşağıdan bu doküman hakkında soru sorabilirsin.", "", false);
    } else {
      for (const rec of analyses) {
        appendMessage("user", rec.prompt);
        appendMessage("ai", rec.response, rec.model_name);
      }
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

async function deleteDocument(docId) {
  try {
    const res = await fetch(`${API_BASE}/documents/${docId}`, { method: "DELETE" });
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

  if (state.activeDocumentId !== null) {
    clearMessages();
  }
  appendMessage("user", `📎 ${file.name}\n${prompt}`);
  const loader = appendLoading(`"${file.name}" okunuyor ve analiz ediliyor...`);

  try {
    const res = await fetch(`${API_BASE}/documents/analyze`, {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    loader.remove();

    if (!res.ok) {
      throw new Error(data.detail || "Doküman analiz edilemedi.");
    }

    state.activeDocumentId = data.document_id;
    state.activeTitle = data.filename;
    generalChatBtn.classList.remove("active");
    activeTitle.textContent = data.filename;
    activeSubtitle.textContent = `${data.character_count.toLocaleString("tr-TR")} karakter • Doküman bazlı sohbet`;
    deleteActiveBtn.classList.remove("hidden");
    docQuickPrompts.classList.remove("hidden");

    appendMessage("ai", data.analysis, data.model_name);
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

  clearMessages();
  const names = files.map((f) => f.name).join(", ");
  appendMessage("user", `📎 ${files.length} dosya yüklendi: ${names}\n${prompt}`);
  const loader = appendLoading(`${files.length} dosya toplu analiz ediliyor...`);

  try {
    const res = await fetch(`${API_BASE}/documents/analyze/batch`, {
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
        `${item.model_name} • ${item.character_count.toLocaleString("tr-TR")} karakter`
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

async function sendPrompt(text) {
  const prompt = text.trim();
  if (!prompt || state.busy) return;

  setBusy(true);
  promptInput.value = "";
  autoResizeTextarea();

  appendMessage("user", prompt);
  const loader = appendLoading();

  try {
    const isDocMode = state.activeDocumentId !== null;
    const url = isDocMode
      ? `${API_BASE}/documents/${state.activeDocumentId}/ask`
      : `${API_BASE}/ask`;

    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt }),
    });
    const data = await res.json();
    loader.remove();

    if (!res.ok) {
      throw new Error(data.detail || "Yanıt alınamadı.");
    }

    const answer = isDocMode ? data.response : data.answer;
    appendMessage("ai", answer, data.model_name);
  } catch (err) {
    loader.remove();
    appendMessage("ai", `**Hata:** ${err.message}`);
    showToast(err.message, true);
  } finally {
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
    sendPrompt(chip.dataset.prompt);
  }
});

// Chat form
chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendPrompt(promptInput.value);
});

promptInput.addEventListener("input", autoResizeTextarea);
promptInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendPrompt(promptInput.value);
  }
});

// Initial load
fetchDocuments();
