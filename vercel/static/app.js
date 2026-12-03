const TOKEN = window.__API_TOKEN__ || "";
const AUTH = TOKEN ? { Authorization: "Bearer " + TOKEN } : {};

const $ = (id) => document.getElementById(id);
const docsEl = $("docs");
const docCountEl = $("doc-count");
const searchEl = $("search");
const fileEl = $("file");
const dropEl = $("drop");
const fileLabelEl = $("file-label");
const uploadEl = $("upload");
const noticeEl = $("notice");
const offlineEl = $("offline");
const messagesEl = $("messages");
const emptyEl = $("empty");
const greetEl = $("greet");
const chatScrollEl = $("chat-scroll");
const composerEl = $("composer");
const questionEl = $("question");
const recentEl = $("recent");
const statDocsEl = $("stat-docs");
const statChunksEl = $("stat-chunks");
const statStatusEl = $("stat-status");
const sidebarEl = $("sidebar");
const scrimEl = $("scrim");

let documents = [];
let recent = [];
let busy = false;
let chosenFile = null;

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

function scrollDown() {
  chatScrollEl.scrollTop = chatScrollEl.scrollHeight;
}

function notice(text, ok) {
  noticeEl.textContent = text;
  noticeEl.classList.toggle("ok", Boolean(ok));
  noticeEl.hidden = false;
}

function clearNotice() {
  noticeEl.hidden = true;
  noticeEl.textContent = "";
}

function setOffline(text) {
  if (text) {
    offlineEl.textContent = text;
    offlineEl.hidden = false;
  } else {
    offlineEl.hidden = true;
  }
}

async function errorText(response) {
  try {
    const body = await response.json();
    return body.detail || JSON.stringify(body);
  } catch (error) {
    return response.status + " " + response.statusText;
  }
}

function renderDocuments() {
  docsEl.textContent = "";
  const query = searchEl.value.trim().toLowerCase();
  const visible = documents.filter((doc) =>
    doc.filename.toLowerCase().includes(query)
  );

  docCountEl.textContent = "Documents \u00b7 " + documents.length;

  if (!documents.length) {
    const empty = document.createElement("div");
    empty.className = "rail-empty";
    empty.textContent = "Nothing uploaded yet.";
    docsEl.appendChild(empty);
  } else if (!visible.length) {
    const empty = document.createElement("div");
    empty.className = "rail-empty";
    empty.textContent = "No matches.";
    docsEl.appendChild(empty);
  }

  for (const doc of visible) {
    const row = document.createElement("div");
    row.className = "doc";

    const name = document.createElement("span");
    name.className = "name";
    name.textContent =
      doc.status === "ready" ? doc.filename : doc.filename + " (" + doc.status + ")";
    name.title = doc.filename;

    const meta = document.createElement("span");
    meta.className = "meta";
    meta.textContent = doc.chunks;

    const del = document.createElement("button");
    del.className = "del";
    del.type = "button";
    del.title = "Remove document";
    del.textContent = "\u00d7";
    del.addEventListener("click", () => removeDocument(doc));

    row.append(name, meta, del);
    docsEl.appendChild(row);
  }

  statDocsEl.textContent = documents.length;
  statChunksEl.textContent = documents.reduce((sum, doc) => sum + doc.chunks, 0);
  statStatusEl.textContent = documents.length ? "ready" : "empty";
  statStatusEl.classList.toggle("ok", documents.length > 0);
}

function renderRecent() {
  recentEl.textContent = "";
  if (!recent.length) {
    const empty = document.createElement("div");
    empty.className = "rail-empty";
    empty.textContent = "Your questions will show up here.";
    recentEl.appendChild(empty);
    return;
  }

  const shown = recent.slice(-6).reverse();
  shown.forEach((question, index) => {
    const item = document.createElement("div");
    item.className = "rail-item";

    const num = document.createElement("span");
    num.className = "rail-num";
    num.textContent = index + 1;

    const text = document.createElement("span");
    text.textContent =
      question.length > 46 ? question.slice(0, 46) + "\u2026" : question;

    item.append(num, text);
    recentEl.appendChild(item);
  });
}

