"""Security and administrative activity log.

AgriSathi keeps per-feature trails already (order events, report runs, claim events). This
app answers the different question an administrator asks: *who touched something they
should not have, when, and did it succeed*.

Two things are recorded, and only two:

1. metadata about a privileged write - captured by `audit.middleware` so no feature app has
   to remember to log anything, and
2. the meaningful state changes an administrator makes in the API (role grant, role revoke,
   workspace switch, account status), which carry a short, redacted `detail`.

Nothing here ever stores a request body, a credential, an API key, a farmer's message text or
a plain IP address. Where an origin is useful for spotting a burst of attempts, only a
truncated hash of it is kept.
"""
