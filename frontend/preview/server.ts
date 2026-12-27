/** Answers the app's own API calls from results recorded in the demonstration workspace. Nothing can be saved. */
type Json = any;
const cache: Record<string, Promise<any>> = {};
// Checked again on every visit, so an updated preview never shows old results.
const file = (name: string) => (cache[name] ??= fetch(`./data/${name}.json`, { cache: "no-cache" }).then((r) => { if (!r.ok) throw new Error(name); return r.json(); }).catch((e) => { delete cache[name]; throw e; }));
const reply = (status: number, body?: Json) => new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const refuse = (detail: string) => reply(409, { detail });
let memory: string | null = null;
const role = { get: () => { try { return sessionStorage.getItem("more360-role") ?? memory; } catch { return memory; } }, set: (r: string | null) => { memory = r; try { if (r) sessionStorage.setItem("more360-role", r); else sessionStorage.removeItem("more360-role"); } catch { /* private window */ } } };
const READ_ONLY = "This preview can't save changes. The installed app can.";

async function recorded(who: string, key: string): Promise<[number, Json] | null> {
  const index = await file("index"), hash = index.roles[who]?.[key];
  return hash ? (await file(index.files[hash]))[hash] : null;
}
const sorted = (v: any): any => Array.isArray(v) ? v.map(sorted) : v && typeof v === "object" ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sorted(v[k])])) : v;
/** Finds the recorded calculation with exactly these inputs, whatever their order or number format. */
async function calculated(who: string, kind: string, input: Json) {
  const wanted = JSON.stringify(sorted(input)), keys = Object.keys((await file("index")).roles[who] ?? {});
  const key = keys.find((k) => k.startsWith(kind) && JSON.stringify(sorted(JSON.parse(k.slice(kind.length)))) === wanted);
  return key ? recorded(who, key) : null;
}

/** The ranking with other weights, by the same formula as the server: each score from 1 to 5 becomes 0 to 100% of its weight. */
function rerank(d: Json, raw: string) {
  const w: Record<string, number> = Object.fromEntries(raw.split(",").map((x) => { const [k, v] = x.split(":"); return [k, Number(v)]; }));
  const classify = (s: number) => (s >= d.thresholds.prioritize ? "Prioritize" : s >= d.thresholds.proceed ? "Proceed with Conditions" : s >= d.thresholds.reassess ? "Reassess" : "Defer");
  const projects: Json[] = d.projects.map((p: Json) => {
    const breakdown = p.breakdown.map((b: Json) => ({ ...b, weight: w[b.key], points: (w[b.key] * (b.score - 1)) / 4 * 100, max_points: w[b.key] * 100 }));
    const score = breakdown.reduce((s: number, b: Json) => s + b.points, 0), calculated = classify(score);
    return { ...p, breakdown, score, calculated, recommendation: p.override || calculated, old: p.rank };
  }).sort((a: Json, b: Json) => (Math.abs(b.score - a.score) > 1e-9 ? b.score - a.score : a.old - b.old)).map((p: Json, i: number) => ({ ...p, rank: i + 1, rank_change: p.old - i - 1 }));
  const criteria = d.criteria.map((c: Json) => ({ ...c, weight: w[c.key] }));
  return { ...d, projects, criteria, preview: criteria.some((c: Json) => Math.abs(c.weight - c.saved_weight) > 1e-9) };
}

function pickTasks(all: Json, q: URLSearchParams) {
  const s = q.get("status"), text = (q.get("search") ?? "").toLowerCase();
  const items = all.items.filter((t: Json) => (!s || (s === "open" ? t.status !== "Done" : t.status === s)) && ["project_id", "department_id", "assignee_id"].every((k) => !q.get(k) || String(t[k]) === q.get(k)) && (q.get("overdue") !== "true" || t.overdue) && (!text || t.title.toLowerCase().includes(text)));
  return { ...all, items, total: items.length };
}

