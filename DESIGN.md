# SAMANVAY design system

This file is the single source of truth for every visual decision in the console.
Every UI file must conform to it. The `check:design` lint gate (`npm run check:design`)
enforces the machine-checkable subset. When a rule here and a rule in the spec
conflict on anything visual, this file wins (overrides listed in section 8).

---

## 1. Concept

An architectural model of the city on a planner's table. The city round the mission is
white and grey, the mission area is slate blue, and the interface is neutral with one
calm blue. Strong colour appears only where it means something: fire, survivors, risk,
and an open question to the commander. If a colour does not carry meaning, it goes.

The first screen says what this is in one line, shows the chosen area, and starts a
mission with one button. No marketing copy, login, settings page or about page.

(Changed twice on 24 December 2026. A deep blue city with marigold buttons was tried first
and dropped because it looked like a game and not like a professional tool. Before that the console was a flat grey instrument with
small type. It was exact, but nothing stood out and a newcomer could not tell what it was.)

---

## 2. Typography

Two families in the console, self-hosted via `@fontsource`:

- **IBM Plex Sans** (400, 500, 600) — labels and prose
- **IBM Plex Mono** (400, 500) — hashes, commits and code only (class `code`). Numbers are
  Plex Sans with tabular figures (class `figure`)

The case study adds **IBM Plex Serif** for its body text, and nowhere else.

### Banned families

Inter, Roboto, Arial, system-ui (as a visible face), Poppins, DM Sans,
Space Grotesk, Outfit, Plus Jakarta Sans, Geist, Montserrat, Manrope,
and any serif display face used for flair.

### Type scale (px)

13 / 15 / 17 / 22 / 32 / 46. Body is 15. Nothing below 12, and that only in charts.
46 is for the headline of a screen: the first screen, the debrief, the results.
Mission figures are 32 semibold.

### Rules

- `font-variant-numeric: tabular-nums` on all figures
- Sentence case everywhere. No Title Case headings. No ALL-CAPS eyebrow labels
- Letter-spacing: 0 to 0.01 em. No wide tracking
- No gradient text, no text shadow, no stroke text
- Line height: 1.4 prose, 1.25 tables and logs
- Real glyphs for units: multiply sign is ×, minus is −, degree is °.
  No em dashes in UI copy
- If `@fontsource/ibm-plex-sans-devanagari` renders cleanly, show `समन्वय`
  beside the wordmark in `ink-3`; if not, omit it

---

## 3. Colour

Defined as CSS custom properties and Tailwind theme values. The Tailwind palette
is **replaced** (`theme.colors`, not `theme.extend.colors`) so default palette
classes cannot be used.

### 3.1 Interface

The light theme is the default. The dark theme is graphite, for a dim room. A text link in
the header changes it, for the console, the map and the case study. It is held in memory only.

| Token | Light | Dark | Use |
|---|---|---|---|
| `ground` | `#f4f5f7` | `#16191d` | App background |
| `surface` | `#ffffff` | `#1c2025` | Panel background |
| `surface-raised` | `#e9ecf0` | `#282d34` | Chosen row, buttons |
| `rule` | `#d9dde2` | `#343a42` | 1 px dividers |
| `rule-strong` | `#87919c` | `#5b6570` | Outlines |
| `ink` | `#14181d` | `#f3f4f6` | Primary text |
| `ink-2` | `#414a54` | `#c0c6ce` | Secondary text |
| `ink-3` | `#5b6570` | `#9ca4ae` | Tertiary, disabled |
| `accent` | `#1f5fa8` | `#6fa8e8` | Selection, focus, SAMANVAY in charts, planned routes in preview |
| `action` | `#1f5fa8` | `#2f6cb3` | Fill of the one main button on a screen, with white text |
| `attention` | `#8f5600` | `#e6ae48` | Amber. An open question to the commander, or an unsettled report |
| `fact` | `#1b6b43` | `#6cc698` | FACT tag, passed, aided |
| `policy` | `#3f5b7a` | `#a9bcd2` | POLICY tag |
| `safety` | `#b0301b` | `#f28570` | SAFETY tag, shield, no-fly, low battery, lost |

