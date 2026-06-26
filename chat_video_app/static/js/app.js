const promptInput = document.querySelector("#promptInput");
const parseBtn = document.querySelector("#parseBtn");
const addMessageBtn = document.querySelector("#addMessageBtn");
const addTypingBtn = document.querySelector("#addTypingBtn");
const addSeenBtn = document.querySelector("#addSeenBtn");
const renderBtn = document.querySelector("#renderBtn");
const backgroundInput = document.querySelector("#backgroundInput");
const chatImageInput = document.querySelector("#chatImageInput");
const messageList = document.querySelector("#messageList");
const voiceList = document.querySelector("#voiceList");
const chatPreview = document.querySelector("#chatPreview");
const resultVideo = document.querySelector("#resultVideo");
const downloadLink = document.querySelector("#downloadLink");
const statusText = document.querySelector("#statusText");
const widthInput = document.querySelector("#widthInput");
const heightInput = document.querySelector("#heightInput");
const fpsInput = document.querySelector("#fpsInput");
const narrationInput = document.querySelector("#narrationInput");

let timeline = [];
let backgroundFile = "";
let voiceSettings = {};

const VOICES = [
  "Kore",
  "Puck",
  "Zephyr",
  "Charon",
  "Fenrir",
  "Leda",
  "Orus",
  "Aoede",
  "Callirrhoe",
  "Autonoe",
  "Enceladus",
  "Iapetus",
  "Umbriel",
  "Algieba",
  "Despina",
  "Erinome",
];

const TONES = [
  ["natural", "Tự nhiên"],
  ["warm", "Ấm áp"],
  ["cheerful", "Vui vẻ"],
  ["calm", "Bình tĩnh"],
  ["serious", "Nghiêm túc"],
  ["excited", "Hào hứng"],
  ["soft", "Nhẹ nhàng"],
  ["sales", "Tư vấn bán hàng"],
];

function parsePrompt(text) {
  const rows = text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const parsed = [];
  const speakerSides = new Map();
  let cursor = 0;
  let lastSpeaker = "";

  rows.forEach((line, index) => {
    const pipe = line.split("|").map((part) => part.trim());
    let start = Number.NaN;
    let speaker = "";
    let body = line;

    if (pipe.length >= 3) {
      start = Number(pipe[0]);
      speaker = pipe[1];
      body = pipe.slice(2).join(" | ");
    } else {
      const match = line.match(/^(?:(\d+(?:\.\d+)?)\s+)?([^:：]+)[:：]\s*(.+)$/);
      if (match) {
        start = Number(match[1]);
        speaker = match[2];
        body = match[3];
      }
    }

    const speakerName = speaker || lastSpeaker || `person-${index % 2}`;
    const side = resolveSpeakerSide(speakerName, speakerSides);
    const at = Number.isFinite(start) ? start : cursor;
    const event = parseEffect(body, side, at);

    if (event) {
      event.speakerName = speakerName;
      parsed.push(event);
      cursor = at + event.duration;
      return;
    }

    parsed.push({
      type: "message",
      speaker: side,
      speakerName,
      start: at,
      duration: 2.8,
      text: String(body || "").trim(),
    });
    lastSpeaker = speakerName;
    cursor = at + 1.2;
  });

  return parsed;
}

function resolveSpeakerSide(speaker, speakerSides) {
  const name = String(speaker || "").trim();
  const explicit = normalizeSide(name);
  if (explicit) return explicit;
  const key = name.toLowerCase();
  if (speakerSides.has(key)) return speakerSides.get(key);
  const side = speakerSides.size === 0 ? "left" : "right";
  speakerSides.set(key, side);
  return side;
}

function parseEffect(text, side, start) {
  const value = String(text || "").trim();
  const clean = value.replace(/^[([]\s*/, "").replace(/\s*[)\]]$/, "");
  const seconds = readDurationSeconds(clean);

  if (/đang\s*gõ|dang\s*go|typing/i.test(clean)) {
    return {
      type: "typing",
      speaker: side,
      start,
      duration: seconds || 5,
      text: "Đang gõ...",
    };
  }

  if (/đã\s*xem|da\s*xem|seen/i.test(clean)) {
    return {
      type: "seen",
      speaker: side,
      start,
      duration: seconds || 2,
      text: clean || "Đã xem",
    };
  }

  return null;
}

function readDurationSeconds(text) {
  const minuteMatch = text.match(/(\d+(?:[.,]\d+)?)\s*(phút|phut|min|m)\b/i);
  if (minuteMatch) return Number(minuteMatch[1].replace(",", ".")) * 60;
  const secondMatch = text.match(/(\d+(?:[.,]\d+)?)\s*(giây|giay|sec|s)\b/i);
  if (secondMatch) return Number(secondMatch[1].replace(",", "."));
  return 0;
}

