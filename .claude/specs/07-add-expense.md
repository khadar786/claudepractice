# Spec: Add Expense

## Overview

This feature lets a logged-in user submit a new expense through a form at `/expenses/add`. It replaces the placeholder stub with a real GET/POST route: GET renders the form, POST validates input, inserts the row into the `expenses` table, and redirects to the profile page with a success flash. This is the first write path for expense data and is the foundation for the edit and delete steps that follow.

## Depends on

- Step 01 — Database Setup (`expenses` table must exist)
- Step 02 — Registration (user must exist in session)
- Step 03 — Login and Logout (session `user_id` required)

## Routes

- `GET /expenses/add` — render the add-expense form — logged-in only
- `POST /expenses/add` — validate and insert expense, redirect to profile — logged-in only

## Database changes

No database changes. The `expenses` table already exists in `database/db.py` with columns: `id`, `user_id`, `amount`, `category`, `date`, `description`, `created_at`.

A new helper function `add_expense(user_id, amount, category, date, description)` must be added to `database/db.py`.

## Templates

- **Create:** `templates/expenses/add.html` — form with fields: amount, category (select), date, description (optional)
- **Modify:** none

## Files to change

- `app.py` — replace the `add_expense` stub with a full GET/POST route; add login guard
- `database/db.py` — add `add_expense()` helper function

## Files to create

- `templates/expenses/add.html` — the add-expense form template
- `static/css/expenses.css` — page-specific styles for the form (included via `{% block head %}`)

## New dependencies

No new dependencies.

## Rules for implementation

- No SQLAlchemy or ORMs
- Parameterised queries only
- Passwords hashed with werkzeug (not applicable here, but do not store plain text anywhere)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Redirect unauthenticated users to `/login`
- `amount` must be a positive number — validate server-side and flash an error on failure
- `category` must be one of the allowed values: Food, Transport, Bills, Health, Entertainment, Shopping, Other
- `date` must be a valid ISO date string (YYYY-MM-DD) — default to today if blank
- `description` is optional (max 200 chars)
- On validation error, re-render the form with the user's input preserved and a flash message
- On success, redirect to `url_for('profile')` with a `"Expense added."` success flash
- The route must import and call `add_expense` from `database/db.py`

## Definition of done

- [ ] Visiting `/expenses/add` while logged out redirects to `/login`
- [ ] Visiting `/expenses/add` while logged in renders a form with amount, category, date, and description fields
- [ ] Submitting the form with valid data inserts a row into `expenses` and redirects to `/profile` with a success flash
- [ ] Submitting with a missing or zero amount shows a validation error and re-renders the form
- [ ] Submitting with an invalid category shows a validation error
- [ ] Submitting with a blank date uses today's date
- [ ] The new expense appears in the transactions list on `/profile` after submission
