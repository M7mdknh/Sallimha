-- Why customer WhatsApp messages are not arriving: read-only, no phone numbers or message text.
-- Paste into the Neon console → SQL Editor for the production database and run. It changes nothing.

-- 1. The last 40 messages the app queued: did it send them, and what did WhatsApp answer?
SELECT id, created_at, kind, template, language, status, attempts, sent_via, failure_class, last_error, sent_at
FROM messaging_messageoutbox
ORDER BY id DESC
LIMIT 40;

-- 2. Delivery reports from WhatsApp that carry an error (the reason a "sent" message never reached the phone).
SELECT e.received_at, o.kind, o.template, e.status,
       e.errors -> 0 ->> 'code'  AS error_code,
       e.errors -> 0 ->> 'title' AS error_title
FROM messaging_messagestatusevent e
LEFT JOIN messaging_messageoutbox o ON o.id = e.outbox_id
WHERE e.errors <> '[]'::jsonb
ORDER BY e.received_at DESC
LIMIT 30;

-- 3. Per day: how many messages ended in each state.
SELECT date_trunc('day', created_at)::date AS day, status, count(*)
FROM messaging_messageoutbox
WHERE created_at > now() - interval '14 days'
GROUP BY 1, 2
ORDER BY 1 DESC, 2;

-- 4. The worker passes: "request" runs after staff actions; "cron" is the per-minute tick.
SELECT worker_id, beat_at, failing_steps FROM core_workerheartbeat ORDER BY beat_at DESC;