function normalizeSide(speaker) {
  const value = String(speaker || "").toLowerCase();
  if (["right", "blue", "phải", "phai", "bên phải", "ben phai"].includes(value)) return "right";
  if (["left", "white", "trái", "trai", "bên trái", "ben trai"].includes(value)) return "left";
  return "";
}

function renderRows() {
  messageList.innerHTML = "";
  timeline.forEach((item, index) => {
    const row = document.createElement("div");
    row.className = "message-row";
    row.innerHTML = `
      <select class="type-input" aria-label="Loại">
        <option value="message">Tin nhắn</option>
        <option value="typing">Đang gõ</option>
        <option value="seen">Đã xem</option>
      </select>
      <input class="name-input" type="text" aria-label="Tên người nói">
      <select class="speaker-input" aria-label="Người nói">
        <option value="left">Bên trái</option>
        <option value="right">Bên phải</option>
      </select>
      <input class="start-input" type="number" min="0" step="0.1" aria-label="Bắt đầu">
      <input class="duration-input" type="number" min="0.2" step="0.1" aria-label="Thời lượng">
      <input class="text-input" type="text" aria-label="Nội dung">
      <button class="delete-btn" type="button" aria-label="Xóa">×</button>
    `;

    const typeInput = row.querySelector(".type-input");
    const nameInput = row.querySelector(".name-input");
    const speakerInput = row.querySelector(".speaker-input");
    const startInput = row.querySelector(".start-input");
    const durationInput = row.querySelector(".duration-input");
    const textInput = row.querySelector(".text-input");
    const deleteBtn = row.querySelector(".delete-btn");

    typeInput.value = item.type;
    nameInput.value = item.speakerName || (item.speaker === "right" ? "Người bên phải" : "Người bên trái");
    speakerInput.value = item.speaker;
    startInput.value = Number(item.start || 0).toFixed(1);
    durationInput.value = Number(item.duration || 2.8).toFixed(1);
    textInput.value = item.text;

    typeInput.addEventListener("change", () => updateItem(index, { type: typeInput.value }));
    nameInput.addEventListener("input", () => updateItem(index, { speakerName: nameInput.value }));
    speakerInput.addEventListener("change", () => updateItem(index, { speaker: speakerInput.value }));
    startInput.addEventListener("input", () => updateItem(index, { start: Number(startInput.value) || 0 }));
    durationInput.addEventListener("input", () => updateItem(index, { duration: Number(durationInput.value) || 1 }));
    textInput.addEventListener("input", () => updateItem(index, { text: textInput.value }));
    deleteBtn.addEventListener("click", () => {
      timeline.splice(index, 1);
      renderRows();
      renderPreview();
    });

    messageList.appendChild(row);
  });
  syncVoiceSettings();
  renderVoiceRows();
}

function updateItem(index, patch) {
  timeline[index] = { ...timeline[index], ...patch };
  syncVoiceSettings();
  renderVoiceRows();
  renderPreview();
}

function speakerNames() {
  const names = [];
  timeline.forEach((item) => {
    if (item.type !== "message") return;
    const fallback = item.speaker === "right" ? "Người bên phải" : "Người bên trái";
    const name = String(item.speakerName || fallback).trim();
    if (name && !names.includes(name)) names.push(name);
  });
  return names;
}

function syncVoiceSettings() {
  const names = speakerNames();
  names.forEach((name, index) => {
    if (!voiceSettings[name]) {
      voiceSettings[name] = {
        voice: VOICES[index % VOICES.length],
        tone: index % 2 ? "warm" : "natural",
        style: "",
      };
    }
  });
  Object.keys(voiceSettings).forEach((name) => {
    if (!names.includes(name)) delete voiceSettings[name];
  });
}

function renderVoiceRows() {
  voiceList.innerHTML = "";
  speakerNames().forEach((name) => {
    const config = voiceSettings[name] || {};
    const row = document.createElement("div");
    row.className = "voice-row";
    row.innerHTML = `
      <strong></strong>
      <select class="voice-input" aria-label="Voice"></select>
      <select class="tone-input" aria-label="Ngữ điệu"></select>
      <input class="style-input" type="text" aria-label="Ghi chú phong cách" placeholder="VD: đọc chậm, dịu, giống tư vấn viên">
    `;

    row.querySelector("strong").textContent = name;
    const voiceInput = row.querySelector(".voice-input");
    const toneInput = row.querySelector(".tone-input");
    const styleInput = row.querySelector(".style-input");

    VOICES.forEach((voice) => {
      const option = document.createElement("option");
      option.value = voice;
      option.textContent = voice;
      voiceInput.appendChild(option);
    });
    TONES.forEach(([value, label]) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      toneInput.appendChild(option);
    });

    voiceInput.value = config.voice || VOICES[0];
    toneInput.value = config.tone || "natural";
    styleInput.value = config.style || "";

    voiceInput.addEventListener("change", () => {
      voiceSettings[name] = { ...voiceSettings[name], voice: voiceInput.value };
    });
    toneInput.addEventListener("change", () => {
      voiceSettings[name] = { ...voiceSettings[name], tone: toneInput.value };
    });
    styleInput.addEventListener("input", () => {
      voiceSettings[name] = { ...voiceSettings[name], style: styleInput.value };
    });

    voiceList.appendChild(row);
  });
}

