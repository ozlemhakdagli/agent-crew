# Threat model

**What is worth protecting:** conversations, documents and tasks, the key in `.env`, the model server's time.

**Who is trusted:** the person at the computer and the model server they set.

**What is not trusted:** other websites open in the same browser, uploaded files, paper abstracts from the web and everything the model writes.

| Threat | What the app does | Where | Test |
| :--- | :--- | :--- | :--- |
| Another website calls the API through the user's browser (CSRF) | Refuses requests that the browser marks as cross-site or same-site, or whose `Origin` is not this app | `security.py` | `test_security.py` |
| A website points its own name at 127.0.0.1 (DNS rebinding) | Accepts only known host names | `security.py` | `test_security.py` |
| Script hidden in a name, message or answer (XSS) | The page builds elements and never inserts HTML; a strict Content Security Policy with no inline code | `static/common.js`, `security.py` | `test_security.py` |
| Very large or endless bodies | The size is counted while the body arrives | `security.py` | `test_security.py` |
| Instructions hidden in a document or abstract (prompt injection) | No agent can act by itself: every draft, task and decision waits for the user's yes, and shows its warnings, its sources and where it comes from; code checks numbers and sources | `approvals.py`, `desk.py`, `checks.py` | `test_approvals.py`, `test_app.py`, `test_checks.py` |
| Broken or oversized documents | Limits on bytes, pages and pieces; every failure in the reader becomes a plain message | `library.py` | `test_security.py`, `test_app.py` |
| Endless loops between agents, or an answer that never ends | Limits on model calls for each run, one return to the author at most, and a limit on the length of an answer | `llm.py`, `chat.py` | `test_app.py`, `test_model_limits.py` |
| Keys leak into logs or errors | Keys are hidden in `repr`; wrong input is not echoed | `settings.py`, `web.py` | `test_security.py` |
| Deleted text stays behind in the history or the database file | Deleting an item also deletes its runs; SQLite overwrites deleted text; all data can be deleted by group. Answers that quote a deleted document stay until their chat, meeting or task is deleted | `store.py`, `services.py`, `wipe.py` | `test_wipe.py` |
| A weak or changed dependency | `pip-audit` and CodeQL in CI; actions pinned to a commit; weekly update requests | `.github/` | CI |

## What it does not do

- Prompt injection is not solved. A document can still change the wording of a draft; it cannot approve it. [Design Patterns for Securing LLM Agents against Prompt Injections](https://arxiv.org/abs/2506.08837) describes designs with a provable resistance.
- Questions to the researcher go to OpenAlex as search words. Give it no confidential question. In a meeting the coordinator writes that question after reading passages from your documents, so document details can end up in the search words.
- The data folder is not encrypted, and there are no accounts. The app is not made for the open internet.