### 3.2 Agents

| Agent | Light | Dark |
|---|---|---|
| scout-1 | `#1f5fa8` | `#6fa8e8` |
| scout-2 | `#0e6f68` | `#62c2bc` |
| cargo-1 | `#735600` | `#d8c98c` |
| rover-1 | `#a03c1c` | `#e09f84` |
| relay-1 | `#3f4a56` | `#cdd3da` |

### 3.3 Map

The map has one palette for each theme, both in `src/map/palette.ts`, and nothing on the map
takes a colour from anywhere else. In the light theme the surrounding city is white and the
mission area slate blue. In the dark theme the city is graphite and the mission area pale
grey. In both, belief and unsettled reports are amber, fire is orange, confirmed survivors
and the limit for drones are red, aided survivors are green, rubble is brown.

### 3.4 Banned colours

- Any purple, violet, indigo, fuchsia, magenta, blue-violet (hue 250 to 330 deg
  at saturation above 15%)
- Any neon or high-saturation glow: cyan `#00FFFF` family, lime `#39FF14` family,
  hot pink, electric blue (HSL saturation above 85% with lightness 45 to 65%).
- Pure `#000000` backgrounds
- Pure `#FFFFFF` text on dark, except on the main button
- No gradients in the interface (backgrounds, buttons, borders, charts). On the map, light
  falls on buildings and smoke has soft edges, because that is what they look like
- No glow, bloom, or coloured shadows in the interface

---

## 4. Shape and depth

- **`border-radius: 0` everywhere.** Panels, buttons, inputs, selects, tooltips,
  dialogs, scrollbars, tags, focus rings, progress bars, toggles, checkboxes,
  the escalation modal, log rows, the canvas frame. Tailwind config zeroes every
  radius. The lint gate enforces it. Style `<input type="range">`, scrollbars
  and form controls explicitly so browser defaults do not bring corners back
- **No shadows in the interface.** (Blocks on the map throw a shade, section 6.) Depth comes from a 1 px rule and a one-step tonal change.
  The escalation dialog uses a 1 px `rule-strong` outline over a flat scrim
- No glass, blur, translucency on chrome, frosted panels
- No pills, avatars, circular badges, round status dots in interface chrome.
  Status is a short text word in colour or a small filled square. (Circles that
  encode data on the map — radio-range rings — are geometry, not decoration.
  Agent markers are not circles)
- No decorative backgrounds: no grids, dots, noise, blobs, vignette
- A 4 px bar on the left marks the chosen row (blue) and the question to the commander (amber).
  Nothing else gets a coloured side
- Line weights: 1 px for rules, 2 px for emphasis and active routes. Snap to
  the device pixel grid

---

## 5. Layout

Single fixed-viewport application with no page scroll. Built for a projector.

### 5.1 Header (56 px)

Left: wordmark, `समन्वय`, and the stages. Right: where it runs, area and seed, clock,
play, speed, end, link, keys, theme. All text. Below 1500 px the area goes, below 1340 px
the source too.

### 5.2 Mission figures (72 px)

Six equal columns, label above a large figure: expected aid, survivors aided, rescues at
risk, time to infeasibility, escalations, agents out of action. One ruled band, no cards.

### 5.3 Body

The map takes all the width that the right column (32 %, 420 to 600 px) leaves. View
buttons, wind and layers lie on the map in solid blocks in its corners. Right column:
agents, Foresight, log, radio. It must work at 1280 × 720 and look best at 1536 × 730 and up.

### 5.4 First screen

Left third: the headline, one sentence, the four disasters as rows, area and seed, then
"Start this mission" and "Take the tour". Orders, policy and the rival are folded below.
Right: the chosen area in 3D, turning slowly until somebody touches it, with what is known
and the five agents. Choosing another disaster or area shows it at once.

