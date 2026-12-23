"use strict";

// All text is added with textContent, so nothing typed or received can run as code.
// Nothing is saved in the browser. The access cookie cannot be read here.

const WELCOME = "Hi, I am Bob. Tell me what happened, in English, Hindi or Hinglish.\nनमस्ते, मैं बॉब हूँ। बताइए, क्या हुआ?";
const NO_ANSWER = "Bob could not answer. If anyone is in danger, call 112 now.\nबॉब जवाब नहीं दे सका। अगर कोई खतरे में है, तो अभी 112 पर कॉल करें।";
// The first question for each picture. The danger rules and the user's words always beat the picture.
const QUESTIONS = {
  road_accident: "Is anyone hurt? Tell me what happened on the road.\nक्या किसी को चोट लगी है? बताइए, सड़क पर क्या हुआ?",
  medical_emergency: "Is anyone unconscious or having trouble breathing? Tell me what is wrong.\nक्या कोई बेहोश है या किसी को साँस लेने में दिक्कत है? बताइए, क्या तकलीफ़ है?",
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
let place = null; // Where the page was when the chat opened.

const reduced = matchMedia("(prefers-reduced-motion: reduce)");
// Focus in a text box opens the keyboard of a touch screen, so there the chat never does it by itself.
const touch = matchMedia("(pointer: coarse)");
// The same rule as in style.css: here the chat fills the screen.
const full = matchMedia("(max-width: 560px), (max-height: 500px) and (pointer: coarse)");
const mayMove = () => !reduced.matches && !document.body.classList.contains("still");

// Plays a short CSS animation again.
function play(element, name) {
  element.classList.remove(name);
  if (!mayMove()) return;
  element.getBoundingClientRect(); // The browser notices that the class was gone.
  element.classList.add(name);
}

function setMood(mood) {
  const picture = `/static/art/bob-${mood}.svg`;
  if ($("face").getAttribute("src") === picture) return;
  $("face").src = picture;
  play($("face"), "new");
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

function addStep(steps, text) {
  const item = add(steps, "li");
  const button = add(item, "button", text);
  button.type = "button";
  button.setAttribute("aria-pressed", "false");
  button.addEventListener("click", () => button.setAttribute("aria-pressed", String(item.classList.toggle("done"))));
}

function showAnswer(answer) {
  const critical = answer.urgency === "critical";
  const plain = critical || answer.guide.startsWith("emotional_support"); // No motion, no decoration.
  // First stop everything that moves, so that the answer is there at once.
  document.body.classList.toggle("still", plain);
  const box = bubble(plain ? "critical" : "bob", answer.reply);
  chat.classList.toggle("calm", plain);
  setMood("reassuring");
  box.lang = LANG[answer.language] || "en";
  const steps = add(box, "ol", "", "steps");
  for (const step of answer.steps) {
    if (plain) add(steps, "li", step); // Plain and calm: only text.
    else addStep(steps, step);
  }
  for (const contact of answer.contacts) {
    const link = add(box, "a", "", "contact");
    link.lang = "en";
    if (/^\d+$/.test(contact.number)) link.href = `tel:${contact.number}`;
    add(link, "strong", contact.number);
    link.classList.add(contact.number === "112" ? "call-112" : "helpline");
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

// Focus on the name also closes the keyboard.
const focusName = () => $("chat-name").focus({ preventScroll: true });

// ---------- Keyboard of a phone ----------

// An iPhone keyboard covers the page and does not make it smaller. The chat follows the part that can be seen.
const view = window.visualViewport;
function fitChat() {
  const zoomed = view.scale > 1.01; // Zoomed in with two fingers: leave the chat as it is.
  const keyboard = innerHeight - view.height > 100;
  const set = (name, value) => (value ? chat.style.setProperty(name, value) : chat.style.removeProperty(name));
  set("--view-height", !zoomed && `${view.height}px`);
  set("--view-top", !zoomed && `${view.offsetTop}px`);
  set("--safe-bottom", !zoomed && keyboard && "0px"); // The home bar is behind the keyboard.
}
function followView(on) {
  if (!view) return; // style.css then uses 100dvh.
  const change = on ? "addEventListener" : "removeEventListener";
  view[change]("resize", fitChat);
  view[change]("scroll", fitChat);
  if (on) fitChat();
  else for (const name of ["--view-height", "--view-top", "--safe-bottom"]) chat.style.removeProperty(name);
}

// When the keyboard takes space, the last message stays in view.
let space = 0;
new ResizeObserver(() => {
  const before = space;
  space = messages.clientHeight;
  const last = [...messages.querySelectorAll(".bubble")].pop();
  if (!last || !full.matches || space >= before) return;
  const start = last.offsetTop - 12, end = last.offsetTop + last.offsetHeight + 12 - space;
  messages.scrollTop = Math.min(Math.max(messages.scrollTop, Math.min(start, end)), Math.max(start, end));
}).observe(messages);

// ---------- Back button of a phone ----------

// The open chat is one step in the history. It holds no text and does not change the address.
let hasStep = false;
let leaving = false; // True until the browser has gone back.
function addBackStep() {
  if (hasStep || leaving || !(touch.matches || full.matches)) return;
  history.pushState({ chat: true }, "");
  hasStep = true;
}
function removeBackStep() {
  if (!hasStep) return;
  hasStep = false;
  leaving = true;
  history.back();
}
window.addEventListener("popstate", (event) => {
  if (leaving) {
    leaving = false;
    if (!chat.hidden) addBackStep(); // Opened again very quickly.
    return;
  }
  hasStep = Boolean(event.state?.chat);
  if (!hasStep && !chat.hidden) closeChat();
  else if (hasStep && chat.hidden) openChat(); // The Forward button.
});
// After a reload, or on the way back from another page, the chat is closed but its step is still there.
window.addEventListener("pageshow", () => {
  hasStep = Boolean(history.state?.chat);
  leaving = false;
  if (chat.hidden) removeBackStep();
});

function setLocked(locked) {
  if (!locked) showExamples();
  codeForm.hidden = !locked;
  chatForm.hidden = locked;
  if (chat.hidden) return;
  if (touch.matches) focusName();
  else (locked ? $("code") : $("message")).focus();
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
  place = { x: innerWidth, y: scrollY };
  chat.hidden = false;
  document.body.classList.add("chat-open");
  followView(true);
  addBackStep();
  bob.setAttribute("aria-expanded", "true");
  messages.replaceChildren();
  setMood("listening");
  bubble("bob", hint ? QUESTIONS[hint] : WELCOME);
  if (touch.matches) focusName();
  else $("hide").focus();
  const result = await call("/v1/session");
  if (!result) return;
  setLocked(!(result.status === 200 && result.body.unlocked));
}

function hideChat() {
  if (current) current.abort();
  current = null;
  hint = null;
  chat.hidden = true;
  followView(false);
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

// Closes the chat and goes back to the same place on the page.
function closeChat() {
  const { x, y } = place;
  hideChat();
  opener.focus({ preventScroll: full.matches });
  if (full.matches && innerWidth === x && scrollY !== y) scrollTo(0, y);
  removeBackStep();
}

bob.addEventListener("click", () => (chat.hidden ? openChat() : closeChat()));
$("start").addEventListener("click", () => { if (chat.hidden) openChat(); });
for (const topic of document.querySelectorAll(".topic")) {
  topic.addEventListener("click", () => {
    if (!chat.hidden) hideChat();
    openChat(topic.dataset.hint);
  });
}
$("hide").addEventListener("click", closeChat);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !chat.hidden) closeChat();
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
    if (!touch.matches) $("code").focus();
  }
});

async function sendMessage(message) {
  if (!message || current) return;
  $("examples")?.remove();
  $("message").value = "";
  if (touch.matches) focusName(); // Closes the keyboard, so that the whole answer can be read.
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

$("message").addEventListener("input", () => { if (!current) setMood("listening"); });

// ---------- Moving pictures ----------
// Only extras. If anything here fails, the page and the chat still work.

const hero = $("hero"), say = $("say"), cover = document.querySelector(".cover");
const eyes = hero.querySelector(".look");
const tagline = say.textContent;
const lines = hero.dataset.lines.split("|");
let nextLine = 0;
let sayTimer = 0;
setTimeout(() => document.body.classList.add("opened"), 1600);

function speak(text) {
  say.textContent = text;
  say.lang = /ya|kuch/.test(text) ? "hi-Latn" : "en";
  play(say, "new");
}
hero.addEventListener("click", () => {
  document.body.classList.add("opened");
  play(hero, "jumps");
  speak(lines[nextLine]);
  nextLine = (nextLine + 1) % lines.length;
  clearTimeout(sayTimer);
  sayTimer = setTimeout(() => speak(tagline), 6000);
});

setInterval(() => { if (!document.hidden && !cover.classList.contains("away")) play(hero, "blinks"); }, 4300);

let mouse = null;
document.addEventListener("pointermove", (event) => {
  if (event.pointerType !== "mouse" || cover.classList.contains("away")) return;
  if (!mouse) {
    requestAnimationFrame(() => {
      const box = hero.getBoundingClientRect();
      const x = mouse.x - box.left - box.width / 2, y = mouse.y - box.top - box.height * 0.45;
      const far = Math.max(Math.hypot(x, y), 90);
      eyes.style.transform = mayMove() ? `translate(${(6 * x / far).toFixed(1)}px, ${(4 * y / far).toFixed(1)}px)` : "";
      mouse = null;
    });
  }
  mouse = { x: event.clientX, y: event.clientY };
}, { passive: true });

document.addEventListener("visibilitychange", () => document.body.classList.toggle("paused", document.hidden));
new IntersectionObserver(([shown]) => cover.classList.toggle("away", !shown.isIntersecting)).observe(cover);

// Panels appear while scrolling. Only the observer itself hides them, so they can never stay hidden without it.
const noHover = matchMedia("(hover: none)");
const reveal = new IntersectionObserver((entries) => {
  for (const { target, isIntersecting } of entries) {
    if (!isIntersecting) {
      // A panel that is partly on the screen stays, so there is never an empty space.
      if (mayMove() && target.getBoundingClientRect().top > innerHeight) target.classList.add("soon");
      continue;
    }
    target.classList.remove("soon");
    reveal.unobserve(target);
    // A touch screen has no hover, so the scene plays when the panel appears.
    if (noHover.matches && target.matches(".topic")) play(target, "play");
  }
}, { rootMargin: "0px 0px -8% 0px" });
for (const panel of document.querySelectorAll(".topic, .strip li")) reveal.observe(panel);