async function loadDocuments() {
  try {
    const response = await fetch("/documents", { headers: AUTH });
    if (!response.ok) throw new Error(await errorText(response));
    documents = await response.json();
    setOffline("");
    renderDocuments();
  } catch (error) {
    setOffline("API offline. " + error.message);
  }
}

async function removeDocument(doc) {
  clearNotice();
  try {
    const response = await fetch("/documents/" + encodeURIComponent(doc.doc_id), {
      method: "DELETE",
      headers: AUTH,
    });
    if (!response.ok) throw new Error(await errorText(response));
    await loadDocuments();
  } catch (error) {
    notice("Could not remove " + doc.filename + ". " + error.message);
  }
}

function setFile(file) {
  chosenFile = file || null;
  clearNotice();
  if (chosenFile) {
    fileLabelEl.textContent = chosenFile.name;
    dropEl.classList.add("has-file");
    uploadEl.disabled = false;
  } else {
    fileLabelEl.textContent = "Choose a PDF, CSV or TXT";
    dropEl.classList.remove("has-file");
    uploadEl.disabled = true;
  }
}

async function upload() {
  if (!chosenFile || busy) return;
  busy = true;
  uploadEl.disabled = true;
  uploadEl.textContent = "Indexing";
  clearNotice();

  const body = new FormData();
  body.append("file", chosenFile, chosenFile.name);

  try {
    const response = await fetch("/documents", {
      method: "POST",
      headers: AUTH,
      body,
    });
    if (!response.ok) throw new Error(await errorText(response));
    const result = await response.json();
    fileEl.value = "";
    setFile(null);
    await loadDocuments();
    notice("Indexed " + result.filename + " into " + result.chunks + " chunks.", true);
  } catch (error) {
    notice("Upload failed. " + error.message);
  } finally {
    busy = false;
    uploadEl.textContent = "Upload";
    uploadEl.disabled = !chosenFile;
  }
}

function addUser(text) {
  emptyEl.hidden = true;
  const wrap = document.createElement("div");
  wrap.className = "msg-user";
  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  wrap.appendChild(bubble);
  messagesEl.appendChild(wrap);
  scrollDown();
}

function addAssistant() {
  emptyEl.hidden = true;

  const tag = document.createElement("div");
  tag.className = "ai-tag";
  const dot = document.createElement("span");
  dot.className = "ai-dot";
  dot.textContent = "AI";
  tag.append(dot, document.createTextNode("assistant"));

  const answer = document.createElement("div");
  answer.className = "answer streaming";

  const sources = document.createElement("div");
  sources.className = "sources";

  messagesEl.append(tag, answer, sources);
  scrollDown();
  return { answer, sources };
}

function renderSources(container, sources) {
  container.textContent = "";
  if (!sources || !sources.length) return;

  const label = document.createElement("div");
  label.className = "src-label";
  label.textContent = "Sources";
  container.appendChild(label);

  sources.forEach((source, index) => {
    const card = document.createElement("div");
    card.className = "src";

    const head = document.createElement("div");
    head.className = "src-head";

    const num = document.createElement("span");
    num.className = "src-num";
    num.textContent = index + 1;

    const title = document.createElement("span");
    let label = source.filename || "document";
    if (source.page) label += " \u00b7 page " + source.page;
    title.textContent = label;

    head.append(num, title);

    if (source.score !== null && source.score !== undefined) {
      const score = document.createElement("span");
      score.className = "src-score";
      score.textContent = source.score + "%";
      head.appendChild(score);
    }

    const text = document.createElement("p");
    text.className = "src-text";
    text.textContent = source.snippet;

    card.append(head, text);
    container.appendChild(card);
  });
}