async function answer(method: string, path: string, q: URLSearchParams, body: Json): Promise<Response> {
  if (path === "/auth/options") { const r = await recorded("executive", path); return reply(200, r![1]); }
  if (path === "/auth/login") {
    const options = (await recorded("executive", "/auth/options"))![1], who = String(body.email).split("@")[0];
    if (!options.demo_accounts.some((a: Json) => a.email === body.email)) return reply(401, { detail: "Choose one of the demonstration accounts below." });
    role.set(who); return reply(200, {});
  }
  const who = role.get();
  if (path === "/auth/logout") { role.set(null); return reply(204); }
  if (!who) return reply(401, { detail: "Sign in to continue." });
  if (method === "POST") {
    if (path === "/notifications/read") return reply(204);
    if (path === "/assistant/ask") { const r = await recorded(who, `ask|${String(body.question).trim().toLowerCase()}`); return r ? reply(...r) : refuse("The preview has saved answers for the listed questions only. The installed app answers others."); }
    if (path === "/scenarios/simulate") { const r = await calculated(who, "sim|", body.assumptions); return r ? reply(...r) : refuse("The preview holds results for the saved scenarios only. The installed app calculates new ones."); }
    if (path === "/prioritization/optimize") {
      const r = await calculated(who, "opt|", body);
      return r ? reply(...r) : refuse("The preview holds saved results for one changed limit at a time. Reload this page to start again, or use the installed app for any combination.");
    }
  }
  if (method !== "GET") return refuse(READ_ONLY);
  if (q.has("format")) return refuse("File downloads work in the installed app, not in this preview.");
  if (path === "/tasks") { const all = await recorded(who, "/tasks?limit=1000"); if (all?.[0] !== 200) return reply(...all!); return reply(200, pickTasks(all[1], q)); }
  if (path === "/prioritization" && q.get("weights")) return reply(200, rerank((await recorded(who, path))![1], q.get("weights")!));
  if (path === "/prioritization/compare") {
    const ids = [...new Set(q.getAll("ids"))], base = (await recorded(who, "_cmp1"))![1], all = (await recorded(who, "_cmpProjects"))![1] as Json[], pairs = (await recorded("executive", "_pairs"))![1];
    const projects = ids.map((i) => all.find((p) => String(p.project_id) === i)).filter(Boolean).sort((a, b) => b.score - a.score);
    const out: Json[] = []; projects.forEach((a, i) => projects.slice(i + 1).forEach((b) => out.push(pairs[[String(a.project_id), String(b.project_id)].sort().join("-")]))); 
    return reply(200, { ...base, projects, pairs: out.filter(Boolean) });
  }
  if (path === "/audit") { const r = await recorded(who, "/audit?limit=1000"); if (r?.[0] !== 200) return reply(...r!); const text = (q.get("search") ?? "").toLowerCase(), items = r[1].items.filter((x: Json) => !text || x.summary.toLowerCase().includes(text)), at = Number(q.get("offset") ?? 0); return reply(200, { ...r[1], total: items.length, items: items.slice(at, at + Number(q.get("limit") ?? 50)) }); }
  if (path.startsWith("/records/")) {
    const r = await recorded(who, `${path}?limit=500`); if (!r) return reply(404, { detail: "Not part of the preview." }); if (r[0] !== 200) return reply(...r);
    const text = (q.get("search") ?? "").toLowerCase(), wanted = [...q].filter(([k]) => !["search", "limit", "offset"].includes(k));
    const items = r[1].items.filter((x: Json) => wanted.every(([k, v]) => !(k in x) || String(x[k]) === v) && (!text || Object.values(x).some((v) => typeof v === "string" && v.toLowerCase().includes(text))));
    return reply(200, { ...r[1], items, total: wanted.length || text ? items.length : r[1].total });
  }
  const s = q.toString(), exact = await recorded(who, s ? `${path}?${s}` : path);
  if (exact) return reply(...exact);
  if (path.startsWith("/lookups/") || path.startsWith("/views/")) { const all = await recorded(who, path); return all ? reply(...all) : reply(200, []); }
  return refuse("The preview holds one filter at a time and no custom dates. Clear a filter to continue, or use the installed app.");
}

const real = window.fetch.bind(window);
window.fetch = async (input, init) => {
  const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
  if (!url.startsWith("/api/")) return real(input, init);
  const [path, search] = url.slice(4).split("?");
  let body: Json = null; try { body = typeof init?.body === "string" ? JSON.parse(init.body) : null; } catch { /* not JSON */ }
  return answer((init?.method ?? "GET").toUpperCase(), path, new URLSearchParams(search), body);
};
