"""Deterministic demo data for Metashelf.

Two entry points:

* :func:`ensure_seed` — called on the normal boot path; seeds only when the
  database is empty, so a warm container keeps whatever is already there.
* ``python3 -m app.seed`` — rebuilds the database from schema.sql from scratch
  (the documented, repeatable demo reset).  Never starts the HTTP server.
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import timedelta

from . import config, db, models
from .repository import columns as columns_repo
from .repository import datasets as datasets_repo
from .repository import glossary as glossary_repo
from .repository import query_events as query_events_repo
from .repository import tags as tags_repo
from .repository import users as users_repo

logger = logging.getLogger("metashelf.seed")


# --------------------------------------------------------------------------- #
# Demo accounts — the credentials documented in README.md and hinted on /login.
# Each password is an environment lookup with a development default so a
# deployment can rotate the seeded demo logins without editing source.
# --------------------------------------------------------------------------- #


def _demo_password(env_name: str, default: str) -> str:
    return os.environ.get(env_name, default)

USERS: list[dict] = [
    {
        "email": "cenius@cenius.ai",
        "display_name": "Cenius Demo",
        "password": _demo_password("SEED_PRIMARY_PASSWORD", "cenius"),
        "is_admin": 1,
    },
    {
        "email": "admin@metashelf.dev",
        "display_name": "Ada Okafor",
        "password": _demo_password("SEED_ADMIN_PASSWORD", "metashelf-admin"),
        "is_admin": 1,
    },
    {
        "email": "maya.chen@metashelf.dev",
        "display_name": "Maya Chen",
        "password": _demo_password("SEED_OWNER_PASSWORD", "demo1234"),
        "is_admin": 0,
    },
    {
        "email": "oluwaseun.adeyemi@metashelf.dev",
        "display_name": "Oluwaseun Adeyemi",
        "password": _demo_password("SEED_OWNER_PASSWORD", "demo1234"),
        "is_admin": 0,
    },
    {
        "email": "priya.raman@metashelf.dev",
        "display_name": "Priya Raman",
        "password": _demo_password("SEED_OWNER_PASSWORD", "demo1234"),
        "is_admin": 0,
    },
    {
        "email": "tom.becker@metashelf.dev",
        "display_name": "Tom Becker",
        "password": _demo_password("SEED_OWNER_PASSWORD", "demo1234"),
        "is_admin": 0,
    },
]

TAGS = [
    "finance",
    "product",
    "growth",
    "ml-feature",
    "pii",
    "streaming",
    "warehouse",
    "customer",
]

GLOSSARY_TERMS = [
    (
        "Active Customer",
        "A customer with at least one paid order or authenticated session in the trailing 30 days. "
        "Used for retention reporting and audience sizing.",
        "maya.chen@metashelf.dev",
    ),
    (
        "Churn",
        "A customer marked inactive for 90 consecutive days after their last paid order. "
        "Churned customers are excluded from growth-rate denominators.",
        "priya.raman@metashelf.dev",
    ),
    (
        "Gross Merchandise Value",
        "Total value of orders placed in a period, before refunds and discounts. "
        "The headline number in the weekly commerce review.",
        "cenius@cenius.ai",
    ),
    (
        "Monthly Recurring Revenue",
        "Normalised subscription revenue billed monthly, excluding one-off professional services.",
        "priya.raman@metashelf.dev",
    ),
    (
        "Data Freshness",
        "Maximum tolerated lag between an event occurring and it landing in the warehouse. "
        "Each table publishes its own SLO in hours.",
        "admin@metashelf.dev",
    ),
    (
        "PII",
        "Personally identifiable information: names, e-mail addresses, device identifiers and IP "
        "addresses. Columns carrying PII need an access review before being joined into exports.",
        "admin@metashelf.dev",
    ),
]

# name, owner e-mail, query_count, created N days ago, archived N days ago (or None)
DATASETS = [
    {
        "name": "Customer Orders",
        "owner": "cenius@cenius.ai",
        "query_count": 4820,
        "created_days_ago": 41,
        "archived_days_ago": None,
        "description": "Every order placed through the storefront and the mobile app, one row per "
        "order line with totals normalised to the settlement currency.",
        "tags": ["finance", "customer", "warehouse"],
        "terms": ["Gross Merchandise Value", "Active Customer"],
        "columns": [
            ("order_id", "integer", False, "Primary key from the orders service."),
            ("customer_id", "integer", False, "Foreign key to Customer Accounts."),
            ("ordered_at", "timestamp", False, "UTC timestamp the order was placed."),
            ("status", "string", False, "pending | paid | fulfilled | refunded."),
            ("total_amount", "float", False, "Order total in the settlement currency."),
            ("currency", "string", False, "ISO-4217 settlement currency code."),
            ("is_gift", "boolean", True, "Gift flag set at checkout."),
        ],
    },
    {
        "name": "Product Catalog",
        "owner": "maya.chen@metashelf.dev",
        "query_count": 3915,
        "created_days_ago": 33,
        "archived_days_ago": None,
        "description": "The sellable product master: SKUs, titles, category path, list and cost "
        "prices, and whether the SKU is currently active.",
        "tags": ["product", "warehouse"],
        "terms": [],
        "columns": [
            ("sku", "string", False, "Stable product identifier used by the warehouse."),
            ("title", "string", False, "Customer-facing product title."),
            ("category", "string", False, "Top-level merchandising category."),
            ("list_price", "float", False, "Current list price."),
            ("cost_price", "float", True, "Landed cost, null for marketplace SKUs."),
            ("active", "boolean", False, "Whether the SKU is sellable today."),
            ("updated_at", "timestamp", False, "Last merchandising update."),
        ],
    },
    {
        "name": "Web Events",
        "owner": "cenius@cenius.ai",
        "query_count": 3204,
        "created_days_ago": 26,
        "archived_days_ago": None,
        "description": "Clickstream events from the storefront: page views, searches and add-to-cart "
        "actions, one row per event as emitted by the collector.",
        "tags": ["streaming", "growth", "pii"],
        "terms": ["PII", "Data Freshness"],
        "columns": [
            ("event_id", "string", False, "UUID emitted by the collector."),
            ("session_id", "string", True, "Browser session identifier."),
            ("user_id", "integer", True, "Null for anonymous traffic."),
            ("event_name", "string", False, "page_view | search | add_to_cart | purchase."),
            ("occurred_at", "timestamp", False, "UTC event time from the client clock."),
            ("page_url", "string", True, "Path the event fired on."),
            ("device", "string", True, "desktop | mobile | tablet."),
        ],
    },
    {
        "name": "Billing Invoices",
        "owner": "priya.raman@metashelf.dev",
        "query_count": 3204,
        "created_days_ago": 19,
        "archived_days_ago": None,
        "description": "Issued subscription invoices with due dates, amounts and payment state, "
        "reconciled nightly against the payment processor.",
        "tags": ["finance", "customer"],
        "terms": ["Monthly Recurring Revenue"],
        "columns": [
            ("invoice_id", "string", False, "Human-readable invoice number."),
            ("customer_id", "integer", False, "Foreign key to Customer Accounts."),
            ("issued_on", "date", False, "Date the invoice was issued."),
            ("due_on", "date", False, "Payment due date from the contract terms."),
            ("amount_due", "float", False, "Outstanding amount in the billing currency."),
            ("paid", "boolean", False, "True once the processor confirms settlement."),
            ("plan", "string", False, "Subscription plan code."),
        ],
    },
    {
        "name": "Marketing Attribution",
        "owner": "oluwaseun.adeyemi@metashelf.dev",
        "query_count": 2481,
        "created_days_ago": 14,
        "archived_days_ago": None,
        "description": "Touch-level attribution output from the last-click model, joined to paid "
        "acquisition cost per channel and campaign.",
        "tags": ["growth"],
        "terms": ["Gross Merchandise Value"],
        "columns": [
            ("touch_id", "string", False, "One row per marketing touch."),
            ("session_id", "string", True, "Session that carried the touch."),
            ("channel", "string", False, "paid_search | organic | email | affiliate."),
            ("campaign", "string", True, "Campaign name from the ad platform."),
            ("cost", "float", True, "Spend attributed to the touch."),
            ("attributed_orders", "integer", False, "Orders credited to the touch."),
        ],
    },
    {
        "name": "Support Tickets",
        "owner": "maya.chen@metashelf.dev",
        "query_count": 1442,
        "created_days_ago": 11,
        "archived_days_ago": None,
        "description": "Customer support tickets with priority, resolution timestamps and the "
        "customer they belong to.",
        "tags": ["customer"],
        "terms": [],
        "columns": [
            ("ticket_id", "string", False, "Ticket identifier from the helpdesk."),
            ("customer_id", "integer", False, "Foreign key to Customer Accounts."),
            ("opened_at", "timestamp", False, "UTC timestamp the ticket was opened."),
            ("priority", "string", False, "low | normal | high | urgent."),
            ("resolved_at", "timestamp", True, "Null while the ticket is open."),
            ("subject", "string", True, "Free-text subject line."),
        ],
    },
    {
        "name": "Inventory Levels",
        "owner": "cenius@cenius.ai",
        "query_count": 1876,
        "created_days_ago": 9,
        "archived_days_ago": None,
        "description": "Hourly on-hand and reserved quantities per SKU and warehouse, with the "
        "reorder point used by replenishment.",
        "tags": ["warehouse", "product"],
        "terms": ["Data Freshness"],
        "columns": [
            ("sku", "string", False, "Foreign key to Product Catalog."),
            ("warehouse_code", "string", False, "Three-letter warehouse code."),
            ("on_hand", "integer", False, "Physical units in the building."),
            ("reserved", "integer", False, "Units allocated to open orders."),
            ("reorder_point", "integer", False, "Threshold that triggers replenishment."),
            ("as_of", "timestamp", False, "Snapshot timestamp of the measurement."),
        ],
    },
    {
        "name": "Customer Lifetime Value",
        "owner": "priya.raman@metashelf.dev",
        "query_count": 980,
        "created_days_ago": 6,
        "archived_days_ago": None,
        "description": "Nightly churn-risk and lifetime-value scores per customer from the "
        "retention model, with the model version that produced them.",
        "tags": ["ml-feature", "customer"],
        "terms": ["Churn", "Active Customer"],
        "columns": [
            ("customer_id", "integer", False, "Foreign key to Customer Accounts."),
            ("predicted_ltv", "float", False, "Predicted 24-month value."),
            ("model_version", "string", False, "Semantic version of the scoring model."),
            ("scored_at", "timestamp", False, "UTC batch run timestamp."),
            ("churn_risk", "float", False, "Probability of churn in the next 90 days."),
        ],
    },
    {
        "name": "Legacy Clickstream",
        "owner": "oluwaseun.adeyemi@metashelf.dev",
        "query_count": 610,
        "created_days_ago": 62,
        "archived_days_ago": 12,
        "description": "Pre-migration clickstream archive kept for historical comparisons only. "
        "Superseded by Web Events.",
        "tags": ["streaming", "warehouse"],
        "terms": [],
        "columns": [
            ("ts", "timestamp", False, "Event time from the old collector."),
            ("raw", "json", False, "Raw event payload as received."),
            ("source", "string", False, "Origin service of the event."),
        ],
    },
]

# dataset name, requester e-mail, message, status, decided-by e-mail (or None), created N days ago
REQUESTS = [
    (
        "Web Events",
        "priya.raman@metashelf.dev",
        "The web team is taking over this dataset for the Q3 funnel work and will keep the schema "
        "documented.",
        "pending",
        None,
        5,
    ),
    (
        "Support Tickets",
        "tom.becker@metashelf.dev",
        "Happy to steward this while Maya is on rotation — I already own the helpdesk extraction.",
        "pending",
        None,
        4,
    ),
    (
        "Customer Lifetime Value",
        "cenius@cenius.ai",
        "The ML team is handing this model over to the catalog team; I will own the refresh SLA.",
        "pending",
        None,
        3,
    ),
    (
        "Inventory Levels",
        "cenius@cenius.ai",
        "I lead the warehouse platform team and can own the freshness SLO for this table.",
        "approved",
        "admin@metashelf.dev",
        8,
    ),
    (
        "Marketing Attribution",
        "priya.raman@metashelf.dev",
        "Growth reporting needs a single owner for the attribution model.",
        "rejected",
        "oluwaseun.adeyemi@metashelf.dev",
        16,
    ),
]


def _created_at(days_ago: int) -> str:
    return models.to_iso(models.utc_now() - timedelta(days=days_ago))


#: The usage ledger covers the trailing month; the all-time total stays in
#: ``datasets.query_count`` and is the sum of the ledger rows seeded here.
LEDGER_DAYS = 30


def _daily_split(total: int, days: int, seed_value: int) -> list[int]:
    """Spread ``total`` queries over ``days`` deterministically (never random)."""
    base, extra = divmod(int(total), days)
    counts = [base] * days
    for offset in range(extra):
        counts[(offset * 7 + seed_value) % days] += 1
    return counts


def populate(conn) -> None:
    """Insert the whole demo dataset. Assumes an empty schema."""
    user_ids: dict[str, int] = {}
    for spec in USERS:
        user_ids[spec["email"]] = users_repo.create_user(
            conn,
            email=spec["email"],
            display_name=spec["display_name"],
            password=spec["password"],
            is_admin=spec["is_admin"],
        )

    tag_ids = {name: tags_repo.create(conn, name) for name in TAGS}

    term_ids: dict[str, int] = {}
    for term, definition, creator_email in GLOSSARY_TERMS:
        term_ids[term] = glossary_repo.create(
            conn,
            term=term,
            definition=definition,
            created_by=user_ids[creator_email],
        )

    dataset_ids: dict[str, int] = {}
    for index, spec in enumerate(DATASETS):
        daily = _daily_split(spec["query_count"], LEDGER_DAYS, index + 1)
        dataset_id = datasets_repo.create(
            conn,
            name=spec["name"],
            description=spec["description"],
            owner_id=user_ids[spec["owner"]],
            query_count=sum(daily),
            created_at=_created_at(spec["created_days_ago"]),
        )
        dataset_ids[spec["name"]] = dataset_id

        for day, count in enumerate(daily):
            if count <= 0:
                continue
            query_events_repo.record(
                conn,
                dataset_id,
                occurred_at=_created_at(day),
                source=query_events_repo.SOURCES[(day + index) % len(query_events_repo.SOURCES)],
                query_count=count,
            )

        for column_name, data_type, nullable, description in spec["columns"]:
            columns_repo.add(
                conn,
                dataset_id=dataset_id,
                name=column_name,
                data_type=data_type,
                nullable=nullable,
                description=description,
            )

        for tag_name in spec["tags"]:
            tags_repo.attach(conn, dataset_id, tag_ids[tag_name])

        for term_name in spec["terms"]:
            glossary_repo.attach(conn, dataset_id, term_ids[term_name])

        if spec["archived_days_ago"] is not None:
            conn.execute(
                "UPDATE datasets SET archived_at = ? WHERE id = ?",
                (_created_at(spec["archived_days_ago"]), dataset_id),
            )

    for dataset_name, requester_email, message, status, decider_email, days_ago in REQUESTS:
        request_id = conn.execute(
            "INSERT INTO ownership_requests"
            " (dataset_id, requester_id, message, status, created_at)"
            " VALUES (?, ?, ?, 'pending', ?)",
            (
                dataset_ids[dataset_name],
                user_ids[requester_email],
                message,
                _created_at(days_ago),
            ),
        ).lastrowid
        if status != "pending":
            decided_at = _created_at(max(days_ago - 1, 1))
            conn.execute(
                "UPDATE ownership_requests SET status = ?, decided_at = ?, decided_by = ?"
                " WHERE id = ?",
                (
                    status,
                    decided_at,
                    user_ids[decider_email] if decider_email else None,
                    request_id,
                ),
            )


def ensure_seed(db_path=None) -> bool:
    """Seed only when there is no data yet (safe to call on every boot)."""
    with db.transaction(db_path) as conn:
        if users_repo.count(conn) > 0:
            return False
        populate(conn)
    logger.info("seeded demo catalog into %s", db_path or config.database_path())
    return True


def rebuild(db_path=None) -> None:
    """Drop everything, re-apply schema.sql and seed a fresh demo catalog."""
    db.rebuild_schema(db_path)
    with db.transaction(db_path) as conn:
        populate(conn)
    logger.info("rebuilt demo database at %s", db_path or config.database_path())


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    rebuild()
    with db.transaction() as conn:
        print(
            "Seeded {datasets} datasets, {users} users, {terms} glossary terms.".format(
                datasets=datasets_repo.count_all(conn, include_archived=True),
                users=users_repo.count(conn),
                terms=glossary_repo.count(conn),
            )
        )
    print("Demo accounts are listed in README.md (## Demo accounts) and shown on the sign-in page.")
    print("Start the app with: python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000")
    return 0


if __name__ == "__main__":
    sys.exit(main())