Pressing start is the go-ahead for an order that was understood in full. If any part was
not understood, nothing starts: the text comes back with that part named, and the button
says "Start without that part". While the planner loads, the same headline stands beside a
still of the city (`public/city.webp`).

### 5.5 Event injection

A single ruled row of text buttons along the bottom edge, with the agent they
apply to, the closed-zone tool and the policy presets. Each
shows its `origin` tag semantics (injected) in the log afterward.

### 5.6 Escalation dialog (C5)

Square-cornered panel over the right zone. The map stays visible and shows the
routes of the marked plan. Contents: Pareto plot, one row per option (not a card)
stating what it trades, countdown to default, default marked, two actions.
Keyboard: arrow keys move between options, Enter selects.

### 5.7 After-action report (C7)

The Review stage, open once a mission has ended. It is the only place where the
true survivor positions are shown.

Results are part of the same stage and open without a mission: targets with met or
missed, differences with intervals per disaster, then everything where SAMANVAY is behind.

### 5.8 Agent roster (C2)

A table with five rows (not cards): identifier, type symbol, link state,
battery bar with reserve tick, current task, lease countdown when silent.
Row height 50 px. Selecting a row highlights its route on the map.

### 5.9 Spacing

4 px base unit. Rhythm is deliberately unequal: 4 and 8 px inside a group,
16 and 24 px between groups, rules instead of padding where possible. Do not
apply one uniform padding value to every container. Do not centre things that
are not centred by their nature. Left-align labels, right-align numbers.

### 5.10 Compare

Two 3D maps side by side (flat maps with one click), each under the same six counters, and
one chart of aid achieved below. SAMANVAY is a solid blue line, the rival a dashed grey one. The text
says that one mission is an example and not evidence.

### 5.11 Walkthrough and scenario lab

The walkthrough is one strip under the header: step, two sentences, Back, Next,
Leave. It never covers the console. The lab takes the left column of the first screen, and the map becomes a large flat plate to click on.
What is placed there is labelled as the truth of the simulation.

### 5.12 Phones

Under 900 px the console shows a recorded mission in 3D, read only, and says so.

### 5.13 Case study

The only page outside the console, at `/case-study/`. It scrolls. Body text in
Plex Serif at 18 px in a column of about 68 characters, headings and figures in
Plex Sans, figures wider than the text. Eight figures, each of which runs the
planner. No opening banner, no feature grid, no buttons that ask for something.

---

## 6. Map (C1)

Two renderers with the same colours: a 3D view on the offline map of Mumbai, and a flat plate
on one `<canvas>`, which is used when WebGL 2 is missing.

3D view:

- Drones and the rover are simple models built in code (`src/map/models.ts`), with turning
  rotors, a cone for what a scout sees, a line down to the ground and the way they came
- Buildings have their mapped outline and height. A part known to have fallen lowers and
  recolours them, and rubble is drawn as heaps
- Survivors stand on tall beacons: amber for a report, red when confirmed, green when aided
- Fire flickers and smoke drifts. They show the planner's smoke values and nothing more
- Labels are names on solid blocks. Agents parked side by side alternate in height
- Blocks throw a shade on the ground, drawn once into a picture (`src/map/shade.ts`). The sun is in
  the south-west for the shade and for the lit walls
- The earthquake at night has a dark map in both themes, with lit windows and warm searchlights.
  Which windows are lit is decoration and says nothing about the mission

### 6.0 Movement

Everything that moves shows something the planner has said (`src/map/motion.ts`), and nothing moves
for show in the interface round the map.

| Movement | What it says |
|---|---|
| Dots along a route | Where the agent will go, and which way |
| Dots along a radio link | This link is up |
| A line over the ground below a scout | The square it is looking at |
| Streaks over the area | Direction and strength of the wind |
| A ring round a red beacon | This person was found and still waits |
| One amber, red or green ring | A new report, a confirmed survivor, aid delivered |
| A falling kit | A drone delivered, not the rover |
| Rings from a cell, blocks that sink | An aftershock, and what the agents then report as fallen |