function format(text) {
  const escaped = text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  const inline = (line) =>
    line
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/(^|[\s(])\*([^*\n]+)\*/g, "$1<em>$2</em>");

  const lines = escaped.split("\n");
  const out = [];
  let list = null;

  for (const raw of lines) {
    const line = raw.trimEnd();
    const bullet = line.match(/^\s*[-*]\s+(.*)$/);

    if (bullet) {
      if (!list) {
        list = [];
      }
      list.push("<li>" + inline(bullet[1]) + "</li>");
      continue;
    }

    if (list) {
      out.push("<ul>" + list.join("") + "</ul>");
      list = null;
    }

    if (!line.trim()) {
      continue;
    }

    const heading = line.match(/^#{1,4}\s+(.*)$/);
    if (heading) {
      out.push("<p><strong>" + inline(heading[1]) + "</strong></p>");
      continue;
    }

    out.push("<p>" + inline(line) + "</p>");
  }

  if (list) out.push("<ul>" + list.join("") + "</ul>");
  return out.join("");
}

async function ask(question) {
  const text = question.trim();
  if (!text || busy) return;

  busy = true;
  addUser(text);
  recent.push(text);
  renderRecent();

  const node = addAssistant();
  let answer = "";
  let sources = [];
  let sawEvent = false;

  try {
    const response = await fetch("/chat/stream", {
      method: "POST",
      headers: Object.assign({}, AUTH, { "Content-Type": "application/json" }),
      body: JSON.stringify({ question: text }),
    });
    if (!response.ok) throw new Error(await errorText(response));

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      buffer += decoder.decode(chunk.value, { stream: true });

      let index;
      while ((index = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, index).trim();
        buffer = buffer.slice(index + 1);
        if (!line) continue;

        let event;
        try {
          event = JSON.parse(line);
        } catch (error) {
          continue;
        }

        sawEvent = true;
        if (event.type === "sources") {
          sources = event.sources || [];
          renderSources(node.sources, sources);
        } else if (event.type === "token") {
          answer += event.token;
          node.answer.innerHTML = format(answer);
          scrollDown();
        } else if (event.type === "done") {
          break;
        }
      }
    }
  } catch (error) {
    sawEvent = false;
  }

  if (!sawEvent) {
    try {
      const response = await fetch("/chat", {
        method: "POST",
        headers: Object.assign({}, AUTH, { "Content-Type": "application/json" }),
        body: JSON.stringify({ question: text }),
      });
      if (!response.ok) throw new Error(await errorText(response));
      const body = await response.json();
      answer = body.answer || "";
      sources = body.sources || [];
    } catch (error) {
      answer = "Request failed. " + error.message;
    }
  }

  node.answer.classList.remove("streaming");
  node.answer.innerHTML = answer ? format(answer) : "No answer returned.";
  renderSources(node.sources, sources);
  scrollDown();
  busy = false;
}

function newChat() {
  messagesEl.textContent = "";
  emptyEl.hidden = false;
  greetEl.textContent = greeting();
  recent = [];
  renderRecent();
  questionEl.focus();
  closeSidebar();
}

function openSidebar() {
  sidebarEl.classList.add("open");
  scrimEl.classList.add("open");
}

function closeSidebar() {
  sidebarEl.classList.remove("open");
  scrimEl.classList.remove("open");
}

searchEl.addEventListener("input", renderDocuments);
uploadEl.addEventListener("click", upload);

fileEl.addEventListener("change", () => setFile(fileEl.files[0]));

dropEl.addEventListener("dragover", (event) => {
  event.preventDefault();
  dropEl.classList.add("drag");
});

dropEl.addEventListener("dragleave", () => dropEl.classList.remove("drag"));

dropEl.addEventListener("drop", (event) => {
  event.preventDefault();
  dropEl.classList.remove("drag");
  if (event.dataTransfer.files.length) {
    fileEl.files = event.dataTransfer.files;
    setFile(event.dataTransfer.files[0]);
  }
});

composerEl.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = questionEl.value;
  questionEl.value = "";
  ask(text);
});

document.querySelectorAll(".chips button").forEach((button) => {
  button.addEventListener("click", () => ask(button.dataset.q || button.textContent));
});

$("new-chat").addEventListener("click", newChat);
$("menu").addEventListener("click", openSidebar);
scrimEl.addEventListener("click", closeSidebar);

greetEl.textContent = greeting();
renderRecent();
loadDocuments();
questionEl.focus();
