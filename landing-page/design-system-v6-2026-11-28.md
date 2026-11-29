# DESIGN SYSTEM — v6 Hub Build (loaded and ready, 2026-11-28)
### The v6 builder follows this file. Tokens are locked; components are named from real
### registries (Magic UI, Aceternity UI, 21st.dev) so the builder recreates proven
### designs instead of freehanding generic CSS. Palette = v1's (Adeola's standing preference).

## 1. Tokens (from v1, verified in the v5 restyle)
- bg #f7f8f5 · surface #ffffff · ink #16211a · ink-2 #46544b · line #d8ded2
- red #c8102e (ACCENT ONLY: kickers, underlines, primary CTA)
- green #0c6b34 · green-bright #12934a (all savings numbers)
- yellow #ffc91f (highlights, START HERE pill)
- Store chips: CVS pale pink · Walgreens pale blue · Dollar General pale yellow
- Fonts: Libre Franklin (display + body), Heebo (Hebrew). NO monospace anywhere.

## 2. Type rules (fixes Adeola's complaints: too small, uncentered, bland)
- Base body 18px minimum; chapter body 18–19px; captions never below 14px.
- Banner headline: clamp(40px, 8vw, 72px), CENTERED, tight leading, second line
  carries the soft yellow highlight (v1 treatment).
- Chapter header titles 22–26px; teaser lines 16–17px in ink-2.
- Numbers in receipts/totals: tabular, green, large — they are the heroes.

## 3. Named components (registry → where it goes)
- **Number Ticker** (Magic UI) — receipt totals count up when a chapter opens:
  $151.34 → $43.46 animates. Used in This Week + Proof.
- **Animated Shiny Text** (Magic UI) — the START HERE row's label; subtle glare pan.
- **Shimmer Button** (Magic UI) — the primary Join CTA inside Packages; light
  travels the perimeter. One per page section max.
- **Border Beam** (Magic UI) — a light dot travels the Week Pass card border
  (the entry ramp gets the only beam).
- **Blur Fade** (Magic UI) — staggered entrance for chapter content on open;
  the dopamine "reveal" motion. Fast (≤300ms), never bouncy.
- **Marquee** (Magic UI) — a slow ribbon under the banner: store names + the
  week's keywords. Pauses on hover/touch. (Also the future logo strip.)
- **Magic Card spotlight** (Magic UI) — cursor-follow highlight on What's Inside
  tiles inside their chapter.
- **Text Generate Effect** (Aceternity) — the ease promise line in the banner
  fades in word-by-word on first load only.
- **Moving Border button** (Aceternity) — the "Score a deal" shortcut button.
- **3D Card** (Aceternity) — the receipt graphic in Proof tilts subtly with the
  pointer; on mobile it stays flat. One 3D element per page, maximum.
- **Spring accordion** (Cult UI pattern) — chapters open/close with spring physics,
  ~280ms; chevron rotates; one chapter open at a time; state remembered.

## 4. Imagery (fixes "too few pictures, no logos")
- **Store logo lockups** rendered as crisp vector graphics in brand dress:
  CVS (red heart mark + CVS Pharmacy wordmark), Walgreens (red wordmark),
  Dollar General (yellow/black). Placed: chapter menu rows, store cards,
  marquee ribbon. Nominative use — the products are about these stores.
- **Receipt art**: the generated receipt graphics Adeola already praised stay
  and multiply — one per proof layer, plus the plan-page mock inside What's Inside.
- **Chapter art**: each chapter header row carries a small image/icon tile
  (receipt, shield-check, play button for the scorer, price tag for Packages) —
  no chapter is text-only.
- **The Free Deal chapter** gets a product-style photo slot (deal items) styled
  like the haul photos couponers post — real items, real prices from the plan.

## 5. Motion budget (from the pretty-websites reference rules)
- Light effects (ticker, marquee, blur-fade, shiny text, border beam): fine anywhere.
- Medium effects: ONE per section. Heavy/WebGL spectacle: none on this page.
- Respect prefers-reduced-motion. Nothing auto-plays that the visitor didn't trigger,
  except the marquee and the banner's one-time text reveal.

## 6. What v6 is NOT
- Not the vertical stack. Not v1's palette violated. Not freehand "similar" CSS —
  every animated element above maps to a named, real component design.
- Content, quiz, FAQ, scorer logic, EN/ES/HE toggle + RTL: carried from v5 unchanged
  until the master's answers direct the psychology layer (order, words, framing).

## 7. Sequence of work
1. ✅ This file (design system loaded).
2. ⏳ Master's answers arrive via Adeola → psychology layer (order/words) locked.
3. v6 build: hub structure + this design system + master's calibration.
4. If v6 fails Adeola's bar → v5 (restyled) is the release candidate; no argument.
