# Lessons — common

Rules the user confirmed. Written only through `dev-cli --ledger promote` / `retire`.

- [L-4a71b6] Never run Docker (containers, images, compose) or start a local server (application, database, broker) for testing on your own. Do it only after the user agrees, or on the test server the user names. Otherwise say what was not tested and ask.
  <!-- ledger: lesson id=L-4a71b6 status=active date=2026-12-28 by=devtam-02 -->
- [L-497a5a] Before changing any document or code while answering a user's message, ask the user once whether to make the change, saying what will change; one confirmation covers every change of that message, do not ask again per file or step
  <!-- ledger: lesson id=L-497a5a status=active date=2026-12-08 by="Nguyen Trong Tam" -->
