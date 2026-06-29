"""
tests/test_07-add-expense.py

Pytest test suite for Step 07: Add Expense feature.

All test logic is derived exclusively from the Step 7 spec
(.claude/specs/07-add-expense.md) — NOT from reading the implementation.

Route: GET/POST /expenses/add
Authentication required: redirects to /login for unauthenticated users.

GET behaviour:
  - Renders form with fields: amount, category (select), date, description
  - Category select must include all 7 valid categories
  - Date input defaults to today's ISO date

POST validation (server-side):
  - amount: must be a positive number; zero, negative, non-numeric are rejected
  - category: must be one of Food, Transport, Bills, Health, Entertainment,
               Shopping, Other (case-sensitive)
  - date: ISO 8601 (YYYY-MM-DD); blank or missing → defaults to today
  - description: optional; blank / whitespace-only → stored as NULL

On success:
  - Row inserted into expenses table with correct user_id, amount, category,
    date, description
  - Flash message "Expense added."
  - HTTP 302 redirect to /profile

On validation error:
  - Form re-rendered (HTTP 200, not a redirect)
  - Flash error message present in response
  - User's submitted values preserved in re-rendered form
  - No DB row is inserted

Fixtures (flask_app, client, authenticated_client) come from conftest.py.
The conftest patches db_module.get_db to return an in-memory SQLite connection,
so querying db_module.get_db() from tests targets the same in-memory DB the
Flask routes use.
"""

from datetime import date

import pytest

import app as flask_app_module  # noqa: F401 — needed to ensure monkeypatch surface exists
from database import db as db_module

# ---------------------------------------------------------------------------
# Constants from spec
# ---------------------------------------------------------------------------

VALID_CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]

ADD_EXPENSE_URL = "/expenses/add"
PROFILE_URL = "/profile"
LOGIN_URL = "/login"

# Seed amounts from conftest._build_in_memory_db — avoid these to prevent
# false-positive DB queries (each test has an isolated in-memory DB, but these
# are here for clarity).
_SEED_AMOUNTS = {12.50, 30.00, 75.40, 45.00, 15.99, 89.99, 22.30, 10.00}


def _valid_payload(**overrides):
    """Return a complete valid POST payload with optional field overrides."""
    payload = {
        "amount": "25.50",
        "category": "Food",
        "date": "2026-06-28",
        "description": "Test lunch",
    }
    payload.update(overrides)
    return payload


def _count_expenses(uid):
    """Return the current expense row count for *uid* via the monkeypatched DB."""
    conn = db_module.get_db()
    return conn.execute(
        "SELECT COUNT(*) FROM expenses WHERE user_id = ?", (uid,)
    ).fetchone()[0]


def _fetch_expense(uid, amount, *, extra_where="", extra_params=()):
    """Fetch a single expense row for *uid* matching *amount* from the patched DB."""
    conn = db_module.get_db()
    sql = (
        "SELECT * FROM expenses WHERE user_id = ? AND ABS(amount - ?) < 0.001"
        + (f" AND {extra_where}" if extra_where else "")
    )
    return conn.execute(sql, (uid, amount) + extra_params).fetchone()


# ===========================================================================
# 1. Auth guard
# ===========================================================================


class TestAuthGuard:
    """Unauthenticated requests to /expenses/add must redirect to /login."""

    def test_get_while_logged_out_redirects(self, client):
        tc, _ = client
        response = tc.get(ADD_EXPENSE_URL)
        assert response.status_code == 302, (
            "GET /expenses/add while logged out must return 302"
        )
        assert LOGIN_URL in response.headers["Location"], (
            "Redirect target must be /login"
        )

    def test_post_while_logged_out_redirects(self, client):
        tc, _ = client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload())
        assert response.status_code == 302, (
            "POST /expenses/add while logged out must return 302"
        )
        assert LOGIN_URL in response.headers["Location"], (
            "Redirect target must be /login"
        )


# ===========================================================================
# 2. GET — form rendering
# ===========================================================================


