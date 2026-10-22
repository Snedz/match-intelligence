"use strict";

const SVG = "http://www.w3.org/2000/svg";
const PITCH_L = 105;
const PITCH_W = 68;
const RIBBON = { w: 800, h: 92 };
const GOAL_WORD = { en: "Goal", es: "Gol", fr: "But" };
const KIND = {
  goal: "Goal",
  big_chance: "High-xG chance",
  pressure_surge: "Pressure",
  momentum: "Momentum",
  pass_difficulty: "Pass difficulty",
  win_prob: "Win chance",
};

const state = {
  data: null,
  matchT: 0,
  playing: false,
  seed: 7,
  persona: "fan",
  language: "en",
  seen: new Set(),
  cardSignature: null,
};

const els = {
  seed: document.getElementById("seed"),
  load: document.getElementById("load"),
  favorite: document.getElementById("favorite"),
  inject: document.getElementById("inject"),
  play: document.getElementById("play"),
  prev: document.getElementById("prev"),
  next: document.getElementById("next"),
  scrub: document.getElementById("scrub"),
  status: document.getElementById("status"),
  meta: document.getElementById("match-meta"),
  homeName: document.getElementById("home-name"),
  awayName: document.getElementById("away-name"),
  homeScore: document.getElementById("home-score"),
  awayScore: document.getElementById("away-score"),
  clock: document.getElementById("clock"),
  minute: document.getElementById("minute-tag"),
  story: document.getElementById("story"),
  storyHeading: document.getElementById("story-heading"),
  cards: document.getElementById("cards"),
  action: document.getElementById("action"),
  flash: document.getElementById("flash"),
  ribbon: document.getElementById("ribbon"),
  readout: document.getElementById("ribbon-readout"),
  legend: document.getElementById("legend"),
  trace: document.getElementById("trace"),
  recovery: document.getElementById("recovery"),
};

function readQuery() {
  const query = new URLSearchParams(window.location.search);
  if (query.get("seed")) els.seed.value = query.get("seed");
  const persona = query.get("persona");
  if (persona === "fan" || persona === "analyst") state.persona = persona;
  const language = query.get("language");
  if (language === "en" || language === "es" || language === "fr") state.language = language;
  if (query.get("inject") === "1") els.inject.checked = true;
  state.pendingFavorite = query.get("favorite") || "";
  syncPressed();
}

function writeQuery() {
  const query = new URLSearchParams();
  query.set("seed", String(state.seed));
  query.set("persona", state.persona);
  query.set("language", state.language);
  if (els.favorite.value) query.set("favorite", els.favorite.value);
  if (els.inject.checked) query.set("inject", "1");
  const next = query.toString();
  window.history.replaceState(null, "", next ? "?" + next : window.location.pathname);
}

function syncPressed() {
  document.querySelectorAll("[data-persona]").forEach((button) => {
    button.setAttribute("aria-pressed", button.dataset.persona === state.persona ? "true" : "false");
  });
  document.querySelectorAll("[data-lang]").forEach((button) => {
    button.setAttribute("aria-pressed", button.dataset.lang === state.language ? "true" : "false");
  });
}

function setStatus(text, isError) {
  els.status.textContent = text || "";
  els.status.classList.toggle("error", Boolean(isError));
}

let ticket = 0;

async function load(resetClock) {
  const mine = ++ticket;
  const seed = Number(els.seed.value);
  if (!Number.isFinite(seed)) {
    setStatus("Enter a numeric seed.", true);
    return;
  }
  state.seed = seed;
  const favorite = state.pendingFavorite || els.favorite.value;
  const params = new URLSearchParams({
    seed: String(seed),
    persona: state.persona,
    language: state.language,
    inject: els.inject.checked ? "1" : "0",
  });
  if (favorite) params.set("favorite", favorite);
  setStatus("Loading seed " + seed + "…");
  let response;
  try {
    response = await fetch("/api/match?" + params.toString());
  } catch (err) {
    setStatus("The replay service did not respond.", true);
    return;
  }
  if (mine !== ticket) return;
  if (!response.ok) {
    setStatus("Could not load this seed.", true);
    return;
  }
  const data = await response.json();
  if (mine !== ticket) return;
  const previousSeed = state.data ? state.data.meta.seed : null;
  state.data = data;
  state.cardSignature = null;
  if (resetClock || previousSeed !== data.meta.seed) {
    state.matchT = 0;
    state.playing = false;
    state.seen = new Set();
  }
  els.scrub.max = String(data.duration_s);
  fillRoster(data);
  paintStory();
  paintRibbon();
  paintTrace();
  writeQuery();
  updatePlayButton();
  render();
  setStatus(data.meta.competition + " · seed " + data.meta.seed + " · " + data.events.length + " events");
}

