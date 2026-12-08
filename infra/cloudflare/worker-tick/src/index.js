// Sallimhum worker tick (ADR-0017). A Cloudflare Cron Trigger runs this every minute; it asks the app on Vercel to run
// one worker pass (offer deadlines, alerts, retries). Settings, set in Cloudflare and never in this file:
//   TICK_URL            https://<staging address>/internal/worker-tick   (a variable)
//   WORKER_TICK_SECRET  the same value as the app's WORKER_TICK_SECRET    (a secret)

export default {
  async scheduled(_controller, env, ctx) {
    ctx.waitUntil(tick(env));
  },
};

export async function tick(env, fetchImpl = fetch) {
  if (!env.TICK_URL) throw new Error("TICK_URL is not set");
  if (!env.WORKER_TICK_SECRET) throw new Error("WORKER_TICK_SECRET is not set");
  if (!env.TICK_URL.startsWith("https://")) throw new Error("TICK_URL must start with https:// (it carries the secret)");
  const response = await fetchImpl(env.TICK_URL, {
    method: "POST",
    headers: { Authorization: `Bearer ${env.WORKER_TICK_SECRET}` },
  });
  // A thrown error marks this cron run as failed in the Cloudflare dashboard.
  if (!response.ok) throw new Error(`tick failed: HTTP ${response.status}`);
  const body = await response.json();
  if (!body.ok) console.warn(`worker steps failing: ${body.failing.join(", ")}`);
  return body;
}