The camera flies in when a map opens. `Orbit` turns slowly and stops at a touch. `Follow agent`
flies behind the chosen agent. Movement in the interface is short: a figure that changed is blue
for a second, a chart grows from its axis, the question slides in.

Agents move with every picture of the screen, up to 60 a second. Smoke, wind and light are drawn 30
times. When a computer is late too often the map goes to 30, 20, then 10 without wind and glints,
then it stands still. After ten good seconds it tries the faster pace again, three times at most. With reduced
motion nothing moves at all. No layer uses the transitions of deck.gl: they make the graphics card
stop and send data back, many times a second.

Labels never cover each other. The one nearest to the viewer keeps its place and the others slide up
(`src/map/labels.ts`). A list shows a time only where it changes, as a timetable does.

### 6.1 Terrain

Flat filled cells with 1 px hairlines between road and block where helpful.
No textures, no outlines on every cell.

### 6.2 Agent symbols (canvas path calls)

Allowed symbol set (drawn by code, no external images):

| Agent type | Symbol | Label |
|---|---|---|
| scout | upward triangle | `S1`, `S2` |
| cargo | square with centre cross | `C1` |
| rover | diamond | `R1` |
| relay | hexagon outline | `X1` |
| base | square outline with fill | `BS` |

Each carries a two-character label and an altitude-band tick. No circles for
agents. No emoji, no external icon images, no sprite sheets.

### 6.3 Overlays

- Radio links: 1 px `ink-3`, dashed and `safety`-tinted when broken
- Routes: 2 px dashed per-agent colour
- Re-plan ghost: old route at low alpha for 3 seconds
- Detections: small squares; confirmed survivor = filled square with urgency
  label in Plex Mono (`S1 crit`). False alarm = struck-through label
- Plume: solid current outline, dashed forecast outline
- Belief: single-hue ramp on the flat plate, thin contour lines in 3D so that belief
  is never mistaken for rubble
- Scale bar and north indicator (`N` text + line)
- Attribution: `© OpenStreetMap contributors (ODbL)` in 12 px `ink-3`,
  lower-left corner, when the OSM map is in use

### 6.4 Layer toggles

Text controls in the lower right corner of the map: Belief, Smoke, Forecast, Radio, Routes.
On is shown by a raised fill and a blue line below, not by icons.

### 6.5 Hover readout

Coordinates and cell values in Plex Mono, flat readout. No tooltip bubble with
a tail, no rounded callout.

---

## 7. Charts

Foresight distributions (C3), Pareto plot (C5), comms VoI bars (C6), evidence
charts (C7). All follow the dataviz discipline:

- Direct labels instead of legends where possible
- No chart junk, no 3-D, no gradient fills, no rounded bars, no animated draw-in
- Square-ended bars, 1 px axes in `rule-strong`
- Tick labels in Plex Sans with tabular figures, 12 px or larger
- Confidence intervals as plain whiskers
- Tag colours used semantically (FACT result = `fact`, VALUE = `attention`),
  never as decoration
- Data from live FORECAST and registry messages, never from front-end constants

---

## 8. Spec overrides

| Spec says | This design uses instead |
|---|---|
| C4 colours POLICY purple | `policy` slate `#3F5B7A` |
| C2 "agent cards" | Five-row agent table |
| Tailwind defaults, `rounded` utilities | Palette replaced, radius zeroed, shadow zeroed |
| Framer Motion for dialog/log transitions | CSS only (section 9) |
| "Agents (icons with band badge)" | Canvas-drawn symbols from section 6.2 |
| "Event ripples" | Expanding square outline, 600 ms |
| Mission map "node icons" | Code-drawn symbols only |
| LLM-based mission parser | Grammar parser only (no LLM) |
| Ghost futures as 64 paths | The routes of the marked plan, and a red cross where a future loses an agent. Agents keep to their routes, so 64 paths would lie on top of each other |

---

