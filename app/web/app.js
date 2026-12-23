"use strict";

// All text is added with textContent, so nothing typed or received can run as code.
// Nothing is saved in the browser. The access cookie cannot be read here.

const WELCOME = "Hi, I am Bob. Tell me what happened, in English, Hindi or Hinglish.\nनमस्ते, मैं बॉब हूँ। बताइए, क्या हुआ?";
const NO_ANSWER = "Bob could not answer. If anyone is in danger, call 112 now.\nबॉब जवाब नहीं दे सका। अगर कोई खतरे में है, तो अभी 112 पर कॉल करें।";
// The first question for each picture. The danger rules and the user's words always beat the picture.
const QUESTIONS = {
  road_accident: "Is anyone hurt? Tell me what happened on the road.\nक्या किसी को चोट लगी है? बताइए, सड़क पर क्या हुआ?",
  medical_emergency: "Is the person awake and breathing? Tell me what is wrong.\nक्या वे होश में हैं और साँस ले रहे हैं? बताइए, क्या तकलीफ़ है?",
  violence: "Are you in a safe place right now? Tell me what happened.\nक्या आप अभी सुरक्षित जगह पर हैं? बताइए, क्या हुआ?",
  domestic_violence: "Is it safe to type right now? You can press Hide at any time.\nक्या अभी लिखना सुरक्षित है? आप कभी भी Hide दबा सकते हैं।",
  cyber_fraud: "Did you lose money or share an OTP? Tell me what happened.\nक्या पैसे कटे हैं या आपने OTP बताया है? बताइए, क्या हुआ?",
};
// Made-up messages that anyone can tap to see how Bob answers.
const EXAMPLES = [
  "Mere account se paise kat gaye",
  "My scooter hit a wall and the mirror is broken",
  "मेरी माँ को तेज़ बुखार है",
  "I cut my finger with broken glass, it is bleeding",
];
const LANG = { english: "en", hindi: "hi", hinglish: "hi-Latn" };
const TIMEOUT_MS = 60000;

const $ = (id) => document.getElementById(id);
const chat = $("chat"), bob = $("bob"), messages = $("messages");
const codeForm = $("code-form"), chatForm = $("chat-form");
let current = null; // The running request. Hide cancels it.
let hint = null; // The picture that was tapped.
let opener = bob; // Gets the focus back when the chat closes.

function setMood(mood) {
  $("face").src = `/static/art/bob-${mood}.svg`;
}

function add(parent, tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  parent.append(element);
  return element;
}

function bubble(kind, text) {
  for (const old of messages.children) old.classList.add("old");
  const box = add(messages, "div", "", `bubble ${kind}`);
  if (text) add(box, "p", text);
  messages.scrollTop = messages.scrollHeight;
  return box;
}

function showAnswer(answer) {
  const critical = answer.urgency === "critical";
  const box = bubble(critical ? "critical" : "bob", answer.reply);
  chat.classList.toggle("calm", critical);
  setMood("reassuring");
  box.lang = LANG[answer.language] || "en";
  const steps = add(box, "ol", "", "steps");
  for (const step of answer.steps) add(steps, "li", step);
  for (const contact of answer.contacts) {
    const link = add(box, "a", "", "contact");
    link.lang = "en";
    if (/^\d+$/.test(contact.number)) link.href = `tel:${contact.number}`;
    add(link, "strong", contact.number);
    if (contact.number === "112") link.classList.add("call-112");
    add(link, "span", contact.name);
  }
  if (answer.next_question) add(box, "p", answer.next_question, "question");
  const two = answer.checked_by === "two_layers";
  add(box, "p", two ? "Checked by two layers" : "Fixed safe steps", `checked ${two ? "two_layers" : ""}`).lang = "en";
  add(box, "p", answer.notice, "notice");
  messages.scrollTop = box.offsetTop - 12;
}

function showExamples() {
  if ($("examples")) return;
  const box = add(messages, "div", "", "examples");
  box.id = "examples";
  add(box, "p", "Or tap an example:");
  for (const text of EXAMPLES) {
    const button = add(box, "button", text);
    button.type = "button";
    button.lang = /[\u0900-\u097f]/.test(text) ? "hi" : "en";
    button.addEventListener("click", () => sendMessage(text));
  }
}

function setLocked(locked) {
  if (!locked) showExamples();
  codeForm.hidden = !locked;
  chatForm.hidden = locked;
  if (!chat.hidden) (locked ? $("code") : $("message")).focus();
}

function setBusy(busy) {
  $("checking").hidden = !busy;
  if (busy) messages.scrollTop = messages.scrollHeight;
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

async function openChat(topic) {
  hint = topic || null;
  opener = document.activeElement === document.body ? bob : document.activeElement;
  chat.hidden = false;
  document.body.classList.add("chat-open");
  bob.setAttribute("aria-expanded", "true");
  messages.replaceChildren();
  setMood("listening");
  bubble("bob", hint ? QUESTIONS[hint] : WELCOME);
  $("hide").focus();
  const result = await call("/v1/session");
  if (!result) return;
  setLocked(!(result.status === 200 && result.body.unlocked));
}

function hideChat() {
  if (current) current.abort();
  current = null;
  hint = null;
  chat.hidden = true;
  document.body.classList.remove("chat-open");
  chat.classList.remove("calm");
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
for (const topic of document.querySelectorAll(".topic")) {
  topic.addEventListener("click", () => {
    if (!chat.hidden) hideChat();
    openChat(topic.dataset.hint);
  });
}
$("hide").addEventListener("click", () => { hideChat(); opener.focus(); });
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !chat.hidden) { hideChat(); opener.focus(); }
});
// On a phone, the floating Bob waits until the big "Talk to Bob" button is off the screen.
new IntersectionObserver(([start]) => bob.classList.toggle("wait", start.isIntersecting)).observe($("start"));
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

async function sendMessage(message) {
  if (!message || current) return;
  $("examples")?.remove();
  $("message").value = "";
  chat.classList.remove("calm");
  bubble("user", message);
  setMood("checking");
  setBusy(true);
  const result = await call("/v1/chat", { message, hint });
  if (!result) return;
  setBusy(false);
  if (result.status === 200) showAnswer(result.body);
  else {
    setMood("listening");
    bubble("critical", result.body.error || NO_ANSWER);
  }
  if (result.status === 401) setLocked(true);
  // On a phone, focus would open the keyboard over the answer.
  else if (matchMedia("(pointer: fine)").matches) $("message").focus({ preventScroll: true });
}

chatForm.addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage($("message").value.trim());
});
