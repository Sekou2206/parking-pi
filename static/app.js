const $ = (id) => document.getElementById(id);

const state = {
  mode: "live",
  spots: [],
  draft: null,
  selected: -1,
  status: null,
  dirty: false,
};

const video = $("video");
const frame = $("frame");
const svg = $("draw");
const labels = $("labels");

function setMode(mode) {
  if (state.mode === "edit" && mode !== "edit" && state.dirty) {
    if (!confirm("Des places ne sont pas enregistrées. Quitter quand même ?")) return;
    state.dirty = false;
  }
  state.mode = mode;
  document.querySelectorAll("#modes button").forEach((b) => b.classList.toggle("on", b.dataset.mode === mode));
  $("live-panel").classList.toggle("hidden", mode === "edit");
  $("edit-panel").classList.toggle("hidden", mode !== "edit");
  frame.classList.toggle("editing", mode === "edit");
  const tag = $("tag");
  tag.className = "tag";
  if (mode === "live") {
    tag.textContent = "EN DIRECT";
    video.src = "/stream.mjpg?t=" + Date.now();
    clearOverlay();
  } else if (mode === "mask") {
    tag.textContent = "CE QUE VOIT L'ALGO";
    tag.classList.add("algo");
    video.src = "/stream.mjpg?view=mask&t=" + Date.now();
    clearOverlay();
  } else {
    tag.textContent = "RÉGLAGE";
    tag.classList.add("edit");
    takePhoto();
    loadEditData();
  }
}

function clearOverlay() {
  svg.innerHTML = "";
  labels.innerHTML = "";
}

function takePhoto() {
  video.src = "/api/snapshot.jpg?t=" + Date.now();
}

async function loadEditData() {
  const [spots, settings] = await Promise.all([
    fetch("/api/spots").then((r) => r.json()),
    fetch("/api/settings").then((r) => r.json()),
  ]);
  state.spots = spots.spots.map((s) => ({ name: s.name, points: s.points }));
  state.draft = null;
  state.selected = -1;
  state.dirty = false;
  $("thr").value = settings.threshold;
  $("smooth").value = settings.smoothing;
  showSettings();
  renderEdit();
}

function polyPoints(points) {
  return points.map(([x, y]) => `${x},${y}`).join(" ");
}

function centroid(points) {
  const n = points.length;
  return [points.reduce((a, p) => a + p[0], 0) / n, points.reduce((a, p) => a + p[1], 0) / n];
}

function renderEdit() {
  const ns = "http://www.w3.org/2000/svg";
  svg.innerHTML = "";
  labels.innerHTML = "";
  state.spots.forEach((spot, i) => {
    const poly = document.createElementNS(ns, "polygon");
    poly.setAttribute("points", polyPoints(spot.points));
    poly.setAttribute("class", "spot-poly" + (i === state.selected ? " selected" : ""));
    svg.appendChild(poly);
    const [cx, cy] = centroid(spot.points);
    const plate = document.createElement("div");
    plate.className = "plate";
    plate.style.left = cx * 100 + "%";
    plate.style.top = cy * 100 + "%";
    plate.textContent = i + 1;
    labels.appendChild(plate);
  });
  if (state.draft && state.draft.length) {
    const line = document.createElementNS(ns, state.draft.length > 2 ? "polygon" : "polyline");
    line.setAttribute("points", polyPoints(state.draft));
    line.setAttribute("class", "draft-line");
    svg.appendChild(line);
    state.draft.forEach(([x, y]) => {
      const pin = document.createElement("div");
      pin.className = "pin";
      pin.style.left = x * 100 + "%";
      pin.style.top = y * 100 + "%";
      labels.appendChild(pin);
    });
  }
  const n = state.spots.length;
  $("edit-count").textContent = n + (n > 1 ? " places" : " place");
  updateHint();
}

function updateHint() {
  const hint = $("hint");
  if (state.draft) {
    hint.textContent = `Place ${state.spots.length + 1} : coin ${state.draft.length + 1} sur 4`;
  } else if (state.selected >= 0) {
    hint.textContent = `Place ${state.selected + 1} sélectionnée`;
  } else if (state.dirty) {
    hint.textContent = "Pense à enregistrer";
  } else {
    hint.textContent = "Clique sur une place pour la sélectionner.";
  }
}

function inside(point, poly) {
  const [x, y] = point;
  let hit = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i];
    const [xj, yj] = poly[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}

