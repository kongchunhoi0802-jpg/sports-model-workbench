// 賽事模型工作台 API（由 FastAPI 搬過嚟）：帳戶、注單、AI 分析要求、走地狀態
import { createClient } from "npm:@supabase/supabase-js@2";

const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET,POST,PATCH,DELETE,OPTIONS",
  "Access-Control-Allow-Headers": "content-type,x-visitor-id,x-live-secret,authorization,apikey",
};
const J = (o: unknown, s = 200) => new Response(JSON.stringify(o), { status: s, headers: { ...CORS, "Content-Type": "application/json" } });
const COLS = "id,date,sport,match,pick,stake,odds,status,kind,legs,prob";

async function purge() {
  const { data } = await sb.from("users").select("name").not("expires", "is", null).lt("expires", Date.now() / 1000);
  for (const u of data || []) {
    const o = "u:" + u.name;
    await sb.from("bets").delete().eq("visitor", o);
    await sb.from("links").delete().eq("owner", o);
    await sb.from("users").delete().eq("name", u.name);
  }
}
async function V(v: string | null) {
  await purge();
  v = v || "anon";
  const { data } = await sb.from("links").select("owner").eq("visitor", v).maybeSingle();
  return data ? data.owner : v;
}
async function hash(pw: string, salt: string) {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(pw), "PBKDF2", false, ["deriveBits"]);
  const salt_b = new Uint8Array(salt.match(/../g)!.map((h) => parseInt(h, 16)));
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: salt_b, iterations: 200000 }, k, 256);
  return [...new Uint8Array(bits)].map((b) => b.toString(16).padStart(2, "0")).join("");
}
const eq = (a: string, b: string) => a.length === b.length && [...a].reduce((x, c, i) => x | (c.charCodeAt(0) ^ b.charCodeAt(i)), 0) === 0;
async function cfg(k: string) { const { data } = await sb.from("cfg").select("v").eq("k", k).maybeSingle(); return data?.v || ""; }

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  const url = new URL(req.url);
  const p = url.pathname.replace(/^.*?\/api(?=\/)/, "").replace(/^\/api(?=\/)/, ""); // /functions/v1/api/api/bets → /bets
  const vid = req.headers.get("x-visitor-id");
  const body = req.method === "GET" || req.method === "DELETE" ? null : await req.json().catch(() => null);
  try {
    if (p === "/live_value" && req.method === "GET") {
      const { data } = await sb.from("live_state").select("j,upd").eq("id", 1).maybeSingle();
      if (!data) return J({ ok: false, err: "走地後台未有數據", now: [], matches: [] });
      const j = data.j as Record<string, unknown>;
      const age = Date.now() / 1000 - Number(j.loop || 0);
      if (age > 1500) { j.ok = false; j.err = `走地後台停咗（${Math.round(age / 60)} 分鐘冇更新）`; j.now = []; }
      return J(j);
    }
    if (p === "/live_push" && req.method === "POST") {
      if (!eq(req.headers.get("x-live-secret") || "", await cfg("live_secret"))) return J({ ok: false }, 403);
      await sb.from("live_state").upsert({ id: 1, j: body, upd: new Date().toISOString() });
      return J({ ok: true });
    }
    if (p === "/bets" && req.method === "GET") {
      const { data } = await sb.from("bets").select(COLS).eq("visitor", await V(vid)).order("id");
      return J(data || []);
    }
    if (p === "/bets" && req.method === "POST") {
      const b = body || {};
      const { data, error } = await sb.from("bets").insert({ visitor: await V(vid), date: b.date, sport: b.sport ?? "足球", match: b.match ?? "", pick: b.pick ?? "", stake: b.stake, odds: b.odds, status: b.status ?? "待定", kind: b.kind ?? "single", legs: b.legs ?? "", prob: b.prob ?? null }).select("id").single();
      if (error) return J({ err: error.message }, 400);
      return J({ id: data.id }, 201);
    }
    if (p === "/bets/bulk" && req.method === "POST") {
      const v = await V(vid);
      const rows = (body || []).map((b: Record<string, unknown>) => ({ visitor: v, date: b.date, sport: b.sport ?? "足球", match: b.match ?? "", pick: b.pick ?? "", stake: b.stake, odds: b.odds, status: b.status ?? "待定", kind: b.kind ?? "single", legs: b.legs ?? "", prob: b.prob ?? null }));
      if (rows.length) await sb.from("bets").insert(rows);
      return J({ added: rows.length });
    }
    let m = p.match(/^\/bets\/(\d+)$/);
    if (m && req.method === "PATCH") {
      const f: Record<string, unknown> = {};
      for (const k of ["status", "legs", "odds", "stake"]) if (body && body[k] != null) f[k] = body[k];
      if (Object.keys(f).length) await sb.from("bets").update(f).eq("id", +m[1]).eq("visitor", await V(vid));
      return J({ ok: true });
    }
    if (m && req.method === "DELETE") {
      await sb.from("bets").delete().eq("id", +m[1]).eq("visitor", await V(vid));
      return J({ ok: true });
    }
    if (p === "/me") {
      const v = await V(vid);
      const { count } = await sb.from("bets").select("id", { count: "exact", head: true }).eq("visitor", v);
      let ex = null;
      if (v.startsWith("u:")) { const { data } = await sb.from("users").select("expires").eq("name", v.slice(2)).maybeSingle(); ex = data?.expires || null; }
      return J({ code: v, n: count || 0, user: v.startsWith("u:") ? v.slice(2) : null, expires: ex });
    }
    if (p === "/login" && req.method === "POST") {
      const n = String(body?.name || "").trim(), pw = String(body?.pw || ""), k = n.toLowerCase();
      if (!vid) return J({ ok: false, err: "連線有問題，請重新整理再試。" });
      const since = Date.now() / 1000 - 900;
      const { count } = await sb.from("login_fail").select("ts", { count: "exact", head: true }).eq("name", k).gt("ts", since);
      if ((count || 0) >= 5) return J({ ok: false, err: "錯咗太多次，請 15 分鐘後再試。" });
      await purge();
      const { data: r } = await sb.from("users").select("name,salt,hash,trial_h,expires").ilike("name", n.replace(/[%_\\]/g, "\\$&")).maybeSingle();
      if (!r || !eq(await hash(pw, r.salt), r.hash)) {
        await sb.from("login_fail").insert({ name: k, ts: Date.now() / 1000 });
        return J({ ok: false, err: "帳戶名或者密碼唔啱（限時體驗帳戶到期後會自動刪除）。" });
      }
      if (r.trial_h && !r.expires) await sb.from("users").update({ expires: Date.now() / 1000 + r.trial_h * 3600 }).eq("name", r.name);
      await sb.from("login_fail").delete().eq("name", k);
      const { data: moved } = await sb.rpc("attach_visitor", { me_: vid, owner_: "u:" + r.name });
      return J({ ok: true, user: r.name, moved: moved || 0 });
    }
    if (p === "/register" && req.method === "POST") return J({ ok: false, err: "已關閉自行註冊，請向網站主人索取帳戶。" });
    if (p === "/logout" && req.method === "POST") {
      if (vid) await sb.from("links").delete().eq("visitor", vid);
      return J({ ok: true });
    }
    if (p === "/claim" && req.method === "POST") {
      const me_ = vid || "anon", cur_ = await V(me_), code = String(body?.code || "").trim();
      if (code.length < 8 || code === "anon" || me_ === "anon") return J({ moved: 0, linked: false });
      const tgt = await V(code);
      if (tgt === cur_) return J({ moved: 0, linked: true, same: true });
      const { count } = await sb.from("bets").select("id", { count: "exact", head: true }).eq("visitor", tgt);
      const { data: lk } = await sb.from("links").select("visitor").eq("owner", tgt).limit(1);
      if (!count && !(lk && lk.length)) return J({ moved: 0, linked: false });
      const { data: moved } = await sb.rpc("attach_visitor", { me_: me_, owner_: tgt });
      return J({ moved: moved || 0, linked: true, n: (count || 0) + (moved || 0) });
    }
    if (p === "/ai_req" && req.method === "GET") { // 已要求嘅場次：重新載入之後都仲顯示「AI 分析中」
      if (!(await V(vid)).startsWith("u:")) return J({ list: [] });
      const y = new Date(Date.now() - 16 * 3600e3).toISOString().slice(0, 10);
      const { data } = await sb.from("ai_req").select("k,t").gte("d", y);
      return J({ list: data || [] });
    }
    if (p === "/ai_req" && req.method === "POST") {
      const v = await V(vid);
      if (!v.startsWith("u:")) return J({ ok: false, msg: "請先登入" });
      const d = new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10), k = String(body?.k || "");
      const { data: ex } = await sb.from("ai_req").select("k").eq("d", d);
      const { data: dup } = await sb.from("ai_req").select("k").eq("k", k).limit(1);
      if ((dup || []).length) return J({ ok: true, msg: "已經要求咗" });
      if ((ex || []).length >= 10) return J({ ok: false, msg: "今日已經要求咗 10 場，聽日再試" });
      try {
        const r = await fetch("https://ntfy.sh/" + (await cfg("ai_topic")), { method: "POST", body: JSON.stringify({ k }) });
        if (!r.ok) throw 0;
      } catch { return J({ ok: false, msg: "傳送失敗，遲啲再試" }); }
      const { error } = await sb.from("ai_req").insert({ d, k });
      if (error) console.error("ai_req insert", error.message);
      return J({ ok: true, msg: "已收到" });
    }
    return J({ err: "not found", p }, 404);
  } catch (e) {
    return J({ err: String(e).slice(0, 200) }, 500);
  }
});
