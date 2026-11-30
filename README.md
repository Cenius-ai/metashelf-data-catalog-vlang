# Metashelf Data Catalog — complete V knowledge base example app

Want to run your own knowledge base app without paying for SaaS? **Metashelf Data Catalog** is a free, Apache-2.0-licensed V project that you can clone and self-host today. Metashelf is a small, self-contained open-source data catalog built on Starlette + Uvicorn with SQLite persistence. Every Metashelf Data Catalog feature — every screen, every seed record — is here. [Open Metashelf Data Catalog on cenius.ai](https://cenius.ai/marketplace/p/metashelf-data-catalog?ref=gh&utm_campaign=metashelf-data-catalog-vlang) to modify it without writing code.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-V-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/metashelf-data-catalog?ref=gh&utm_campaign=metashelf-data-catalog-vlang)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/metashelf-data-catalog?ref=gh&utm_campaign=metashelf-data-catalog-vlang)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![Metashelf Data Catalog — knowledge base app](.github/media/poster.png)

![Metashelf Data Catalog demo — knowledge base app built with V](.github/media/hero_flagship.gif)

📽 **[Watch the walkthrough](https://cenius.ai/marketplace/p/metashelf-data-catalog?ref=gh&utm_campaign=metashelf-data-catalog-vlang)** — plays on cenius.ai · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="Metashelf Data Catalog knowledge base app screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="Metashelf Data Catalog knowledge base app screenshot 2"/> <img src=".github/media/shot-3.png" width="32%" alt="Metashelf Data Catalog knowledge base app screenshot 3"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Architecture

The repository contains 74 files of V source, organised under `app/`, `tests/`. Starting up is just `./install.sh`: it installs what is needed and pre-fills the database so you have data to work with straight away. Installation walkthrough: [`INSTALL.md`](INSTALL.md).

## Features

- Email/password authentication with server-side sessions
- Popularity-ranked catalog dashboard
- Dataset create, edit and archive
- Schema view with column types
- Popularity ranking by query usage
- Ownership request flow
- Tags and glossary terms

## Usage guide

A short walkthrough of everything the app does, in the order a new user meets it.

### 1. Sign in

Open `/login`. The card lists the demo accounts; the primary one is
`cenius@cenius.ai` / `cenius` (catalog admin, so every control is visible). Use the **Show**
button to reveal what you typed — it toggles the field between masked and plain text.

If you follow a link to a signed-in page while signed out, Metashelf remembers it
(`/login?next=/dashboard`), sends you to the login form, and returns you there after signing in.
Only local paths are honoured, so `?next=https://example.com` is ignored.

`/signup` creates an account with a display name, e-mail and password. An address that is already
registered re-renders the form with “Email already registered” and keeps everything you typed.

### 2. Browse the catalog

`/catalog` is the home of the catalog. Every row shows the dataset name, description, owner, tag
chips, glossary terms, column count and all-time query count.

* The **Popular / Recent** toggle is a pair of links; the active one is filled in. Popular orders by
  query count, then creation date, then id.
* The search box matches dataset names, descriptions, tag names and glossary term names.
* Click a tag or term chip to filter the whole catalog by it; the header shows how many matched and
  offers a one-click clear.
* A search with no hits shows “No datasets match that search” (with a clear action) — distinct from
  the first-run “Nothing catalogued yet” state.

### 3. Read a dataset

`/datasets/{slug}` is the dataset's home:

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### What's the quickest way to self-host Metashelf Data Catalog?

`git clone` + `./install.sh` gets you a running instance — the install script provisions dependencies and demo data. Full steps live in [`INSTALL.md`](INSTALL.md); nothing external is needed to try it.

### What license does Metashelf Data Catalog use?

Confirmed free for commercial use — MIT terms let you incorporate, resell, or ship it in any product. [LICENSE](LICENSE).

### Can I remove the Metashelf Data Catalog name and use my own?

Rebranding is straightforward under the MIT license — change what you want in the source. Or [open it on cenius.ai](https://cenius.ai/marketplace/p/metashelf-data-catalog?ref=gh&utm_campaign=metashelf-data-catalog-vlang): the platform handles the changes and grants full rebrand rights on the result.

### What if I want to add features to Metashelf Data Catalog without coding?

Open it on [cenius.ai](https://cenius.ai/marketplace/p/metashelf-data-catalog?ref=gh&utm_campaign=metashelf-data-catalog-vlang) and describe the changes you want in plain English — the platform modifies the app and gives you a new, downloadable build.

### How is Metashelf Data Catalog built technically?

The app is built with V. What you see in this repo is the full production source, demo data included. Highlights include tags and glossary terms.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/metashelf-data-catalog?ref=gh&utm_campaign=metashelf-data-catalog-vlang) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix Metashelf Data Catalog on the marketplace](https://cenius.ai/marketplace/p/metashelf-data-catalog?ref=gh&utm_campaign=metashelf-data-catalog-vlang) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