function renderPreview() {
  chatPreview.innerHTML = "";
  const stream = document.createElement("div");
  stream.className = "chat-stream";
  chatPreview.appendChild(stream);

  const ordered = [...timeline].sort((a, b) => a.start - b.start);
  ordered.forEach((item) => {
    if (item.type === "seen") {
      const seen = document.createElement("div");
      seen.className = `preview-status ${item.speaker}`;
      seen.textContent = item.text || "Đã xem";
      stream.appendChild(seen);
      return;
    }

    const bubble = document.createElement("div");
    bubble.className = `preview-bubble ${item.speaker} ${item.type}`;
    if (item.type === "typing") {
      bubble.innerHTML = `<span></span><span></span><span></span>`;
    } else {
      bubble.textContent = item.text;
    }
    stream.appendChild(bubble);
  });

  chatPreview.scrollTop = chatPreview.scrollHeight;
}

function setStatus(text) {
  statusText.textContent = text;
}

function addItem(type) {
  const lastStart = timeline.length ? Math.max(...timeline.map((item) => Number(item.start || 0) + Number(item.duration || 0))) : 0;
  const presets = {
    message: { text: "Tin nhắn mới", duration: 2.8 },
    typing: { text: "Đang gõ...", duration: 5 },
    seen: { text: "Đã xem nhưng 2 phút sau mới rep", duration: 120 },
  };
  timeline.push({
    type,
    speaker: type === "message" && timeline.length % 2 ? "right" : "left",
    speakerName: type === "message" && timeline.length % 2 ? "Người bên phải" : "Người bên trái",
    start: Number(lastStart.toFixed(1)),
    ...presets[type],
  });
  renderRows();
  renderPreview();
}

parseBtn.addEventListener("click", () => {
  timeline = parsePrompt(promptInput.value);
  renderRows();
  renderPreview();
  setStatus("Đã tách prompt");
});

addMessageBtn.addEventListener("click", () => addItem("message"));
addTypingBtn.addEventListener("click", () => addItem("typing"));
addSeenBtn.addEventListener("click", () => addItem("seen"));

backgroundInput.addEventListener("change", async () => {
  const file = backgroundInput.files[0];
  if (!file) return;
  const form = new FormData();
  form.append("background", file);
  setStatus("Đang tải nền...");
  const response = await fetch("/api/upload-background", { method: "POST", body: form });
  const data = await response.json();
  if (!response.ok) {
    setStatus(data.error || "Tải nền lỗi");
    return;
  }
  backgroundFile = data.filename;
  chatPreview.style.backgroundImage = `linear-gradient(rgba(17, 24, 39, 0.12), rgba(17, 24, 39, 0.16)), url("${data.url}")`;
  setStatus("Đã đổi nền");
});

chatImageInput.addEventListener("change", async () => {
  const file = chatImageInput.files[0];
  if (!file) return;
  const form = new FormData();
  form.append("chatImage", file);
  setStatus("Gemini đang đọc ảnh chat...");

  const response = await fetch("/api/read-chat-image", { method: "POST", body: form });
  const data = await response.json();
  if (!response.ok) {
    setStatus(data.error || "Gemini đọc ảnh lỗi");
    return;
  }

  timeline = data.messages || [];
  promptInput.value = data.prompt || "";
  renderRows();
  renderPreview();
  setStatus(`Đã đọc bằng ${data.model}`);
});

renderBtn.addEventListener("click", async () => {
  setStatus("Đang render MP4...");
  renderBtn.disabled = true;
  downloadLink.hidden = true;

  const response = await fetch("/api/render", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      messages: timeline,
      background: backgroundFile,
      width: Number(widthInput.value) || 720,
      height: Number(heightInput.value) || 1280,
      fps: Number(fpsInput.value) || 15,
      narration: narrationInput.checked,
      voiceSettings,
    }),
  });

  const data = await response.json();
  renderBtn.disabled = false;
  if (!response.ok) {
    setStatus(data.error || "Render lỗi");
    return;
  }

  const videoUrl = `${data.url}?t=${Date.now()}`;
  resultVideo.hidden = false;
  resultVideo.src = videoUrl;
  downloadLink.hidden = false;
  downloadLink.href = data.url;
  downloadLink.download = data.filename;
  if (data.audio?.voices) {
    const voiceCount = Object.keys(data.audio.voices).length;
    setStatus(`Đã xuất ${data.filename} với ${voiceCount} giọng`);
  } else {
    setStatus(`Đã xuất ${data.filename}`);
  }
});

timeline = parsePrompt(promptInput.value);
renderRows();
renderPreview();
