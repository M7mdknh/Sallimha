// npm test (in infra/cloudflare/worker-tick)  (no network; fetch is replaced)
import assert from "node:assert/strict";
import test from "node:test";

import { tick } from "../src/index.js";

const env = { TICK_URL: "https://staging.example.test/internal/worker-tick", WORKER_TICK_SECRET: "s".repeat(40) };

function fakeFetch(status, body) {
  const calls = [];
  const fn = async (url, init) => {
    calls.push({ url, init });
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  };
  return { fn, calls };
}

test("posts to the tick address with the shared secret", async () => {
  const { fn, calls } = fakeFetch(200, { ok: true, failing: [] });
  assert.deepEqual(await tick(env, fn), { ok: true, failing: [] });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].url, env.TICK_URL);
  assert.equal(calls[0].init.method, "POST");
  assert.equal(calls[0].init.headers.Authorization, `Bearer ${env.WORKER_TICK_SECRET}`);
});

test("a refused or failed tick fails the cron run, so Cloudflare shows it", async () => {
  await assert.rejects(tick(env, fakeFetch(403, {}).fn), /HTTP 403/);
  await assert.rejects(tick(env, fakeFetch(503, {}).fn), /HTTP 503/);
});

test("failing worker steps are logged without failing the run", async () => {
  const warned = [];
  const original = console.warn;
  console.warn = (...args) => warned.push(args.join(" "));
  try {
    await tick(env, fakeFetch(200, { ok: false, failing: ["outbox"] }).fn);
  } finally {
    console.warn = original;
  }
  assert.match(warned.join("\n"), /outbox/);
});

test("refuses to run without both settings, or to send the secret over plain http", async () => {
  const { fn, calls } = fakeFetch(200, { ok: true, failing: [] });
  await assert.rejects(tick({ TICK_URL: env.TICK_URL }, fn), /WORKER_TICK_SECRET/);
  await assert.rejects(tick({ WORKER_TICK_SECRET: env.WORKER_TICK_SECRET }, fn), /TICK_URL/);
  await assert.rejects(tick({ ...env, TICK_URL: "http://staging.example.test/internal/worker-tick" }, fn), /https/);
  assert.equal(calls.length, 0);
});
