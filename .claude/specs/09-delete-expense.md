# Spec: Delete Expense

## Overview

This feature lets a logged-in user permanently remove an expense they previously recorded. It replaces the `/expenses/<id>/delete` placeholder stub with a real route that verifies ownership, deletes the row, and redirects back to the profile page with a success flash. Step 7 added expenses and Step 8 let users edit them; this is the third and final write path (add / edit / delete), completing full CRUD over a user's own expenses. Deletion is destructive and irreversible, so the route is intentionally hardened: it accepts **POST only** (never GET) so a stray link, browser prefetch, or `<img>` tag can never silently destroy data, and it reuses the Step 8 ownership check so a user can never delete another user's expense.

## Depends on

- Step 01 — Database Setup (`expenses` table must exist)
- Step 03 — Login and Logout (session `user_id` required)
- Step 05 — Backend Routes for Profile Page (`get_recent_transactions` supplies the expense `id` the delete button posts)
- Step 07 — Add Expense (established the `expenses/` template folder and the add-expense flow)
- Step 08 — Edit Expense (`get_expense_by_id` ownership helper and the `.td-actions` column in `profile.html` are reused here)

## Routes

- `POST /expenses/<int:id>/delete` — verify ownership, delete the expense, redirect to profile — logged-in only, owner only

The existing stub is registered for GET (Flask's default). It must be changed to `methods=["POST"]`. After this change a plain browser navigation to `/expenses/<id>/delete` returns 405 Method Not Allowed, which is the intended behaviour — deletion happens only through the form button.

## Database changes

No schema changes. The `expenses` table already has everything needed.

One new helper function is required:

- `delete_expense(expense_id, user_id)` in `database/db.py` — `DELETE FROM expenses WHERE id = ? AND user_id = ?`. The `user_id` predicate is the enforcement point, not a duplicate of the route check: it guarantees that even if the route guard were bypassed, a non-owner's row cannot be deleted. Return `cursor.rowcount` so the caller can tell whether a row was actually removed.

`get_expense_by_id(expense_id, user_id)` from Step 8 is reused as-is for the ownership lookup — no change needed.

## Templates

- **Modify:** `templates/profile.html` — add a Delete control to the existing `.td-actions` cell in each transaction row, beside the Edit link. Because deletion must be a POST, the control is a small inline `<form method="post" action="{{ url_for('delete_expense', id=t.id) }}">` wrapping a `<button>` (a Lucide `trash-2` icon), not an `<a>` link. Include a `confirm()` guard via a tiny bit of vanilla JS (or the button's `onsubmit`) so an accidental click asks "Delete this expense?" before posting.

## Files to change

- `app.py` — replace the `delete_expense` stub with a real `POST`-only route; add the login guard, the ownership check via `get_expense_by_id` (→ `abort(404)` when missing or not owned), the delete call, and the success flash + redirect. Import `delete_expense` from `database.db`.
- `database/db.py` — add the `delete_expense()` helper.
- `templates/profile.html` — add the Delete form/button to the actions cell.
- `static/css/profile.css` — styles for the delete button so it visually matches the existing `.edit-link` (use existing CSS variables; add a subtle danger colour for hover only).

## Files to create

No new files.

## New dependencies

No new dependencies.

## Rules for implementation

- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (not applicable here, but never store plain text anywhere)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Redirect unauthenticated users to `/login`
- **Delete must be POST, never GET.** A GET-based delete is unsafe (prefetch, crawlers, CSRF via `<img>`). The route is registered with `methods=["POST"]` only; the profile template triggers it with a form button, not a link.
- **Ownership is enforced in the SQL, not just the route.** Both `get_expense_by_id` and `delete_expense` filter on `user_id` alongside `id`. A logged-in user posting another user's expense id must get a `404` via `abort(404)` — never a 403, never a redirect, since both would confirm the row exists.
- Requesting a non-existent id (`/expenses/99999/delete`) must also return `404`, indistinguishable from the not-owned case.
- On success, redirect to `url_for('profile')` with an `"Expense deleted."` success flash. Do not render a template directly from the POST handler — always redirect so a refresh does not re-post (PRG pattern).
- Do not add a separate confirmation *page*; a client-side `confirm()` dialog on the button is sufficient for this teaching step.
- Reuse the module-level helpers and patterns already in place — do not redefine `EXPENSE_CATEGORIES` or reimplement the ownership lookup.

## Definition of done

- [ ] POSTing to `/expenses/1/delete` while logged out redirects to `/login` and deletes nothing
- [ ] Each row of the profile transactions table shows a Delete button beside the Edit link
- [ ] Clicking Delete shows a browser confirm dialog; cancelling it deletes nothing
- [ ] Confirming the delete removes the expense, redirects to `/profile`, and shows an "Expense deleted." flash
- [ ] The deleted row is gone from the transactions table and the summary stats / category breakdown update accordingly after the redirect
- [ ] A GET request to `/expenses/<id>/delete` returns 405 Method Not Allowed (deletion is POST-only)
- [ ] POSTing to `/expenses/<id>/delete` for an expense belonging to a different user returns 404 and leaves that row in the database (verify by seeding a second user and using their expense id while logged in as the first)
- [ ] POSTing to `/expenses/99999/delete` for an id that does not exist returns 404
- [ ] Refreshing the profile page after a successful delete does not re-trigger the delete (no resubmission prompt), confirming the redirect happened