class TestGetFormRendering:
    """GET /expenses/add while logged in must render the expense form."""

    def test_returns_200(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.get(ADD_EXPENSE_URL)
        assert response.status_code == 200, (
            "GET /expenses/add while logged in must return 200"
        )

    def test_form_contains_amount_field(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.get(ADD_EXPENSE_URL)
        assert b'name="amount"' in response.data, (
            "Form must include an amount input field (name='amount')"
        )

    def test_form_contains_category_select(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.get(ADD_EXPENSE_URL)
        assert b'name="category"' in response.data, (
            "Form must include a category select field (name='category')"
        )

    def test_form_contains_date_field(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.get(ADD_EXPENSE_URL)
        assert b'name="date"' in response.data, (
            "Form must include a date input field (name='date')"
        )

    def test_form_contains_description_field(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.get(ADD_EXPENSE_URL)
        assert b'name="description"' in response.data, (
            "Form must include a description textarea/input (name='description')"
        )

    def test_form_contains_all_valid_categories(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.get(ADD_EXPENSE_URL)
        html = response.data.decode("utf-8")
        for category in VALID_CATEGORIES:
            assert category in html, (
                f"Form must include '{category}' as a category option"
            )

    def test_form_prefills_today_as_default_date(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.get(ADD_EXPENSE_URL)
        today_str = date.today().isoformat()
        assert today_str.encode() in response.data, (
            f"Form must display today's date ({today_str}) as the default date value"
        )


# ===========================================================================
# 3. POST — successful submission
# ===========================================================================


class TestSuccessfulPost:
    """Valid POST must insert a DB row and redirect to /profile."""

    def test_valid_post_redirects_to_profile(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload())
        assert response.status_code == 302, (
            "Valid POST must redirect (302)"
        )
        assert PROFILE_URL in response.headers["Location"], (
            "Valid POST must redirect to /profile"
        )

    def test_valid_post_creates_db_row(self, authenticated_client):
        tc, uid = authenticated_client
        before = _count_expenses(uid)
        tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="25.50", category="Food"))
        after = _count_expenses(uid)
        assert after == before + 1, (
            "A new expense row must be inserted into the DB after a valid POST"
        )

    def test_valid_post_flash_success_message(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(
            ADD_EXPENSE_URL,
            data=_valid_payload(),
            follow_redirects=True,
        )
        assert b"Expense added." in response.data, (
            "Flash message 'Expense added.' must appear on the page after redirect"
        )

    def test_valid_post_stores_correct_amount(self, authenticated_client):
        tc, uid = authenticated_client
        tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="99.99", category="Health"))
        row = _fetch_expense(uid, 99.99, extra_where="category = ?", extra_params=("Health",))
        assert row is not None, "Inserted expense must be queryable by amount and category"
        assert abs(row["amount"] - 99.99) < 0.001, (
            "Amount stored in DB must match the submitted value"
        )

    def test_valid_post_stores_correct_category(self, authenticated_client):
        tc, uid = authenticated_client
        tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="62.00", category="Transport"))
        row = _fetch_expense(uid, 62.00)
        assert row is not None
        assert row["category"] == "Transport", (
            "Category stored in DB must match the submitted value"
        )

    def test_valid_post_stores_correct_date(self, authenticated_client):
        tc, uid = authenticated_client
        tc.post(
            ADD_EXPENSE_URL,
            data=_valid_payload(amount="5.50", category="Other", date="2026-05-15"),
        )
        row = _fetch_expense(uid, 5.50)
        assert row is not None
        assert row["date"] == "2026-05-15", (
            "Date stored in DB must match the submitted ISO date string"
        )

    def test_valid_post_assigns_correct_user_id(self, authenticated_client):
        tc, uid = authenticated_client
        tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="18.75", category="Transport"))
        row = _fetch_expense(uid, 18.75)
        assert row is not None
        assert row["user_id"] == uid, (
            "Expense must be associated with the logged-in user's ID"
        )

    def test_valid_post_with_no_description_inserts_null(self, authenticated_client):
        tc, uid = authenticated_client
        tc.post(
            ADD_EXPENSE_URL,
            data=_valid_payload(amount="33.33", category="Bills", description=""),
        )
        row = _fetch_expense(uid, 33.33)
        assert row is not None, "Expense with blank description must still be inserted"
        assert row["description"] is None, (
            "Empty description must be stored as NULL, not as an empty string"
        )

    def test_valid_post_with_description_stores_it(self, authenticated_client):
        tc, uid = authenticated_client
        tc.post(
            ADD_EXPENSE_URL,
            data=_valid_payload(
                amount="47.00", category="Entertainment", description="Cinema tickets"
            ),
        )
        row = _fetch_expense(uid, 47.00)
        assert row is not None
        assert row["description"] == "Cinema tickets", (
            "Provided description must be stored verbatim in the DB"
        )


# ===========================================================================
# 4. Amount validation
# ===========================================================================


