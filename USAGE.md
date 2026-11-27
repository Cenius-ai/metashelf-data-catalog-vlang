# Using Metashelf Data Catalog

A short walkthrough of everything the app does, in the order a new user meets it.

## 1. Sign in

Open `/login`. The card lists the demo accounts; the primary one is
`cenius@cenius.ai` / `cenius` (catalog admin, so every control is visible). Use the **Show**
button to reveal what you typed — it toggles the field between masked and plain text.

If you follow a link to a signed-in page while signed out, Metashelf remembers it
(`/login?next=/dashboard`), sends you to the login form, and returns you there after signing in.
Only local paths are honoured, so `?next=https://example.com` is ignored.

`/signup` creates an account with a display name, e-mail and password. An address that is already
registered re-renders the form with “Email already registered” and keeps everything you typed.

## 2. Browse the catalog

`/catalog` is the home of the catalog. Every row shows the dataset name, description, owner, tag
chips, glossary terms, column count and all-time query count.

* The **Popular / Recent** toggle is a pair of links; the active one is filled in. Popular orders by
  query count, then creation date, then id.
* The search box matches dataset names, descriptions, tag names and glossary term names.
* Click a tag or term chip to filter the whole catalog by it; the header shows how many matched and
  offers a one-click clear.
* A search with no hits shows “No datasets match that search” (with a clear action) — distinct from
  the first-run “Nothing catalogued yet” state.

## 3. Read a dataset

`/datasets/{slug}` is the dataset's home:

* owner, owner contact, all-time query count, the timestamp of the last recorded query from the
  usage ledger, created/updated dates and an **Archived** badge when the dataset is out of the
  catalog;
* tag and glossary-term chips, each linking into a filtered catalog;
* the **schema table** — position, column name (monospace), data type pill, nullable/required badge
  and description. With no columns documented you get a “No columns yet” panel instead.

## 4. Create and edit datasets

The **New dataset** action sits in the top bar of every signed-in page. The form takes a name (the
URL slug is derived from it, with `-2`, `-3`… on collision), a description, and optional tags and
glossary terms. Validation is server-side; errors render inline and everything you typed is kept.

On a dataset you own, **Edit dataset** updates the description, tags and terms, and the
**Lifecycle** panel archives or restores the dataset behind an inline confirm. Archiving hides the
dataset from the catalog and search; nothing is deleted.

Visiting another user's edit form renders the **403 page** — the guard is enforced on the server, and
the same check runs on every mutation.

## 5. Keep the schema current

On your own dataset, the **Add a column** form appends to the end of the schema: name, data type
(string, integer, float, boolean, date, timestamp, json), an optional description and a nullable
toggle. Adding a name that already exists on that dataset returns an inline duplicate error and no
row. Removing a column renumbers the rest, so the display order stays gapless.

## 6. Tag it and define the vocabulary

The tags panel on a dataset page can attach an existing tag from the dropdown or create a brand new
one inline. Each chip has an `×` that detaches it.

`/glossary` is the shared vocabulary: every term with its definition, who defined it, and chips for
the datasets that use it. Signed-in users can define a term (a duplicate — even one differing only
in case — is rejected inline). On a dataset you own, pick a term from the dropdown to attach it; the
glossary then lists that dataset under the term.

## 7. Take ownership of an unmaintained dataset

On a dataset you do not own, **Request ownership** opens a small form with an optional message. The
request appears in the owner's `/requests` inbox (the nav shows a pending count) and in your own
outgoing list. One open request per dataset and requester is enforced; asking twice explains that a
request is already pending instead of creating a duplicate.

The owner — or any catalog admin — can **Approve** (ownership transfers to the requester in the same
transaction) or **Reject** (the decision timestamp is recorded). Both decisions are visible to the
requester with a status pill and the name of the person who decided.

## 8. Your dashboard and the leaderboard

`/dashboard` summarises your workspace: datasets owned (with query counts and Archived badges),
datasets gained through approved requests, every request you sent with its status, what is awaiting
your decision, and a top-10 popularity strip that links straight into the dataset pages.

`/leaderboard` ranks every live dataset by all-time query usage. It shares one ordering helper with
the catalog's Popular view, so a tied pair (Web Events vs Billing Invoices at 3,204 queries in
the seed) appears in the same relative order in both.

## 9. Script it with the JSON API

`GET /api/datasets` returns the same catalog as JSON to a request carrying a valid session cookie
(sign in through `/login` first). It accepts the catalog's own query parameters —
`?q=finance`, `?tag=product`, `?term=Churn`, `?sort=popular|recent` — and answers
`401 {"error": "authentication required"}` when the session is missing or expired.

```bash
curl -s -c jar -X POST -d 'email=cenius@cenius.ai&password=cenius' http://localhost:8000/login
curl -s -b jar 'http://localhost:8000/api/datasets?tag=finance' | python3 -m json.tool
```

## 10. Sign out

**Sign out** in the top bar deletes the `sessions` row behind the signed cookie — so the session is
revoked server-side, not just in the browser — and returns you to the
catalog, where Sign in / Sign up reappear.