## 9. Motion

Motion is functional and short.

### Permitted

- Re-plan ghost fade (3 s)
- Event marker: expanding square outline, fade over 600 ms
- Escalation countdown
- 120 ms colour change on row/toggle state
- 220 ms: the question slides in from the right, because it is the one thing that must be noticed
- Smoke, fire, rotors and the slow turn of the first screen (section 6)

### Banned

- Entrance animations, fade-up on mount, staggered lists
- Parallax, hover lift, `scale` on hover, springs, bounce
- Pulsing indicators, shimmer skeletons
- Animated number count-ups (numbers change instantly)

### Implementation

- Easing: `cubic-bezier(0.2, 0, 0, 1)`. No `ease-in-out`
- No `transition: all` or `transition-all`
- `prefers-reduced-motion` disables every animation except the countdown

---

## 10. SVG allowlist

The only `<svg>` elements permitted in components are data charts rendered by
Recharts and d3, or drawn by hand in a file with `chart` in its name. No decorative SVG, no icons, no illustrations, no logo marks.

---

## 11. Copy rules

Every visible string must be one of: a spec-defined term, a unit, a number,
an identifier, or text generated from a `DecisionRecord` template.

### Style

- Plain, specific, short. Sentence case
- No exclamation marks. No em dashes. No rhetorical questions

### Banned words

seamless, seamlessly, elevate, unlock, unleash, empower, supercharge,
revolutionary, revolutionize, next-gen, cutting-edge, state-of-the-art,
game-changing, effortless, intuitive, robust, leverage, delve, harness,
streamline, "powered by AI", "AI-powered" (except quoting the problem statement
title in the report), "smart", "insights", "dashboard", "mission control center",
"command center", "welcome", "get started", "lorem", "placeholder",
"coming soon", "oops", "something went wrong"

### Error copy

State what failed and what the operator can do:
`Link to scout-2 lost 14:32. Task search-C2 held under lease until 14:55.`

### Empty states

Factual: `No escalations`, `No detections`, `Awaiting mission`.

---

## 12. Anti-vibe-coding ban list (comprehensive)

Everything in sections 3–4 of the build prompt, consolidated. The lint gate
checks the machine-readable subset; the rest are enforced by code review.

### Already covered above

- Rounded corners (section 4)
- Shadows (section 4)
- Purple / neon accents (section 3.4)
- Icons, emoji, decorative SVG (section 10)
- Sidebar, tabs, multi-page navigation (section 5)
- Three-card / stat-tile layouts (section 5)
- Gradients (section 3.4)
- Glass / blur / translucency (section 4)

### Additional tells (all banned)

- Gradient text, glowing buttons, blurred blobs behind content
- Thick coloured border on one side of a card
- Pulsing green "Live" dots, "New" pills, "Beta" badges, status pills
- Wide-tracked uppercase eyebrow labels
- Icon glyphs inside tinted squares; emoji as bullets
- Icon libraries of any kind (Lucide, Heroicons, Phosphor, Font Awesome, Radix
  icons, Tabler, react-icons)
- Burger menus
- `animate-pulse`, `animate-bounce`, `animate-ping`
- "Trusted by" logo rows, testimonials, pricing, footer with fake links
- Dashboard cliches: sidebar with Home/Analytics/Settings, top bar with
  avatar and bell, search field that searches nothing, "Welcome back"
- Fake metrics (`+12%` arrows, `99.9% uptime`, sparklines, "John Doe")
- Default Tailwind / shadcn styling (zinc/slate greys, indigo focus rings,
  `ring-2 ring-offset-2`)
- Inter showing through, system-ui visible
- Uniform padding on every container
- Fade-up on scroll, staggered entrance, hover scale, skeleton shimmer
- Toast notifications for log events
- Tutorial comments, TODO, console.log, utils2, magic numbers, unused imports
- LLM references in the UI, and LLM provider clients in any dependency list
- Scaffold residue: Vite logo, vite.svg, "Vite + React", counter, default README
