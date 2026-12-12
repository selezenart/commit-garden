// Port of src/commit_garden/model.py. Dates are ISO "YYYY-MM-DD" strings. Pure, never mutates inputs.
export const PLANTS = ["sprout", "cactus", "sunflower", "fern"];
export const DEFAULT_PLANT = "sprout";
export const MAX_SEEN = 500, MAX_DAYS = 400, MIN_HASH = 7;
export const WILT_PER_COMMIT = 0.5, WILT_PER_DAY = 0.25;

const HEX = /^[0-9a-f]+$/;

export function freshGarden() {
  return { plant: null, commits: 0, wilt: 0, lastDayEvaluated: null,
           dayCounts: {}, seenHashes: [], lastMessage: "", lastRepo: "" };
}

export function addDays(iso, n) {
  const [y, m, d] = iso.split("-").map(Number);
  const t = new Date(Date.UTC(y, m - 1, d + n));
  const p = (v, w) => String(v).padStart(w, "0");
  return `${p(t.getUTCFullYear(), 4)}-${p(t.getUTCMonth() + 1, 2)}-${p(t.getUTCDate(), 2)}`;
}

export function round6(x) { return Math.round(x * 1e6) / 1e6; }
export function stemHeight(commits) { return Math.min(5 + Math.floor((commits * 14) / 10), 30); }
export function leafCount(commits) { return Math.min(commits, 14); }
export function flowerCount(commits) { return Math.min(Math.floor(commits / 5), 5); }

export function healthWord(wilt) {
  if (wilt < 0.25) return "thriving";
  if (wilt < 0.5) return "a little thirsty";
  if (wilt < 0.75) return "droopy and sad";
  return "crispy. please commit.";
}

function validHash(h) { return h.length >= MIN_HASH && HEX.test(h.toLowerCase()); }

export function sameCommit(a, b) {
  a = a.toLowerCase(); b = b.toLowerCase();
  if (a.length < MIN_HASH || b.length < MIN_HASH) return false;
  return a.startsWith(b) || b.startsWith(a);
}

function seenIndex(h, seen) {
  for (let i = 0; i < seen.length; i++) if (sameCommit(h, seen[i])) return i;
  return -1;
}

export function isSeen(h, seen) { return seenIndex(h, seen) >= 0; }

export function applyCommit(g, c) {
  const h = c.hash.toLowerCase();
  if (!validHash(h)) return { garden: g, counted: false };
  const i = seenIndex(h, g.seenHashes);
  if (i >= 0) {
    if (h.length > g.seenHashes[i].length) {
      const seen = g.seenHashes.slice();
      seen[i] = h;
      return { garden: { ...g, seenHashes: seen }, counted: false };
    }
    return { garden: g, counted: false };
  }
  const seen = g.seenHashes.concat([h]).slice(-MAX_SEEN);
  let counts = { ...g.dayCounts };
  counts[c.day] = (counts[c.day] || 0) + 1;
  const keys = Object.keys(counts);
  if (keys.length > MAX_DAYS) {
    const kept = {};
    for (const k of keys.sort().slice(-MAX_DAYS)) kept[k] = counts[k];
    counts = kept;
  }
  return {
    garden: { ...g, commits: g.commits + 1, wilt: round6(Math.max(0, g.wilt - WILT_PER_COMMIT)),
              dayCounts: counts, seenHashes: seen, lastMessage: c.message, lastRepo: c.repo },
    counted: true,
  };
}

export function evaluateDays(g, today, wiltPerDay = WILT_PER_DAY) {
  const yesterday = addDays(today, -1);
  const last = g.lastDayEvaluated;
  if (last === null) return { ...g, lastDayEvaluated: yesterday };
  if (last >= yesterday) return g;
  let wilt = g.wilt;
  let d = addDays(last, 1);
  while (d <= yesterday) {
    if ((g.dayCounts[d] || 0) === 0) wilt = round6(Math.min(1, wilt + wiltPerDay));
    d = addDays(d, 1);
  }
  return { ...g, wilt, lastDayEvaluated: yesterday };
}

export function commitsToday(g, today) { return g.dayCounts[today] || 0; }

export function streak(g, today) {
  let d = commitsToday(g, today) > 0 ? today : addDays(today, -1);
  let n = 0;
  while ((g.dayCounts[d] || 0) > 0) { n++; d = addDays(d, -1); }
  return n;
}

export function replant(g, today) {
  return { ...g, commits: 0, wilt: 0, dayCounts: {}, lastMessage: "", lastRepo: "",
           lastDayEvaluated: addDays(today, -1) };
}

export function changePlant(g, plant, today) {
  if (!PLANTS.includes(plant)) return g;
  return { ...replant(g, today), plant };
}

export function plantView(g, lean = 0) {
  let plant = g.plant || DEFAULT_PLANT;
  if (!PLANTS.includes(plant)) plant = DEFAULT_PLANT;
  return { plant, commits: g.commits, wilt: g.wilt, lean };
}

export function tooltipText(g, today) {
  const n = commitsToday(g, today), d = streak(g, today);
  const lines = [
    `${n} commit${n === 1 ? "" : "s"} today · streak ${d} day${d === 1 ? "" : "s"}`,
    healthWord(g.wilt),
  ];
  if (g.lastMessage || g.lastRepo) {
    let msg = [...g.lastMessage];
    msg = msg.length > 60 ? msg.slice(0, 59).join("") + "…" : msg.join("");
    lines.push(`last: ${msg} (${g.lastRepo})`);
  }
  return lines.join("\n");
}
