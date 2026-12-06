# Telegram license sample flow

Public owner fields in `site_owner.json` are explicitly fictional examples. The
footer and about page identify them as examples; they do not satisfy a real
operator's disclosure requirements. Only /privacy identifies the educational
purpose of the project; no bot response contains that wording.

The website collects no document fields. It links to Renta_Car_777_bot and passes
only allow-listed vehicle/duration choices in a Telegram start parameter.

The authenticated /telegram/webhook endpoint runs a separate license sample
wizard, without opening rental.sqlite3. It requires a distinct consent button
before showing the fixed samples: number 0000000000, dates 01.01.2020 and
01.01.2030, and category B. Arbitrary message text, contact cards and uploaded
file metadata are never retained or echoed. No file downloads are performed.

State consists of Telegram chat ID, fixed selection/fields, consent version and
phase, retained only in process memory. Sessions expire after 15 minutes and are
pruned on the next bot interaction. /delete and /cancel remove the session;
Telegram messages are separate. The existing read-only public cabinet continues
to show only synthetic fixtures; no live customer record is exposed there.

Existing APP_SECRET/TELEGRAM_BOT_TOKEN authenticate and deliver replies. Webhook
secret derivation is unchanged. No new credentials are created. Allowed Telegram
updates remain `message`; sample values use reply keyboards.

Before real intake: replace fictional operator fields with approved truthful
public details, finalize the consent/processing basis, and separately implement
and review actual collection/retention. This sample handler intentionally has no
flag that silently enables collection of real license numbers.
