# Desktop visual identity

The native GTK interface uses a consistent Nigeria-first visual system without depending on downloaded fonts, browser frameworks, a GPU or additional runtime packages.

- Deep evergreen navigation and header; original brass / evergreen vector monogram.
- Warm off-white workspace; white overview cards, deep green net-movement card and amber review queue.
- A distinct welcome state and compact import settings; review-only controls appear once a file has been previewed. Input changes invalidate the reviewed snapshot. The sidebar can be collapsed to gain table space.
- Dense transaction table with aligned amounts, explicit currency, textual review badges (never color alone), search and filtered views. The detail toggle reveals source time, original worksheet row, duplicate and balance fields when applicable. The selected row inspector links the review reason to its source location.
- Export all, totals and issue-only actions remain separate. A view filter never changes the full export.
- One window, one sidebar, five persistent module panels. Switching modules retains the in-memory preview and fields. Back to statement restores its filter and selected evidence. Export buttons show their actual row counts, never silently converts wallet candidate movements into posted statement transactions.
- Statement workflow actions: Import → Review → Check issues → Export. Controls are enabled based on preview state. Export options never silently apply the view filter.
- Wallet review has the same compact settings, search and filter, metrics, source inspector and explicit all-row export.
- Spreadsheet extraction retains worksheet-row trace and provides an explicit Review exported CSV action after saving a new file. Mapping and currency still require confirmation. Replacing an open reviewed statement requires consent; cancellation keeps both previews.
- Ctrl+1 through Ctrl+7 navigate import, review, issues, spreadsheet, wallet, comparison and journal. Ctrl+K opens a searchable action palette; Ctrl+B toggles navigation; Ctrl+E routes export to the active module. No private data is persisted by navigation.
- Design reference: [T3 Code's public thread/sidebar guide](https://t3.codes/docs/thread-sidebar) and [keyboard focus guide](https://t3.codes/docs/keyboard-focus). We adopted persistent grouped navigation, contextual tools and keyboard-first shortcuts, rather than copying source code, branding or private project contents.

The screenshots below are captures of the actual UI with fictional data only, at the Linux Mint laptop's 1280×800 display/work area. They contain no personal data. The first-use and review views fit the available desktop; compact and details modes plus sidebar visibility are exercised by the GUI smoke.

Accessibility labels, keyboard controls, non-color review labels and togglable navigation are included. Full screen-reader and high-contrast theme testing, Windows and mobile GUI testing remain outstanding.

![Welcome state](screenshots/welcome.png)

![Review queue, source evidence and summary cards](screenshots/review.png)

![Spreadsheet extraction with worksheet evidence](screenshots/spreadsheet.png)

![Wallet transfer review, withheld filter and evidence](screenshots/wallet.png)

Use `python3 tests/gui_visual_smoke.py` on an active GTK Linux desktop to test navigation, source inspector, responsive states and module connections.

Comparison shares the sidebar and active-module export routing, using explicit memory-only captures of reviewed statements. See [product roadmap](product-roadmap.md).

The review journal includes explicit annotations, source evidence, save/restore, and evidence ZIP creation/verification. It does not change transactions, flags or totals. See the [README](../README.md) for privacy and verification limits.

## Consolidated navigation

The rail now shows five destinations: Statement workspace, Compare & reconcile, Review journal, Spreadsheet import and Wallet transfers. Import, issues and export belong to the statement workflow instead of duplicating sidebar entries. The statement step header communicates current task and full export count; journal restore/pack creation/verification are grouped under Evidence actions. Compare & reconcile has Exact comparison / Match suggestions tabs, with contextual export routing. Compact secondary metric cards and fixed rail width keep views stable on the laptop. Find actions and privacy guidance remain accessible at the bottom. Ctrl+1–7 still reach the same workflow actions.

![Match suggestions](screenshots/suggestions.png)


## Desktop polish and contextual review handoff

- A focused welcome state replaces the initially expanded format form. Choose a statement, try a fictional example, or open document import directly. Source-specific settings become available after selection; import rules are still explicit.
- Refined evergreen navigation, muted mint surfaces, more consistent net-value cards, clear textual review warning and a visible keyboard focus outline. Filtered-empty state hides unrelated welcome actions while preserving the complete snapshot.
- Export popover groups normalized transactions, review reports, and downstream import without adding a new persistent navigation destination.
- The transaction inspector now opens the exact selected source row in the Review journal. The journal's selected-row lens is distinct from all rows or source flags; switching snapshots preserves the existing explicit confirmation and no annotations are automatically made.
- Compact analytics layout and a draggable divider allocate more working area to the source evidence. The actual fixture window decreased from 1232 × 791 pixels (before) to 1232 × 753 pixels (after); the final window fits the tested 1280 × 800 desktop. This is measured on the current GTK/Linux Mint setup, not a guarantee for all displays.
- Actual before/after screenshots were captured from the application with synthetic data alone. The public-facing screenshots below show the updated layout; full high-contrast and screen-reader testing remains outstanding.

![Direct source-row journal navigation](screenshots/journal-focused.png)

![Compact, resizable monthly insights](screenshots/insights-monthly.png)

Run `python3 tests/gui_ux_smoke.py` in an active graphical Linux session to verify onboarding, filtered empty state, textual warnings, selected-row handoff and annotation preservation.
