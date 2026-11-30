const $ = (id) => document.getElementById(id);

let armed = true;
let alarmOn = true;
let lastEventId = 0;
let bannerTimer = null;

async function post(url, body) {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body || {}),
  });
  return r.json();
}

function showBanner(label) {
  $("banner-animal").textContent = label.toUpperCase();
  $("banner").classList.remove("hidden");
  clearTimeout(bannerTimer);
  bannerTimer = setTimeout(() => $("banner").classList.add("hidden"), 8000);
}

function renderStatus(d) {
  const cam = $("chip-cam");
  cam.textContent = d.camera_ok ? "Camera Online" : "Camera Offline";
  cam.className = "chip " + (d.camera_ok ? "ok" : "bad");

  $("chip-fps").textContent = `${d.fps} FPS`;
  $("chip-mode").textContent = `Model: ${d.mode}`;
  $("live-dot").style.background = d.camera_ok ? "var(--red)" : "var(--muted)";

  armed = d.armed;
  $("btn-arm").textContent = armed ? "Disarm System" : "Arm System";
  $("btn-arm").className = "btn " + (armed ? "btn-primary" : "btn-danger");

  alarmOn = d.alarm_enabled;
  $("btn-alarm").textContent = `Alarm: ${alarmOn ? "ON" : "OFF"}`;

  $("s-today").textContent = d.stats.today;
  $("s-total").textContent = d.stats.total;
  $("s-live").textContent = d.live_detections.length;

  // live labels over the video
  $("feed-tags").innerHTML = d.live_detections
    .map((x) => `<span>${x.label} ${(x.confidence * 100).toFixed(0)}%</span>`)
    .join("");

  // 24h breakdown
  const bd = $("breakdown");
  bd.innerHTML = d.stats.by_label_24h.length
    ? d.stats.by_label_24h.map((r) => `<li>${r.label}<b>${r.n}</b></li>`).join("")
    : '<li class="muted">No intrusions yet</li>';

  // watch list (render once)
  const wt = $("watch-tags");
  if (!wt.dataset.filled) {
    wt.innerHTML = d.watching.map((c) => `<span>${c}</span>`).join("");
    wt.dataset.filled = "1";
  }
}

function renderEvents(events) {
  const g = $("gallery");
  if (!events.length) {
    g.innerHTML = '<p class="muted">Captures will appear here the moment an animal is detected.</p>';
    return;
  }

  if (events[0].id !== lastEventId) {
    if (lastEventId !== 0) showBanner(events[0].label);
    lastEventId = events[0].id;
  }

  g.innerHTML = events
    .map((e) => {
      const t = new Date(e.ts).toLocaleString("en-IN", { hour12: true });
      return `<div class="card">
        <img src="/${e.image}?v=${e.id}" alt="${e.label} capture" loading="lazy">
        <div class="card-body">
          <h3>${e.label}<em>${(e.confidence * 100).toFixed(0)}%</em></h3>
          <time>${t}</time>
          ${e.alarm_fired ? '<span class="fired">Deterrent sound played</span>' : ""}
        </div>
      </div>`;
    })
    .join("");
}

async function tick() {
  try {
    const [s, e] = await Promise.all([
      fetch("/api/status").then((r) => r.json()),
      fetch("/api/events?limit=24").then((r) => r.json()),
    ]);
    renderStatus(s);
    renderEvents(e);
  } catch (err) {
    $("chip-cam").textContent = "Server Offline";
    $("chip-cam").className = "chip bad";
  }
}

$("btn-arm").onclick = async () => { await post("/api/arm", { armed: !armed }); tick(); };
$("btn-alarm").onclick = async () => { await post("/api/alarm", { enabled: !alarmOn }); tick(); };
$("btn-test").onclick = () => post("/api/alarm/test", { label: "monkey" });
$("btn-stop").onclick = () => post("/api/alarm/stop");
$("btn-clear").onclick = async () => {
  if (confirm("Delete all logged events and captured images?")) {
    await post("/api/clear");
    lastEventId = 0;
    tick();
  }
};

// keep the MJPEG stream alive if the browser drops it
$("feed").onerror = () => {
  setTimeout(() => { $("feed").src = "/video_feed?t=" + Date.now(); }, 1500);
};

tick();
setInterval(tick, 1200);
