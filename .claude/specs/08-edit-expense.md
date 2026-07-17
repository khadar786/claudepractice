# Spec: Edit Expense

## Overview

This feature lets a logged-in user change an expense they previously recorded. It replaces the `/expenses/<id>/edit` placeholder stub with a real GET/POST route: GET renders a form pre-filled with the expense's current values, POST re-validates the input and updates the row, then redirects to the profile page with a success flash. Step 7 gave users a way to create expenses but no way to correct a typo in one; this closes that gap and is the second of the three write paths (add / edit / delete). It also introduces the ownership check that Step 9's delete route will reuse — a user must never be able to read or modify another user's expense.

## Depends on

- Step 01 — Database Setup (`expenses` table must exist)
- Step 03 — Login and Logout (session `user_id` required)
- Step 05 — Backend Routes for Profile Page (`get_recent_transactions` is the query the edit link is added to)
- Step 07 — Add Expense (`EXPENSE_CATEGORIES`, validation rules, and `templates/expenses/add.html` are reused here)

## Routes

- `GET /expenses/<int:id>/edit` — render the edit form pre-filled with the expense's current values — logged-in only, owner only
- `POST /expenses/<int:id>/edit` — validate and update the expense, redirect to profile — logged-in only, owner only

## Database changes

No schema changes. The `expenses` table already has every column this feature touches: `id`, `user_id`, `amount`, `category`, `date`, `description`, `created_at`.

Two new helper functions are required:

- `get_expense_by_id(expense_id, user_id)` in `database/db.py` — fetch a single expense scoped to its owner, returning `None` if the row does not exist **or** belongs to another user. Both conditions must be in the `WHERE` clause so a non-owner is indistinguishable from a missing row.
- `update_expense(expense_id, user_id, amount, category, date, description)` in `database/db.py` — `UPDATE … WHERE id = ? AND user_id = ?`. The `user_id` predicate is required even though the route already checked ownership; it is the enforcement point, not a duplicate.

`get_recent_transactions` in `database/queries.py` must also be modified: it currently selects only `date, description, category, amount`, so the profile table has no expense `id` to build an edit link from. Add `id` to the `SELECT` and to each returned dict. Do not change the existing formatted `date`/`amount` strings — the profile template depends on them.

## Templates

- **Create:** `templates/expenses/edit.html` — the edit form. Mirrors `templates/expenses/add.html` (same fields, same `expenses.css` classes) with these differences: title/heading read "Edit expense", the submit button reads "Save changes", the form posts to `url_for('edit_expense', id=expense.id)`, and every field is pre-filled from the expense being edited.
- **Modify:** `templates/profile.html` — add an "Edit" action to each row of `.transaction-table`. The table currently has four columns (Date, Description, Category, Amount); add a fifth header cell and a matching cell per row linking to `url_for('edit_expense', id=t.id)`.

## Files to change

- `app.py` — replace the `edit_expense` stub with a full GET/POST route; add login guard, ownership check, and the Step 7 validation rules
- `database/db.py` — add `get_expense_by_id()` and `update_expense()` helpers
- `database/queries.py` — add `id` to the `SELECT` and returned dicts in `get_recent_transactions()`
- `templates/profile.html` — add the Edit action column to the transaction table
- `static/css/expenses.css` — styles for the edit action link, if the existing classes do not cover it

## Files to create

- `templates/expenses/edit.html` — the edit-expense form template

## New dependencies

No new dependencies.

## Rules for implementation

- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (not applicable here, but never store plain text anywhere)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Redirect unauthenticated users to `/login`
- **Ownership is enforced in the SQL, not just the route.** Every query in this feature filters on `user_id` alongside `id`. A logged-in user requesting another user's expense id must get a `404` via `abort(404)` — never a 403, and never a redirect, since both confirm the row exists.
- Validation must match Step 7 exactly, so the two routes cannot drift: `amount` a positive finite number; `category` one of `EXPENSE_CATEGORIES`; `date` a valid ISO `YYYY-MM-DD` string; `description` optional, trimmed to 200 chars. Reuse the module-level `EXPENSE_CATEGORIES` list already in `app.py` — do not redefine it.
- On validation error, re-render the edit form with the user's submitted input preserved (not the stored values) and a flash message, so a failed edit does not silently discard their typing
- On success, redirect to `url_for('profile')` with an `"Expense updated."` success flash
- The GET form must pre-fill from raw database values, not the formatted strings `get_recent_transactions` returns — `₹12.50` and `1 May 2026` are display formats and are not valid `<input>` values
- Do not modify `user_id` or `created_at` on update

## Definition of done

- [ ] Visiting `/expenses/1/edit` while logged out redirects to `/login`
- [ ] Visiting `/expenses/<id>/edit` for an expense you own renders a form pre-filled with that expense's current amount, category, date, and description
- [ ] The date field shows a working `YYYY-MM-DD` value and the amount field a bare number (no `₹`, no thousands separator)
- [ ] Submitting the form with changed values updates the row and redirects to `/profile` with an "Expense updated." flash
- [ ] The edited values are visible in the profile transactions table immediately after the redirect
- [ ] Requesting `/expenses/<id>/edit` for an expense belonging to a different user returns 404 (verify by seeding a second user and using their expense id while logged in as the first)
- [ ] POSTing to `/expenses/<id>/edit` for another user's expense returns 404 and leaves that row unchanged in the database
- [ ] Requesting `/expenses/99999/edit` for an id that does not exist returns 404
- [ ] Submitting a zero, negative, or non-numeric amount shows a validation error, re-renders the form with the submitted input, and does not update the row
- [ ] Submitting an invalid category shows a validation error and does not update the row
- [ ] Each row of the profile transactions table shows an Edit link that opens that row's edit form
