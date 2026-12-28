// Training reminders sent to players' phones (web push).
//   GET  returns the public key the app subscribes with.
//   POST runs one sweep (pg_cron calls it every 15 minutes):
//     - the session plan, 4 hours before a session whose plan is shared;
//     - a check-in nudge, 1 hour after a session ends, to players who have not checked in.
// Each reminder goes once per session (plan_reminded_at, checkin_reminded_at), so a sweep can
// run any number of times. The sending keys are made here on first use and kept in
// public.push_keys, which only this function can read. Deployed without JWT checks: it returns
// nothing but the public key, and a sweep only sends reminders that are due.
import { createClient } from "jsr:@supabase/supabase-js@2";
import * as webpush from "jsr:@negrel/webpush@0.5.0";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
};
const CONTACT = "mailto:staff.rocksolidanalytics@gmail.com";
const HOUR = 3600e3;

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });

async function keys() {
  const r = await db.from("push_keys").select("public_key, keys").eq("id", 1).maybeSingle();
  if (r.error) throw new Error(r.error.message);
  if (r.data) return { pub: r.data.public_key as string, pair: await webpush.importVapidKeys(r.data.keys) };
  const pair = await webpush.generateVapidKeys({ extractable: true });
  const pub = await webpush.exportApplicationServerKey(pair);
  const ins = await db.from("push_keys").insert({ id: 1, public_key: pub, keys: await webpush.exportVapidKeys(pair) });
  if (ins.error) {
    // Another request made them first: use those.
    const again = await db.from("push_keys").select("public_key, keys").eq("id", 1).single();
    if (again.error) throw new Error(again.error.message);
    return { pub: again.data.public_key as string, pair: await webpush.importVapidKeys(again.data.keys) };
  }
  return { pub, pair };
}

const dublin = (iso: string, o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat("en-IE", Object.assign({ timeZone: "Europe/Dublin" }, o)).format(new Date(iso));

type Sub = { endpoint: string; user_id: string; p256dh: string; auth: string };

async function send(server: webpush.ApplicationServer, subs: Sub[], msg: Record<string, string>) {
  let sent = 0;
  const body = new TextEncoder().encode(JSON.stringify(msg));
  for (const s of subs) {
    try {
      await server.subscribe({ endpoint: s.endpoint, keys: { p256dh: s.p256dh, auth: s.auth } }).pushMessage(body.buffer, { ttl: 6 * 3600, urgency: webpush.Urgency.High });
      sent++;
    } catch (e) {
      const st = e instanceof webpush.PushMessageError ? e.response.status : 0;
      // The phone has dropped the subscription: forget it.
      if (st === 404 || st === 410) await db.from("push_subscriptions").delete().eq("endpoint", s.endpoint);
      else console.error("push failed", st || String(e));
    }
  }
  return sent;
}

async function sweep() {
  const { pair } = await keys();
  const server = await webpush.ApplicationServer.new({ contactInformation: CONTACT, vapidKeys: pair });
  const now = Date.now(), out = { plan: 0, checkin: 0, sessions: 0 };
  const r = await db.from("training_sessions").select("id, club_id, starts_at, minutes, focus, show_plan, plan, plan_reminded_at, checkin_reminded_at, clubs!inner(training)")
    .eq("cancelled", false).eq("clubs.training", true)
    .gte("starts_at", new Date(now - 18 * HOUR).toISOString()).lte("starts_at", new Date(now + 4 * HOUR).toISOString());
  if (r.error) throw new Error(r.error.message);
  for (const s of r.data || []) {
    const start = Date.parse(s.starts_at), end = start + (s.minutes || 80) * 60e3;
    const planDue = !s.plan_reminded_at && s.show_plan && start > now && start - now <= 4 * HOUR;
    const checkDue = !s.checkin_reminded_at && now >= end + HOUR && now < end + 12 * HOUR;
    if (!planDue && !checkDue) continue;
    out.sessions++;
    const subs = await db.from("push_subscriptions").select("endpoint, user_id, p256dh, auth").eq("club_id", s.club_id);
    if (subs.error) throw new Error(subs.error.message);
    const all = (subs.data || []) as Sub[];
    if (planDue) {
      const when = dublin(s.starts_at, { hour: "2-digit", minute: "2-digit", hour12: false });
      const today = dublin(s.starts_at, { dateStyle: "short" }) === dublin(new Date(now).toISOString(), { dateStyle: "short" });
      const blocks = Array.isArray(s.plan) ? s.plan.length : 0;
      out.plan += await send(server, all, {
        title: (today ? "Training tonight \u00b7 " : "Training " + dublin(s.starts_at, { weekday: "long" }) + " \u00b7 ") + when,
        body: (s.focus ? "Focus: " + s.focus + ". " : "") + (blocks ? "The session plan is up. Tap to see it." : "Tap to see the details."),
        tag: "plan-" + s.id,
      });
      await db.from("training_sessions").update({ plan_reminded_at: new Date().toISOString() }).eq("id", s.id);
    }
    if (checkDue) {
      const done = await db.from("training_checkins").select("user_id").eq("session_id", s.id);
      if (done.error) throw new Error(done.error.message);
      const ck = new Set((done.data || []).map((x: { user_id: string }) => x.user_id));
      out.checkin += await send(server, all.filter((x) => !ck.has(x.user_id)), {
        title: "How did training go?",
        body: "Tap to check in for " + dublin(s.starts_at, { weekday: "long" }) + "'s session. It takes ten seconds.",
        tag: "checkin-" + s.id,
      });
      await db.from("training_sessions").update({ checkin_reminded_at: new Date().toISOString() }).eq("id", s.id);
    }
  }
  return out;
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status, headers: Object.assign({ "Content-Type": "application/json" }, CORS) });
  try {
    if (req.method === "GET") return json({ publicKey: (await keys()).pub });
    if (req.method === "POST") return json(await sweep());
    return json({ error: "GET or POST" }, 405);
  } catch (e) {
    console.error(String(e));
    return json({ error: "Reminders could not run" }, 500);
  }
});