frame.addEventListener("click", (e) => {
  if (state.mode !== "edit") return;
  const rect = video.getBoundingClientRect();
  const x = (e.clientX - rect.left) / rect.width;
  const y = (e.clientY - rect.top) / rect.height;
  if (x < 0 || x > 1 || y < 0 || y > 1) return;
  const point = [Math.round(x * 10000) / 10000, Math.round(y * 10000) / 10000];
  if (state.draft) {
    state.draft.push(point);
    if (state.draft.length === 4) {
      state.spots.push({ name: null, points: state.draft });
      state.draft = null;
      state.selected = state.spots.length - 1;
      state.dirty = true;
    }
  } else {
    state.selected = state.spots.findIndex((s) => inside(point, s.points));
  }
  renderEdit();
});

$("btn-new").addEventListener("click", () => {
  state.draft = [];
  state.selected = -1;
  renderEdit();
});

$("btn-undo").addEventListener("click", () => {
  if (state.draft && state.draft.length) state.draft.pop();
  else if (state.draft) state.draft = null;
  renderEdit();
});

$("btn-delete").addEventListener("click", () => {
  if (state.selected < 0) return;
  state.spots.splice(state.selected, 1);
  state.selected = -1;
  state.dirty = true;
  renderEdit();
});

$("btn-clear").addEventListener("click", () => {
  if (!state.spots.length || !confirm("Effacer toutes les places ?")) return;
  state.spots = [];
  state.draft = null;
  state.selected = -1;
  state.dirty = true;
  renderEdit();
});

$("btn-photo").addEventListener("click", takePhoto);

$("btn-save").addEventListener("click", async () => {
  const res = await fetch("/api/spots", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ spots: state.spots.map((s, i) => ({ name: String(i + 1), points: s.points })) }),
  });
  if (res.ok) {
    state.dirty = false;
    $("hint").textContent = `${state.spots.length} places enregistrées`;
  } else {
    $("hint").textContent = "Erreur pendant l'enregistrement";
  }
});

function showSettings() {
  $("thr-out").textContent = Math.round($("thr").value * 100) + " %";
  $("smooth-out").textContent = $("smooth").value + " img";
}

let settingsTimer = null;
["thr", "smooth"].forEach((id) =>
  $(id).addEventListener("input", () => {
    showSettings();
    clearTimeout(settingsTimer);
    settingsTimer = setTimeout(() => {
      fetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ threshold: Number($("thr").value), smoothing: Number($("smooth").value) }),
      });
    }, 250);
  })
);

document.addEventListener("keydown", (e) => {
  if (state.mode !== "edit") return;
  if (e.key === "Escape" && state.draft) {
    state.draft = null;
    renderEdit();
  }
  if ((e.key === "Delete" || e.key === "Backspace") && state.selected >= 0 && !state.draft) {
    $("btn-delete").click();
  }
});

document.querySelectorAll("#modes button").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));

function sourceName(kind) {
  return { picamera: "caméra Pi", usb: "caméra USB", image: "photo de test", video: "vidéo de test" }[kind] || "aucune";
}

function render(status) {
  state.status = status;
  $("free").textContent = status.free;
  $("free").classList.toggle("full", status.total > 0 && status.free === 0);
  $("occupied").textContent = status.occupied;
  $("occ-word").textContent = status.occupied > 1 ? "occupées" : "occupée";
  $("total").textContent = status.total;
  $("gauge").style.width = status.total ? (status.occupied / status.total) * 100 + "%" : "0";
  $("fps").textContent = status.fps;
  $("source").textContent = sourceName(status.source);
  $("clock").textContent = status.updated ? new Date(status.updated * 1000).toLocaleTimeString("fr-FR") : "?";
  const notice = $("notice");
  notice.classList.toggle("hidden", !status.error);
  notice.textContent = status.error ? "Caméra : " + status.error : "";
  const tiles = $("tiles");
  $("empty").classList.toggle("hidden", status.spots.length > 0);
  tiles.innerHTML = status.spots
    .map(
      (s) =>
        `<div class="tile ${s.occupied ? "taken" : ""}"><b>${s.name}</b><small>${Math.round(s.ratio * 100)} %</small></div>`
    )
    .join("");
}

function connect() {
  const source = new EventSource("/api/events");
  source.onopen = () => {
    $("dot").className = "dot ok";
    $("conn").textContent = "Pi connecté";
  };
  source.onmessage = (e) => render(JSON.parse(e.data));
  source.onerror = () => {
    $("dot").className = "dot ko";
    $("conn").textContent = "Pi injoignable";
  };
}

video.addEventListener("error", () => {
  if (state.mode !== "edit") setTimeout(() => setMode(state.mode), 2000);
});

connect();
setMode("live");