function fillRoster(data) {
  const current = state.pendingFavorite || els.favorite.value;
  state.pendingFavorite = "";
  const select = els.favorite;
  select.replaceChildren();
  const none = document.createElement("option");
  none.value = "";
  none.textContent = "No favourite";
  select.appendChild(none);
  let team = null;
  let group = null;
  data.roster.forEach((player) => {
    if (player.team !== team) {
      team = player.team;
      group = document.createElement("optgroup");
      group.label = player.team;
      select.appendChild(group);
    }
    const option = document.createElement("option");
    option.value = player.name;
    option.textContent = player.shirt + "  " + player.name + "  " + player.position;
    group.appendChild(option);
  });
  const known = data.roster.some((player) => player.name === current);
  select.value = known ? current : "";
}

function paintStory() {
  const data = state.data;
  const who = data.persona === "analyst" ? "Full analyst recap" : "Full fan recap";
  els.storyHeading.textContent = who + " · " + data.language.toUpperCase();
  els.story.textContent = data.story;
  const meta = data.meta;
  els.meta.textContent = meta.competition + " · " + meta.venue + ", " + meta.city + " · " + meta.date;
  els.homeName.textContent = meta.home;
  els.awayName.textContent = meta.away;
}

function lastIndex(events, t) {
  let lo = 0;
  let hi = events.length - 1;
  let answer = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (events[mid].t <= t) {
      answer = mid;
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return answer;
}

function place(event, home) {
  const flip = event.team && event.team !== home;
  const axis = (value) => (value == null ? null : 100 - value);
  if (!flip) {
    return { x: event.x, y: event.y, endX: event.end_x, endY: event.end_y };
  }
  return { x: axis(event.x), y: axis(event.y), endX: axis(event.end_x), endY: axis(event.end_y) };
}

function pitchPoint(x, y) {
  return [x / 100 * PITCH_L, y / 100 * PITCH_W];
}

function teamColor(team, meta) {
  if (team === meta.home) return "#3ddec8";
  if (team === meta.away) return "#ffb020";
  return "#f4fff8";
}

function svg(name, attrs) {
  const node = document.createElementNS(SVG, name);
  Object.keys(attrs).forEach((key) => node.setAttribute(key, attrs[key]));
  return node;
}

function render() {
  const data = state.data;
  if (!data) return;
  const t = state.matchT;
  els.scrub.value = String(Math.round(t));
  const minute = Math.floor(t / 60);
  const second = Math.floor(t % 60);
  els.clock.textContent = String(minute).padStart(2, "0") + ":" + String(second).padStart(2, "0");
  els.minute.textContent = minute + "'";
  const index = lastIndex(data.events, t);
  paintPitch(data, index);
  paintScore(data, index);
  paintCards(data, t);
  paintPlayhead(t / 60);
  paintReadout(data, t / 60);
}

function paintScore(data, index) {
  let home = 0;
  let away = 0;
  for (let i = 0; i <= index; i += 1) {
    const event = data.events[i];
    if (event.type !== "goal") continue;
    if (event.team === data.meta.home) home += 1;
    else if (event.team === data.meta.away) away += 1;
  }
  els.homeScore.textContent = String(home);
  els.awayScore.textContent = String(away);
}

function paintPitch(data, index) {
  const action = els.action;
  action.replaceChildren();
  if (index < 0) {
    els.flash.hidden = true;
    return;
  }
  const start = Math.max(0, index - 28);
  const home = data.meta.home;
  const favorite = data.favorite;
  for (let i = start; i <= index; i += 1) {
    const event = data.events[i];
    const at = place(event, home);
    const fade = 0.2 + 0.8 * ((i - start) / Math.max(1, index - start));
    const color = teamColor(event.team, data.meta);
    const travel = event.type === "pass" || event.type === "carry" || event.type === "shot";
    if (travel && at.endX != null && at.endY != null) {
      const a = pitchPoint(at.x, at.y);
      const b = pitchPoint(at.endX, at.endY);
      action.appendChild(svg("line", {
        x1: a[0], y1: a[1], x2: b[0], y2: b[1],
        stroke: color, "stroke-width": event.player && event.player === favorite ? 0.7 : 0.35,
        "stroke-linecap": "round", opacity: fade,
      }));
    }
  }
  const event = data.events[index];
  const at = place(event, home);
  const useEnd = at.endX != null && (event.type === "shot" || event.outcome === "success" || event.outcome === "goal");
  const ball = pitchPoint(useEnd ? at.endX : at.x, useEnd ? at.endY : at.y);
  action.appendChild(svg("circle", {
    cx: ball[0], cy: ball[1], r: 1.15, fill: "#f7fff4", stroke: "#17200f", "stroke-width": 0.25,
  }));
  const label = eventLabel(event, data.persona);
  const text = svg("text", {
    x: ball[0] + 1.6,
    y: Math.max(3, ball[1] - 1.5),
    fill: "#f7fff4",
    "font-size": "2.3",
    "font-family": "Segoe UI, Helvetica Neue, Arial, sans-serif",
  });
  if (ball[0] > 78) text.setAttribute("text-anchor", "end");
  text.textContent = label;
  action.appendChild(text);
  const recentGoal = data.events.slice(Math.max(0, index - 8), index + 1).some((item) => {
    return item.type === "goal" && state.matchT - item.t <= 12;
  });
  els.flash.hidden = !recentGoal;
  els.flash.textContent = GOAL_WORD[data.language] || GOAL_WORD.en;
}

function eventLabel(event, persona) {
  const name = event.player || event.team || "Ball";
  if (persona === "analyst" && event.type === "shot" && event.xg != null) {
    return name + " · xG " + Number(event.xg).toFixed(2);
  }
  if (event.type === "goal") return name + " · goal";
  if (event.type === "shot") return name + " · " + (event.outcome || "shot").replaceAll("_", " ");
  if (event.type === "pass") return name;
  if (event.type === "carry") return name;
  if (event.type === "pressure") return name + " · press";
  if (event.type === "tackle") return name + " · tackle";
  return name;
}

function cardKey(card) {
  return card.type + "@" + card.t;
}

function paintCards(data, t) {
  const fired = data.overlays.filter((card) => card.t <= t);
  const windowed = fired.filter((card) => t - card.t <= 180);
  const shown = (windowed.length ? windowed : fired.slice(-1)).slice(-4).reverse();
  const signature = shown.map((card) => cardKey(card) + "\n" + card.text).join("|");
  if (signature === state.cardSignature) return;
  state.cardSignature = signature;
  const box = els.cards;
  box.replaceChildren();
  if (!shown.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "Cards appear on goals, high-xG chances, pressure, and win-chance swings.";
    box.appendChild(empty);
    return;
  }
  const nextSeen = new Set();
  shown.forEach((card) => {
    const key = cardKey(card);
    nextSeen.add(key);
    const article = document.createElement("article");
    article.className = "card " + card.type + (state.seen.has(key) ? "" : " pop");
    const kind = document.createElement("span");
    kind.className = "kind";
    const minute = Math.floor(card.t / 60);
    kind.textContent = (KIND[card.type] || card.type) + " · " + minute + "'";
    const text = document.createElement("p");
    text.textContent = card.text;
    article.appendChild(kind);
    article.appendChild(text);
    box.appendChild(article);
  });
  state.seen = nextSeen;
}

function probsAt(series, minute) {
  if (!series.length) return null;
  if (minute <= series[0].minute) return series[0];
  for (let i = 1; i < series.length; i += 1) {
    if (minute <= series[i].minute) {
      const left = series[i - 1];
      const right = series[i];
      const span = right.minute - left.minute || 1;
      const mix = (minute - left.minute) / span;
      return {
        p_home: left.p_home + (right.p_home - left.p_home) * mix,
        p_draw: left.p_draw + (right.p_draw - left.p_draw) * mix,
        p_away: left.p_away + (right.p_away - left.p_away) * mix,
      };
    }
  }
  return series[series.length - 1];
}

function xOf(minute) {
  return (Math.max(0, Math.min(90, minute)) / 90) * RIBBON.w;
}

function yOf(fraction) {
  return 6 + fraction * (RIBBON.h - 16);
}

function bandPath(series, top, bottom) {
  if (!series.length) return "";
  let path = "";
  series.forEach((row, index) => {
    path += (index === 0 ? "M" : "L") + xOf(row.minute).toFixed(2) + " " + yOf(top(row)).toFixed(2) + " ";
  });
  for (let index = series.length - 1; index >= 0; index -= 1) {
    path += "L" + xOf(series[index].minute).toFixed(2) + " " + yOf(bottom(series[index])).toFixed(2) + " ";
  }
  return path + "Z";
}

function paintRibbon() {
  const data = state.data;
  const series = data.winprob;
  const root = els.ribbon;
  root.replaceChildren();
  root.appendChild(svg("path", {
    d: bandPath(series, (row) => 0, (row) => row.p_away),
    fill: "#ffb020", opacity: "0.9",
  }));
  root.appendChild(svg("path", {
    d: bandPath(series, (row) => row.p_away, (row) => row.p_away + row.p_draw),
    fill: "#d5decc", opacity: "0.85",
  }));
  root.appendChild(svg("path", {
    d: bandPath(series, (row) => row.p_away + row.p_draw, () => 1),
    fill: "#3ddec8", opacity: "0.9",
  }));
  const line = series.map((row, index) => {
    return (index === 0 ? "M" : "L") + xOf(row.minute).toFixed(2) + " " + yOf(1 - row.p_home).toFixed(2);
  }).join(" ");
  root.appendChild(svg("path", {
    d: line, fill: "none", stroke: "#f7fff4", "stroke-width": "1.8",
  }));
  data.win_prob.forEach((card) => {
    const x = xOf(card.t / 60);
    const marker = svg("line", {
      x1: x, x2: x, y1: 4, y2: RIBBON.h - 8,
      stroke: "#17200f", "stroke-width": "1.2", "stroke-dasharray": "2 2",
    });
    const title = svg("title", {});
    title.textContent = card.text;
    marker.appendChild(title);
    root.appendChild(marker);
  });
  const head = svg("line", {
    id: "ribbon-head", x1: 0, x2: 0, y1: 2, y2: RIBBON.h - 4,
    stroke: "#e8ff47", "stroke-width": "2",
  });
  root.appendChild(head);
  els.legend.replaceChildren();
  [
    [data.meta.home, "#3ddec8"],
    ["Draw", "#d5decc"],
    [data.meta.away, "#ffb020"],
  ].forEach((entry) => {
    const item = document.createElement("li");
    const swatch = document.createElement("i");
    swatch.style.background = entry[1];
    item.appendChild(swatch);
    item.appendChild(document.createTextNode(entry[0]));
    els.legend.appendChild(item);
  });
}

function paintPlayhead(minute) {
  const head = document.getElementById("ribbon-head");
  if (!head) return;
  const x = xOf(minute);
  head.setAttribute("x1", x);
  head.setAttribute("x2", x);
}

function percent(value) {
  return Math.round(value * 100) + "%";
}

function paintReadout(data, minute) {
  const probs = probsAt(data.winprob, minute);
  if (!probs) {
    els.readout.textContent = "";
    return;
  }
  els.readout.textContent = data.meta.home + " " + percent(probs.p_home)
    + "  ·  Draw " + percent(probs.p_draw)
    + "  ·  " + data.meta.away + " " + percent(probs.p_away);
}

function paintTrace() {
  const data = state.data;
  els.trace.replaceChildren();
  data.trace.forEach((step) => {
    const item = document.createElement("li");
    const who = document.createElement("div");
    who.className = "who";
    const name = document.createElement("span");
    name.textContent = step.agent;
    const pill = document.createElement("span");
    pill.className = "pill " + step.status;
    pill.textContent = step.status === "template_fallback" ? "fallback" : step.status;
    who.appendChild(name);
    who.appendChild(pill);
    const from = document.createElement("div");
    from.className = "from";
    from.textContent = step.from ? "from " + step.from + " · " + Number(step.ms).toFixed(2) + " ms" : Number(step.ms).toFixed(2) + " ms";
    const detail = document.createElement("div");
    detail.className = "detail";
    detail.textContent = step.detail;
    item.appendChild(who);
    item.appendChild(from);
    item.appendChild(detail);
    if (step.issues && step.issues.length) {
      const list = document.createElement("ul");
      list.className = "issues";
      step.issues.forEach((issue) => {
        const row = document.createElement("li");
        row.textContent = issue;
        list.appendChild(row);
      });
      item.appendChild(list);
    }
    if (step.status === "injected" && data.injected_claim) {
      const claim = document.createElement("div");
      claim.className = "detail";
      claim.textContent = data.injected_claim;
      item.appendChild(claim);
    }
    els.trace.appendChild(item);
  });
  if (data.recovered) {
    els.recovery.hidden = false;
    els.recovery.textContent = "QA rejected the fabricated claim. Story restored the offline template, and QA accepted it.";
  } else {
    els.recovery.hidden = true;
    els.recovery.textContent = "";
  }
}

function updatePlayButton() {
  const data = state.data;
  const done = data && state.matchT >= data.duration_s - 0.05;
  if (state.playing) els.play.textContent = "Pause";
  else if (done) els.play.textContent = "Replay";
  else els.play.textContent = "Play";
}

function togglePlay() {
  if (!state.data) return;
  if (!state.playing && state.matchT >= state.data.duration_s - 0.05) state.matchT = 0;
  state.playing = !state.playing;
  lastFrame = 0;
  updatePlayButton();
  if (state.playing) requestAnimationFrame(tick);
  else render();
}

let lastFrame = 0;

function tick(now) {
  if (!state.playing || !state.data) return;
  if (!lastFrame) lastFrame = now;
  const delta = (now - lastFrame) / 1000;
  lastFrame = now;
  const speed = state.data.speed || 30;
  state.matchT = Math.min(state.data.duration_s, state.matchT + delta * speed);
  render();
  if (state.matchT >= state.data.duration_s) {
    state.playing = false;
    lastFrame = 0;
    updatePlayButton();
    return;
  }
  requestAnimationFrame(tick);
}

function jump(direction) {
  if (!state.data) return;
  const cards = state.data.overlays;
  if (direction > 0) {
    const next = cards.find((card) => card.t > state.matchT + 0.5);
    state.matchT = next ? next.t : state.data.duration_s;
  } else {
    let previous = 0;
    cards.forEach((card) => {
      if (card.t < state.matchT - 0.5) previous = card.t;
    });
    state.matchT = previous;
  }
  render();
}

document.querySelectorAll("[data-persona]").forEach((button) => {
  button.addEventListener("click", () => {
    state.persona = button.dataset.persona;
    syncPressed();
    load(false);
  });
});

document.querySelectorAll("[data-lang]").forEach((button) => {
  button.addEventListener("click", () => {
    state.language = button.dataset.lang;
    syncPressed();
    load(false);
  });
});

els.favorite.addEventListener("change", () => load(false));
els.inject.addEventListener("change", () => load(false));
els.load.addEventListener("click", () => load(true));
els.seed.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    load(true);
  }
});
els.play.addEventListener("click", togglePlay);
els.prev.addEventListener("click", () => jump(-1));
els.next.addEventListener("click", () => jump(1));
els.scrub.addEventListener("input", () => {
  state.playing = false;
  lastFrame = 0;
  state.matchT = Number(els.scrub.value);
  updatePlayButton();
  render();
});

document.addEventListener("keydown", (event) => {
  const tag = event.target && event.target.tagName;
  if (event.code === "Space" && tag !== "INPUT" && tag !== "SELECT" && tag !== "TEXTAREA") {
    event.preventDefault();
    togglePlay();
  }
});

readQuery();
load(true);