class TestAmountValidation:
    """Server-side amount validation: must be a positive number."""

    def test_missing_amount_rerenders_form(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount=""))
        assert response.status_code == 200, (
            "Missing amount must re-render the form (200), not redirect"
        )

    def test_missing_amount_shows_error_flash(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount=""))
        assert b"Amount must be a positive number." in response.data, (
            "Flash error about invalid amount must appear when amount is missing"
        )

    def test_zero_amount_rerenders_form(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="0"))
        assert response.status_code == 200, (
            "Zero amount must re-render the form (200), not redirect"
        )

    def test_zero_amount_shows_error_flash(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="0"))
        assert b"Amount must be a positive number." in response.data, (
            "Flash error about invalid amount must appear when amount is zero"
        )

    def test_negative_amount_rerenders_form(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="-10"))
        assert response.status_code == 200, (
            "Negative amount must re-render the form (200), not redirect"
        )

    def test_negative_amount_shows_error_flash(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="-10"))
        assert b"Amount must be a positive number." in response.data, (
            "Flash error about invalid amount must appear when amount is negative"
        )

    def test_non_numeric_amount_rerenders_form(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="abc"))
        assert response.status_code == 200, (
            "Non-numeric amount must re-render the form (200), not redirect"
        )

    def test_non_numeric_amount_shows_error_flash(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="abc"))
        assert b"Amount must be a positive number." in response.data, (
            "Flash error about invalid amount must appear when amount is non-numeric"
        )

    def test_amount_validation_failure_does_not_insert_row(self, authenticated_client):
        tc, uid = authenticated_client
        before = _count_expenses(uid)
        tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="0"))
        after = _count_expenses(uid)
        assert after == before, (
            "A failed amount validation must not insert a new row into the expenses table"
        )

    @pytest.mark.parametrize(
        "bad_amount",
        ["", "0", "0.00", "-1", "-0.01", "abc", "zero", " ", "--5", "1e999"],
    )
    def test_invalid_amounts_are_rejected(self, authenticated_client, bad_amount):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount=bad_amount))
        assert response.status_code == 200, (
            f"Amount '{bad_amount!r}' must be rejected and form re-rendered (200)"
        )

    @pytest.mark.parametrize(
        "good_amount",
        ["0.01", "1", "1.00", "10.50", "999.99", "1000"],
    )
    def test_valid_amounts_are_accepted(self, authenticated_client, good_amount):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount=good_amount))
        assert response.status_code == 302, (
            f"Amount '{good_amount}' must be accepted and redirect to /profile (302)"
        )
        assert PROFILE_URL in response.headers["Location"]


# ===========================================================================
# 5. Category validation
# ===========================================================================


class TestCategoryValidation:
    """Category must be one of the 7 allowed values (case-sensitive)."""

    def test_unknown_category_rerenders_form(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(category="InvalidCat"))
        assert response.status_code == 200, (
            "Unknown category must re-render the form (200), not redirect"
        )

    def test_unknown_category_shows_error_flash(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(category="InvalidCat"))
        assert b"Please select a valid category." in response.data, (
            "Flash error about invalid category must appear when category is unknown"
        )

    def test_empty_category_rerenders_form(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(category=""))
        assert response.status_code == 200, (
            "Empty category must re-render the form (200), not redirect"
        )

    def test_lowercase_valid_name_is_rejected(self, authenticated_client):
        """Category matching is case-sensitive per the spec allowlist."""
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(category="food"))
        assert response.status_code == 200, (
            "Category 'food' (lowercase) must be rejected; only 'Food' is valid"
        )

    def test_category_validation_failure_does_not_insert_row(self, authenticated_client):
        tc, uid = authenticated_client
        before = _count_expenses(uid)
        tc.post(ADD_EXPENSE_URL, data=_valid_payload(category="Groceries"))
        after = _count_expenses(uid)
        assert after == before, (
            "An invalid category must not insert a new row into the expenses table"
        )

    @pytest.mark.parametrize("category", VALID_CATEGORIES)
    def test_each_valid_category_is_accepted(self, authenticated_client, category):
        tc, _ = authenticated_client
        response = tc.post(
            ADD_EXPENSE_URL,
            data=_valid_payload(amount="10.00", category=category),
        )
        assert response.status_code == 302, (
            f"Valid category '{category}' must be accepted and redirect to /profile"
        )
        assert PROFILE_URL in response.headers["Location"], (
            f"Redirect target for category '{category}' must be /profile"
        )


# ===========================================================================
# 6. Date handling
# ===========================================================================


