"""AgriSathi's administrator control room - the workflows Django's own admin site can't offer.

This app deliberately owns almost no data. It reads the apps that already own each record
(accounts, marketplace, orders, assistant, disease_detection, reports, audit) and adds the
two things an administrator actually needs on top of them:

1. *decisions* - who approved or rejected what, with the reason and the expiry date, and
2. *remits* - which kind of administrator a person is, enforced on every endpoint.

Anything that looks like a stored copy of a platform counter is a mistake: totals, trends
and usage are computed live so the dashboard cannot drift away from the database.

Private farmer records are out of scope by design. No endpoint here returns a message body,
a conversation, an uploaded photo or an API key, and the AI screens report configuration
and failure counts only.
"""
