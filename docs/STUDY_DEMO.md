# Read-only study deployment

`STUDY_DEMO=true` is the default, including deployments where the variable is absent.
It selects a separate Flask application before any database, secret validation,
session or Telegram setup. The old `DEMO_MODE=true` flag only marked the legacy
rental workflow as educational; it did not prevent real submissions.

The study application uses fixed synthetic client profiles and read-only example
bookings. Browser forms contain selects only and show local results without fetch,
storage or server submissions. CSP also disables connections and form actions.
All POST/PUT/PATCH/DELETE requests are rejected before parsing the request body.
Legacy application links lead to the synthetic form; customer reports and contracts
are unavailable. No sessions or registration are used by the study app.

Existing `data/rental.sqlite3` and backups are neither opened nor deleted by this
mode. Their retention/deletion is a separate task requiring the owner's decision.
The app does not claim that infrastructure logs, Cloudflare or hosting providers
collect no technical data. That assessment is separate from this implementation.

The previous rental workflow is retained for explicit development tests using
`STUDY_DEMO=False`; it must not be re-enabled publicly without a separate review.
The Telegram polling launcher refuses to run in study mode. The former webhook
route is disabled, so an existing Telegram subscription should be disconnected
separately if all bot delivery is to stop.
