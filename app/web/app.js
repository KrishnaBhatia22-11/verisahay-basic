"use strict";

// All text is added with textContent, so nothing typed or received can run as code.
// Nothing is saved in the browser. The access cookie cannot be read here.

const WELCOME = "Hi, I am Bob. Tell me what happened, in English, Hindi or Hinglish.\nनमस्ते, मैं बॉब हूँ। बताइए, क्या हुआ?";
const NO_ANSWER = "Bob could not answer. If anyone is in danger, call 112 now.\nबॉब जवाब नहीं दे सका। अगर कोई खतरे में है, तो अभी 112 पर कॉल करें।";
const LANG = { english: "en", hindi: "hi", hinglish: "hi-Latn" };
const TIMEOUT_MS = 60000;

const $ = (id) => document.getElementById(id);
const chat = $("chat"), bob = $("bob"), messages = $("messages");
const codeForm = $("code-form"), chatForm = $("chat-form");
let current = null; // The running request. Hide cancels it.

function add(parent, tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  parent.append(element);
  return element;
}

function bubble(kind, text) {
  const box = add(messages, "div", "", `bubble ${kind}`);
  if (text) add(box, "p", text);
  messages.scrollTop = messages.scrollHeight;
  return box;
}

function showAnswer(answer) {
  const box = bubble(answer.urgency === "critical" ? "critical" : "bob", answer.reply);
  box.lang = LANG[answer.language] || "en";
  const steps = add(box, "ol", "", "steps");
  for (const step of answer.steps) add(steps, "li", step);
  for (const contact of answer.contacts) {
    const link = add(box, "a", "", "contact");
    link.lang = "en";
    if (/^\d+$/.test(contact.number)) link.href = `tel:${contact.number}`;
    add(link, "strong", contact.number);
    link.append(` - ${contact.name}: ${contact.use_for}`);
  }
  if (answer.next_question) add(box, "p", answer.next_question, "question");
  const two = answer.checked_by === "two_layers";
  add(box, "p", two ? "Checked by two layers" : "Fixed safe steps", `checked ${two ? "two_layers" : ""}`).lang = "en";
  add(box, "p", answer.notice, "notice");
  messages.scrollTop = box.offsetTop - messages.offsetTop - 10;
}

function setLocked(locked) {
  codeForm.hidden = !locked;
  chatForm.hidden = locked;
  if (!chat.hidden) (locked ? $("code") : $("message")).focus();
}

function setBusy(busy) {
  $("checking").hidden = !busy;
  $("send").disabled = busy;
  codeForm.querySelector("button").disabled = busy;
}

// Returns {status, body}, or null if the chat was hidden while waiting.
async function call(path, data) {
  const request = new AbortController();
  current = request;
  const timer = setTimeout(() => request.abort(), TIMEOUT_MS);
  const options = { signal: request.signal, credentials: "same-origin", cache: "no-store" };
  if (data) {
    options.method = "POST";
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(data);
  }
  let result;
  try {
    const response = await fetch(path, options);
    result = { status: response.status, body: await response.json() };
  } catch {
    result = { status: 0, body: {} };
  } finally {
    clearTimeout(timer);
  }
  if (current !== request) return null;
  current = null;
  return result;
}

async function openChat() {
  chat.hidden = false;
  bob.setAttribute("aria-expanded", "true");
  messages.replaceChildren();
  bubble("bob", WELCOME);
  $("hide").focus();
  const result = await call("/v1/session");
  if (!result) return;
  setLocked(!(result.status === 200 && result.body.unlocked));
}

function hideChat() {
  if (current) current.abort();
  current = null;
  chat.hidden = true;
  bob.setAttribute("aria-expanded", "false");
  messages.replaceChildren();
  codeForm.reset();
  chatForm.reset();
  $("code-error").textContent = "";
  codeForm.hidden = chatForm.hidden = true;
  setBusy(false);
}

bob.addEventListener("click", () => (chat.hidden ? openChat() : hideChat()));
$("start").addEventListener("click", () => { if (chat.hidden) openChat(); });
$("hide").addEventListener("click", () => { hideChat(); bob.focus(); });
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !chat.hidden) { hideChat(); bob.focus(); }
});
// The browser may keep a page in memory for its Back button.
window.addEventListener("pagehide", hideChat);

codeForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (current) return;
  const code = $("code").value;
  $("code").value = "";
  $("code-error").textContent = "";
  setBusy(true);
  $("checking").hidden = true;
  const result = await call("/v1/session", { code });
  if (!result) return;
  setBusy(false);
  if (result.status === 200) setLocked(false);
  else {
    $("code-error").textContent = result.body.error || NO_ANSWER;
    $("code").focus();
  }
});

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = $("message").value.trim();
  if (!message || current) return;
  $("message").value = "";
  bubble("user", message);
  setBusy(true);
  const result = await call("/v1/chat", { message });
  if (!result) return;
  setBusy(false);
  if (result.status === 200) showAnswer(result.body);
  else bubble("critical", result.body.error || NO_ANSWER);
  if (result.status === 401) setLocked(true);
  // On a phone, focus would open the keyboard over the answer.
  else if (matchMedia("(pointer: fine)").matches) $("message").focus({ preventScroll: true });
});
