# Webhooks and n8n

Off by default. When on, new automation notices from the **organization workspace** are sent to one address. Demonstration notices and finance notices are never sent.

**Not tried with a live n8n.**

## Turn on

| Variable | Value |
|---|---|
| `WEBHOOK_URL` | HTTPS address of the receiver |
| `WEBHOOK_SECRET` | Long random text, known to both sides |

Then restart the API. Settings, Integrations shows Outgoing webhook as On.

## Request

`POST` with `Content-Type: application/json` and `X-MORE360-Signature: sha256=<hex>`.

```json
{
  "source": "more360",
  "sent_at": "2026-01-05T08:00:00+00:00",
  "events": [
    {"rule": "overdue_tasks", "severity": "warning", "title": "Overdue: Send venue contract", "link": "/tasks?open=412"}
  ]
}
```

| Rule | Meaning |
|---|---|
| `upcoming_deadlines` | Task due soon |
| `overdue_tasks` | Task overdue |
| `inactive_projects` | No update |
| `overallocation` | Person over available hours |
| `missing_reports` | No recent weekly briefing |
| `recurring_items` | Administrative item due |
| `weekly_summary` | Weekly summary is ready |

`link` is a path. Add your web address in front.

## Check the signature

The signature is HMAC-SHA256 of the exact body with the shared secret. Compare before parsing, and refuse old `sent_at` values.

```python
expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
ok = hmac.compare_digest(expected, request.headers["X-MORE360-Signature"])
```

## In n8n

1. Add a **Webhook** node: method POST, raw body on. Use its production address as `WEBHOOK_URL`.
2. Add a **Crypto** node: HMAC, SHA256, hex, over the raw body with the shared secret.
3. Add an **IF** node: continue only when `sha256=` plus the result equals the header.
4. Split `events` and route by `rule` to email or chat.

Titles contain names of people and projects. Send them only to channels where that is acceptable. A failed delivery is logged and not sent again. The in-app notice is always kept.