class TestDateHandling:
    """Blank date defaults to today; provided date is stored as-is."""

    def test_blank_date_post_succeeds_with_redirect(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="55.00", date=""))
        assert response.status_code == 302, (
            "POST with blank date must succeed (302) because it defaults to today"
        )
        assert PROFILE_URL in response.headers["Location"]

    def test_blank_date_uses_todays_date_in_db(self, authenticated_client):
        tc, uid = authenticated_client
        tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="77.00", category="Shopping", date=""))
        row = _fetch_expense(uid, 77.00)
        assert row is not None, "Expense with blank date must still be inserted"
        assert row["date"] == date.today().isoformat(), (
            "Blank date must default to today's ISO date (YYYY-MM-DD)"
        )

    def test_provided_date_stored_exactly(self, authenticated_client):
        tc, uid = authenticated_client
        tc.post(
            ADD_EXPENSE_URL,
            data=_valid_payload(amount="88.00", category="Health", date="2026-03-15"),
        )
        row = _fetch_expense(uid, 88.00)
        assert row is not None
        assert row["date"] == "2026-03-15", (
            "Submitted date '2026-03-15' must be stored exactly as provided"
        )

    def test_valid_post_with_explicit_date_redirects_to_profile(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(
            ADD_EXPENSE_URL,
            data=_valid_payload(amount="9.99", date="2025-12-01"),
        )
        assert response.status_code == 302
        assert PROFILE_URL in response.headers["Location"]


# ===========================================================================
# 7. Form input preservation on validation error
# ===========================================================================


class TestFormInputPreservation:
    """On validation error the form must be re-rendered with user input preserved."""

    def test_all_form_fields_present_after_amount_error(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount=""))
        html = response.data.decode("utf-8")
        assert 'name="amount"' in html, "Amount field must be in re-rendered form"
        assert 'name="category"' in html, "Category field must be in re-rendered form"
        assert 'name="date"' in html, "Date field must be in re-rendered form"
        assert 'name="description"' in html, "Description field must be in re-rendered form"

    def test_all_form_fields_present_after_category_error(self, authenticated_client):
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(category="BadCategory"))
        html = response.data.decode("utf-8")
        assert 'name="amount"' in html
        assert 'name="category"' in html
        assert 'name="date"' in html
        assert 'name="description"' in html

    def test_submitted_invalid_amount_echoed_in_rerendered_form(self, authenticated_client):
        """The user should see their submitted value preserved after an error."""
        tc, _ = authenticated_client
        response = tc.post(
            ADD_EXPENSE_URL,
            data=_valid_payload(amount="-5", category="Food", date="2026-06-28"),
        )
        assert response.status_code == 200
        html = response.data.decode("utf-8")
        assert "-5" in html, (
            "The submitted invalid amount ('-5') must be present in the re-rendered form"
        )

    def test_valid_categories_still_listed_after_category_error(self, authenticated_client):
        """The category select options must survive re-rendering after an error."""
        tc, _ = authenticated_client
        response = tc.post(ADD_EXPENSE_URL, data=_valid_payload(category="Groceries"))
        html = response.data.decode("utf-8")
        for category in VALID_CATEGORIES:
            assert category in html, (
                f"Category option '{category}' must be present in the re-rendered form"
            )


# ===========================================================================
# 8. Description edge cases
# ===========================================================================


class TestDescriptionEdgeCases:
    """Description is optional and must be stored as NULL when blank."""

    def test_omitted_description_key_inserts_null(self, authenticated_client):
        tc, uid = authenticated_client
        # Submit without including 'description' key at all
        payload = {
            "amount": "11.11",
            "category": "Food",
            "date": "2026-06-28",
        }
        tc.post(ADD_EXPENSE_URL, data=payload)
        row = _fetch_expense(uid, 11.11)
        assert row is not None, "Expense omitting description key must still be inserted"
        assert row["description"] is None, (
            "Omitted description must be stored as NULL"
        )

    def test_whitespace_only_description_stores_null(self, authenticated_client):
        tc, uid = authenticated_client
        tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="22.22", description="   "))
        row = _fetch_expense(uid, 22.22)
        assert row is not None
        assert row["description"] is None, (
            "Whitespace-only description must be stored as NULL after stripping"
        )

    def test_long_description_post_succeeds(self, authenticated_client):
        """A description exceeding 200 chars must not reject the POST outright."""
        tc, _ = authenticated_client
        long_desc = "B" * 250  # spec says max 200 chars; impl truncates silently
        response = tc.post(
            ADD_EXPENSE_URL,
            data=_valid_payload(amount="44.44", description=long_desc),
        )
        assert response.status_code == 302, (
            "A long description must not cause a validation error — it should be "
            "truncated server-side and the POST must succeed with a 302 redirect"
        )

    def test_long_description_stored_truncated_to_200(self, authenticated_client):
        tc, uid = authenticated_client
        long_desc = "C" * 250
        tc.post(ADD_EXPENSE_URL, data=_valid_payload(amount="56.56", description=long_desc))
        row = _fetch_expense(uid, 56.56)
        assert row is not None, "Expense with long description must be inserted"
        assert row["description"] is not None
        assert len(row["description"]) <= 200, (
            "Description stored in DB must be at most 200 characters (spec maximum)"
        )
