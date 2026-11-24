// 캐릭터 + 제한형 챗봇
// · 처음엔 왼쪽 아래에 가만히 서 있어요. 누르거나 챗봇을 열면 돌아다니기 시작해요.
// · 서버(congestion/chat.py)가 다음 질문·버튼·말풍선 순서(bubbles: [{pose, text}, …])를 정해 주고, 여기서는 그리기만 해요.
//   예) 답을 고르면 "아하! 내일, 알겠어요!"(아하 포즈) → 1.6초 뒤 "몇 시쯤 가세요?"(기본 포즈)
// · 포즈 4가지: base(기본) / aha(아하!) / happy(신남) / think(생각 중)
// · 입력 중이거나 한동안 아무것도 안 하면 "기다리는 중... zzz", 서버에 묻는 동안은 생각 중 포즈
// 모은 답(answers)은 이 화면에서만 기억해요 (새로고침하면 처음부터).
(function () {
  const buddy = document.getElementById("buddy");
  const chat = document.getElementById("chat");
  if (!buddy || !chat) return;

  const body = document.getElementById("buddy-body");
  const img = document.getElementById("buddy-img");
  const speech = document.getElementById("buddy-bubble");
  const poses = JSON.parse(document.getElementById("buddy-poses").textContent);
  const log = document.getElementById("chat-log");
  const optionsBox = document.getElementById("chat-options");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-text");
  const api = chat.dataset.api;

  const WAIT_TEXT = "기다리는 중... zzz";
  // 캐릭터 그림이 원래 바라보는 방향. 걸어가는 쪽을 보도록 반대쪽으로 갈 때만 좌우로 뒤집어요.
  // (그림이 오른쪽을 보고 있으면 "right" 로 바꾸면 돼요)
  const IMAGE_FACES = "left";
  // 이 포즈일 땐 멈춰 서서 원래 방향으로 (느낌표·물음표 글자가 거꾸로 보이지 않게)
  const STILL_POSES = ["aha", "think"];
  const IDLE_MS = 12000;            // 이만큼 아무것도 안 하면 zzz
  let answers = {};
  let started = false;
  let sleeping = false;
  let idleTimer = null;
  let playTimer = null;
  const STEP_MS = 1600;             // 말풍선 하나 보여주는 시간

  // 포즈 그림 미리 불러오기 (바꿀 때 깜빡이지 않게)
  Object.values(poses).forEach(src => { const i = new Image(); i.src = src; });

  // ── 포즈 + 말풍선 ──
  function setPose(pose) {
    img.src = poses[pose] || poses.base;
    buddy.dataset.pose = pose;
  }
  function say(text, pose) {
    sleeping = false;
    buddy.classList.remove("sleepy");
    speech.textContent = text;
    speech.hidden = !text;
    if (pose) setPose(pose);
    resetIdle();
  }
  function play(bubbles) {          // 말풍선 여러 개를 차례로, 마지막 것은 그대로 남겨요
    clearTimeout(playTimer);
    const list = (bubbles || []).filter(b => b && b.text);
    if (!list.length) return;
    let i = 0;
    (function next() {
      say(list[i].text, list[i].pose || "base");
      i += 1;
      if (i < list.length) playTimer = setTimeout(next, STEP_MS);
    })();
  }
  function sleep() {
    clearTimeout(playTimer);
    sleeping = true;
    buddy.classList.add("sleepy");
    speech.textContent = WAIT_TEXT;
    speech.hidden = false;
    setPose("base");
  }
  function resetIdle() {
    clearTimeout(idleTimer);
    if (!chat.hidden) idleTimer = setTimeout(sleep, IDLE_MS);
  }

  // ── 챗봇이 열려 있을 때만 화면 아래를 왔다 갔다 (zzz·아하!·생각 중엔 멈춤) ──
  // 좁은 화면(style.css 의 같은 숫자)에선 캐릭터가 챗봇 창 '위'에 서니까 화면 전체 너비를 걸어요.
  const STACKED = window.matchMedia("(max-width: 700px)");
  let x = 16, dir = 1;
  function walk() {
    const still = sleeping || STILL_POSES.includes(buddy.dataset.pose);
    if (!chat.hidden && !still) {
      const edge = STACKED.matches ? window.innerWidth : chat.getBoundingClientRect().left;  // 넓은 화면: 챗봇 창 왼쪽까지만
      const max = Math.max(16, edge - buddy.offsetWidth - 16);
      x += dir * 0.8;
      if (x > max || x < 16) { dir *= -1; x = Math.min(Math.max(x, 16), max); }
      buddy.style.left = x + "px";
      const goingRight = dir > 0;
      body.classList.toggle("flip", IMAGE_FACES === "left" ? goingRight : !goingRight);   // 가는 쪽 바라보기
    } else {
      body.classList.remove("flip");          // 멈춰 있을 땐 원래 방향
    }
    requestAnimationFrame(walk);
  }
  requestAnimationFrame(walk);

  // ── 챗봇 말풍선(창 안) ──
  function bubble(text, who) {
    const div = document.createElement("div");
    div.className = "chat-msg " + who;
    div.textContent = text;                 // 글자만 넣어요 (HTML 안 섞이게)
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  // ── 버튼 그리기 ──
  function choose(label) { bubble(label, "me"); }
  function drawOptions(options) {
    optionsBox.innerHTML = "";
    options.forEach(opt => {
      if (opt.href) {
        const a = document.createElement("a");
        a.href = opt.href; a.textContent = opt.label; a.className = "chip";
        optionsBox.appendChild(a);
      } else if (opt.input === "date") {
        const wrap = document.createElement("label");
        wrap.className = "chip";
        wrap.textContent = opt.label + " ";
        const d = document.createElement("input");
        d.type = "date"; if (opt.min) d.min = opt.min;
        d.addEventListener("focus", sleep);              // 날짜 고르는 중 → zzz
        d.addEventListener("change", () => {
          if (!d.value) return;
          choose(d.value);
          answers[opt.key] = d.value;
          send("", [opt.key]);
        });
        wrap.appendChild(d);
        optionsBox.appendChild(wrap);
      } else {
        const b = document.createElement("button");
        b.type = "button"; b.textContent = opt.label; b.className = "chip";
        b.addEventListener("click", () => {
          choose(opt.label);
          if (opt.reset) answers = {};
          const newKeys = [];
          Object.entries(opt.set || {}).forEach(([k, v]) => {
            if (v === null) delete answers[k]; else { answers[k] = v; newKeys.push(k); }
          });
          send("", newKeys);
        });
        optionsBox.appendChild(b);
      }
    });
  }

  // ── 서버에 물어보기 ──
  async function send(text, newKeys) {
    const params = new URLSearchParams(answers);
    if (text) params.set("text", text);
    if (newKeys && newKeys.length) params.set("new", newKeys.join(","));
    optionsBox.innerHTML = "<small>…</small>";
    say("음… 알아보는 중!", "think");
    try {
      const res = await fetch(api + "?" + params.toString());
      const data = await res.json();
      answers = data.answers || {};
      data.messages.forEach(m => bubble(m, "bot"));
      drawOptions(data.options || []);
      play(data.bubbles || [{ pose: data.pose, text: data.bubble || data.messages[data.messages.length - 1] }]);
    } catch (e) {
      bubble("앗, 연결이 잠깐 끊겼어요. 다시 눌러 주세요!", "bot");
      drawOptions([{ label: "다시 시도", set: {} }]);
      say("앗, 연결이 끊겼어요…", "think");
    }
  }

  // ── 열기·닫기 ──
  function open() {
    chat.hidden = false;
    document.body.classList.add("chat-open");
    if (!started) { started = true; send(); } else { say("다시 왔네요! 뭐든 골라 주세요.", "happy"); }
  }
  function close() {
    chat.hidden = true;
    document.body.classList.remove("chat-open");
    clearTimeout(idleTimer);
    clearTimeout(playTimer);
    sleeping = false;
    buddy.classList.remove("sleepy");
    x = 16; buddy.style.left = x + "px"; body.classList.remove("flip");   // 제자리로
    say("궁금하면 또 불러 주세요!", "base");
  }
  body.addEventListener("click", () => (chat.hidden ? open() : close()));
  document.getElementById("chat-close").addEventListener("click", close);
  document.querySelectorAll("[data-open-chat]").forEach(el => el.addEventListener("click", open));

  // 글자 입력 중 → zzz
  input.addEventListener("input", () => { if (input.value.trim()) sleep(); });

  form.addEventListener("submit", e => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    bubble(text, "me");
    input.value = "";
    send(text);
  });
})();
