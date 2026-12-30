---
name: frontend
description: Rules that keep a web page working: loading and empty states, phones, layout shift, broken data and the checks before ship. Use when writing or editing a page, component, stylesheet or artifact.
paths: ["**/*.tsx", "**/*.jsx", "**/*.vue", "**/*.svelte", "**/*.css", "**/*.scss", "**/*.html"]
---

# Frontend

These rules make a page work for every person, phone and data set. How it looks comes from the repo's design system or a design skill.

## Feedback on every action

Pick the feedback from what the person waits for.

| Wait | Show |
|---|---|
| A page or section loads | A skeleton the size of the content. Under about 300 ms, show nothing, because a loader that short only flickers. |
| An action whose result decides what happens next (submit, search, login, upload) | A spinner on the control that started it, with `aria-busy` and a second press ignored. The result is announced in a live region. Never a page-wide spinner for a local action. |
| A cheap action a person can undo (like, follow, toggle, reorder) | Update at once, send the request after, and on failure roll back with a visible error. Keep what they typed. |

Never update at once for a payment, a delete, a send that cannot be undone, or a result the person must read to go on.

Every data view also has an empty state (what goes here, plus the one action that fills it), an error next to what failed with a retry (never `window.alert()`), and a way back from every flow.

## Phones

- Put `viewport-fit=cover` in the viewport meta, and pad fixed bars with `env(safe-area-inset-*)`.
- Inputs use 16px text, so iOS does not zoom. Give them `inputmode`, `autocomplete` and `enterkeyhint`.
- An app shell is `100dvh`, a hero is `100svh`. Never `100vh`.
- Tap targets are at least 44px. Hover styles sit inside `@media (hover: hover) and (pointer: fine)`.
- Every grid sets its columns at phone width too (`minmax(0, 1fr)`), and long code scrolls inside its own box. At 360px, `document.documentElement.scrollWidth` equals the viewport width.

## Nothing jumps

- Images and embeds carry `width` and `height` or `aspect-ratio`.
- A late banner, toast or ad overlays the page. It never pushes content down.
- Fonts load with `font-display: swap` and a fallback that matches the metrics (`size-adjust`).
- Numbers that change use `font-variant-numeric: tabular-nums`.

## Break it with real data

Before ship, fill the page with the worst case and fix what breaks: a 60-character name, a 1,000-row list, zero rows, a missing field, a number with 9 digits, a right-to-left name, and a slow network. Long text truncates with `min-width: 0` on the flex child, and the full value shows on hover, focus and tap. A missing field never prints `undefined`, `null` or `NaN`.

## Plumbing

- Colors, spacing, radii and shadows come from tokens. Tints come from one token with `color-mix(in oklab, var(--accent) 12%, transparent)`.
- An inner corner is `calc(var(--radius-outer) - var(--pad))`, so both curves stay parallel.
- z-index comes from a named scale (nav, modal, toast), never `9999`.
- A custom class is never named after a Tailwind utility (`.ring`, `.container`, `.hidden`).
- Entrances use `@starting-style`, or keyframes with only a `from` state and `animation-fill-mode: backwards`. Under `prefers-reduced-motion: reduce`, slides become a short fade.
- The theme sits on one root attribute (`:root[data-theme=dark]`) and every color reads a token under it.
- A sliding indicator takes its first position with no transition: set `data-instant`, place it, read `offsetWidth`, remove the attribute.
- A sticky header changes look from an IntersectionObserver on a 1px marker, never a scroll listener.
- `<details>` opens to its natural height with `interpolate-size: allow-keywords` and a `block-size` transition on `::details-content`. Browsers without them snap open, which is fine.
- A closing sheet hides with `transition: opacity .22s, visibility 0s linear .22s`, and a closed panel gets `inert`.
- A component that needs a browser value or the resolved theme never sets a `mounted` flag in an effect. Use CSS first, then in React `useSyncExternalStore` with a server snapshot, so the server and client render match.
- Derive a value during render instead of copying it into state in an effect. Reset a form or dialog with a `key`.
- In React Server Components, `"use client"` goes on the deepest leaf that needs it.
- A clickable card uses a stretched link: the card is `position: relative`, the link covers it with `position: absolute; inset: 0`, and the buttons inside sit above the link with their own `position: relative` and a higher `z-index`. Never an `<a>` around the whole card.
- Search-as-you-type debounces near 250 ms, closes on a `pointerdown` outside, moves with arrow keys, commits on Enter, closes on Escape, and reopens on focus when results exist.
- Before you add a component, search the repo for one that does the same job.

## Before you ship a page

Run these when a whole page is new or redesigned. A one-component edit skips them.

- Landmarks (`nav`, `main`, `section`) and a skip link. Every image has a real `alt`, or `alt=""` when it is decoration.
- Public pages have `<title>`, a meta description, `og:image`, a favicon and a custom 404. No `href="#"`.
- The nav marks the current page. Forms validate next to the field, after the person leaves it.
- A form opens clean: no `0.00`, red warnings or negative totals before anything is typed.
- Each fact shows once per screen, and each thing has one name across every label, hint and toast. Rare fields go under "More options".
- The footer has the legal links.
- Every import is in the dependency file.
- A redesign keeps URL slugs, anchor ids, form field names, analytics ids, meta titles, structured data and OG cards, unless the user says to change them.

Run `ks screens <url or file>` and read the screenshots in light and dark. Done when it lists no sideways scroll, no page errors and no console errors.
