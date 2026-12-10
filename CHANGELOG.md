# Changelog

Production releases of the FI Signal Weekly site. Entries are dated in Eastern Time and listed newest first. Version numbers follow semantic versioning: the patch number increases for a fix, the minor number for a feature, and the major number for a breaking change.

## v1.10.0 (2026-12-09, ET)

Each institution page is now a short overview with summary cards: Signals first, then Technology stack, Leadership and Earnings (or Peer rank when there is no Earnings). Each card ends in a "See all" link to a separate section page: Signals (with Leadership changes and Mergers & charter history), People (Leadership and Treasury team), Financials (Earnings, Assets, deposits & loans and Peer rank) and Technology stack (sources and method). A row of tabs links between the overview and its section pages, and a tab appears only when that page has data. Key facts is folded near the bottom of the overview, above Similar institutions. The "On this page" jump list stays on section pages that have four or more sections. Only institution pages with signals are indexed, including their section pages, and sitemap.xml lists the same pages. On phones under 600px wide, the breadcrumb on section pages stays on one line: the state is left out and the institution name is shortened with an ellipsis when it doesn't fit.

## v1.9.0 (2026-12-09, ET)

New site header on the home page, About, Vendor platform changes and every directory page. On phones, a Menu button opens a full-screen menu with a search for any bank or credit union and three groups: Signals, Directory and About. On wider screens, Signals and Directory open as dropdowns, and Directory has the same search. The search list loads only when you tap into the field. Directory lists the institutions with a full profile. Escape closes the menu, keyboard focus stays inside it while it is open, and the page behind it doesn't scroll. Without JavaScript the menus still open and the search still goes to the directory.

## v1.8.0 (2026-12-09, ET)

Institution pages can now show three new sections from a per-institution profile file: Leadership (the current executive team), Treasury team (the treasury lead first, then the team by function) and Earnings (latest-quarter figures and what management said). Every person, figure and quote links to its public source, only verified records appear, personal contact details never appear, and a section with no data is left out entirely. Piloted on two institution pages. The Key executives heading is renamed Leadership changes. Contact links now use the public address, and validation fails on any other contact address.

Adds an "On this page" jump list to institution pages with four or more sections, giving one tap to Signals and every other section. On phones under 600px wide, Earnings shows the first 3 figures with their takeaways and puts the rest under "Show more figures"; wider screens still show 6.

## v1.5.0 (2026-11-24, ET)

Adds a public page for vendor platform notices, with dated facts, the vendor's own wording, and a filterable list of institutions from a login-page scan.

## v1.4.9 (2026-11-24, ET)

New board signal type: Name change, for a bank or credit union that adopts a new name. It has its own badge color, appears last in the Type filter, works in shareable filter links, and is listed in the type docs.

## v1.4.8 (2026-11-24, ET)

Shows stated strategic priorities on every matching institution page, not only the early-preview set. Validation fails when a row does not match a directory page.

## v1.4.7 (2026-11-23, ET)

Phone layout: gives the See all button clear breathing room under the sticky header when jumping to the board, and places the Added filter above From and To in the filter sheet.

## v1.4.6 (2026-11-23, ET)

Fixes a double period on institution directory pages whose names end with a period, and removes a stale footer link from page templates.

## v1.4.5 (2026-11-23, ET)

Directory importers: adds LinkedIn company-page extraction and login link-text detection for business banking platforms from website scans.

## v1.4.4 (2026-11-23, ET)

Binds each ledger source row to at most one live trigger, so a planned branch matches its own published trigger instead of staying unpublished next to a related opening.

Adds a mark-published command for provider and contract-window rows that went out without a triggers.json entry. It is a dry run unless --yes is passed.

## v1.4.3 (2026-11-21, ET)

Adds a dry-run prune for ledger snapshot backups: it drops copies older than the latest publish and always keeps the newest copy from each source

## v1.4.2 (2026-11-21, ET)

Stops the pipeline ledger from treating a planned branch as the same live event as a different row that only shares an institution, date and source

## v1.4.1 (2026-11-19, ET)

The subscribe page address now takes visitors to the signup form on the homepage instead of a not-found page

## v1.4.0 (2026-11-19, ET)

Adds pipeline tools in tools/: a row ledger with found, staged, verified, needs_review, rejected, live and corrected statuses, plus found, published and lane fields

New ledger commands add, set, published and stale (fresh items waiting more than 1 business day), and a per-source sweep health check

## v1.3.1 (2026-11-19, ET)

Landscape phones: a Filters button appears after scrolling deep into the board and jumps back to the filters

Footer links are now larger, easier-to-tap targets

## v1.3.0 (2026-11-19, ET)

Homepage: new Latest added section listing rows added in the last 7 days, newest first, with each row's event date

Board: New tag now lasts 7 days (Eastern time) and has a lighter look; new Added: Last 7 days filter

## v1.2.0 (2026-11-19, ET)

Adds a new Strategic priorities section on showcase institution pages, built only from verified rows.

## v1.1.0 (2026-11-19, ET)

Adds cookieless Cloudflare Web Analytics to every page, with a short privacy note on the About page. No cookies and no cross-site tracking.

## v1.0.0 (2026-11-19, ET)

First formally versioned production release of a site that has been live and stable. This baseline covers the current live site, including the mobile-first redesign, the signup fallback, the directory, and the board. Fixes bump the patch number and features bump the minor number. Data publishes are not versioned.

The read-only data server is versioned separately as mcp-v1.0.0 on the mcp-server-src branch.
