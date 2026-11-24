// 돌아다니는 캐릭터 + 제한형 챗봇
// 서버(congestion/chat.py)가 다음 질문과 버튼을 정해 주고, 여기서는 그리기만 해요.
// 모은 답(answers)은 이 화면에서만 기억해요 (새로고침하면 처음부터).
(function () {
  const buddy = document.getElementById("buddy");
  const chat = document.getElementById("chat");
  if (!buddy || !chat) return;

  const log = document.getElementById("chat-log");
  const optionsBox = document.getElementById("chat-options");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-text");
  const api = chat.dataset.api;
  let answers = {};
  let started = false;

  // ── 캐릭터가 화면 아래를 왔다 갔다 ──
  let x = 20, dir = 1;
  function walk() {
    if (chat.hidden) {
      const max = window.innerWidth - buddy.offsetWidth - 20;
      x += dir * 1.2;
      if (x > max || x < 20) { dir *= -1; x = Math.min(Math.max(x, 20), max); }
      buddy.style.left = x + "px";
      buddy.classList.toggle("flip", dir < 0);
    }
    requestAnimationFrame(walk);
  }
  requestAnimationFrame(walk);

  // ── 말풍선 ──
  function bubble(text, who) {
    const div = document.createElement("div");
    div.className = "chat-msg " + who;
    div.textContent = text;                 // 글자만 넣어요 (HTML 안 섞이게)
    log.appendChild(div);
    log.scrollTop = log.scrollHeight;
  }

  // ── 버튼 그리기 ──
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
        d.addEventListener("change", () => {
          if (!d.value) return;
          bubble(d.value, "me");
          answers[opt.key] = d.value;
          send();
        });
        wrap.appendChild(d);
        optionsBox.appendChild(wrap);
      } else {
        const b = document.createElement("button");
        b.type = "button"; b.textContent = opt.label; b.className = "chip";
        b.addEventListener("click", () => {
          bubble(opt.label, "me");
          if (opt.reset) answers = {};
          Object.entries(opt.set || {}).forEach(([k, v]) => {
            if (v === null) delete answers[k]; else answers[k] = v;
          });
          send();
        });
        optionsBox.appendChild(b);
      }
    });
  }

  // ── 서버에 물어보기 ──
  async function send(text) {
    const params = new URLSearchParams(answers);
    if (text) params.set("text", text);
    optionsBox.innerHTML = "<small>…</small>";
    try {
      const res = await fetch(api + "?" + params.toString());
      const data = await res.json();
      answers = data.answers || {};
      data.messages.forEach(m => bubble(m, "bot"));
      drawOptions(data.options || []);
    } catch (e) {
      bubble("앗, 연결이 잠깐 끊겼어요. 다시 눌러 주세요!", "bot");
      drawOptions([{ label: "다시 시도", set: {} }]);
    }
  }

  // ── 열기·닫기 ──
  function open() {
    chat.hidden = false;
    if (!started) { started = true; send(); }
    input.focus();
  }
  buddy.addEventListener("click", () => (chat.hidden ? open() : (chat.hidden = true)));
  document.getElementById("chat-close").addEventListener("click", () => (chat.hidden = true));
  document.querySelectorAll("[data-open-chat]").forEach(el => el.addEventListener("click", open));

  form.addEventListener("submit", e => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    bubble(text, "me");
    input.value = "";
    send(text);
  });
})();
