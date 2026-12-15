---
name: "Pulse — Calm Precision"
description: "A minimalist, tactile productivity design system combining Linear's crisp structure, Things 3's calm warmth, and Apple Reminders' effortless clarity."
---

## Overview

Pulse is a personal productivity and routine manager built around calm, focused execution. Its visual language pairs warm off-white paper surfaces with near-black typography, hairline structural borders, and a restrained muted sage-green accent. Rather than wrapping every element in heavy cards or loud status badges, Pulse relies on generous whitespace, clean list rhythm, tabular numerals, and subtle state shifts to keep daily routines, tasks, and long-term consistency effortless to scan.

- **Brand Personality:** Calm, deliberate, tactile, uncluttered.
- **Design Style:** Minimalist Modern Utility — inspired by Linear, Things 3, and Apple Reminders.
- **Primary Mode:** Light mode first, with a cohesive deep-neutral dark mode counterpart.

## Colors

The palette anchors on a warm off-white canvas (`#F9FAF6`) and crisp white working surfaces (`#FFFFFF`), paired with near-black ink (`#1A1C1B`) and a muted sage-green primary (`#245341`) that communicates completion and focus without visual noise.

- **Primary & Accent:** Muted forest-sage (`#245341` light / `#A0D1BA` dark) reserved for primary actions, active navigation states, routine completion rings, and progress indicators.
- **Surfaces & Borders:** Tonal warmth (`#F9FAF6` canvas, `#F3F4F1` sidebar/low container, `#FFFFFF` elevated surface) separated by 1px hairline borders (`#E2E3E0` / `#C0C9C2`) instead of drop shadows.
- **Semantic Status:** Overdue tasks and destructive actions use restrained crimson (`#BA1A1A`); medium priority uses warm amber (`#9A6700`). Status colors are never decorative.

```yaml
colors:
  accent: "#3D6B58"
  success: "#245341"
  warning: "#9A6700"
  warning-container: "#FEF3C7"
  on-warning-container: "#78350F"
  border-hairline: "#E4E6E2"
  heatmap-0: "#EDEEEB"
  heatmap-1: "#D0E4D9"
  heatmap-2: "#85B59F"
  heatmap-3: "#52806C"
  heatmap-4: "#245341"
  light:
    primary: "#245341"
    on-primary: "#FFFFFF"
    primary-container: "#3D6B58"
    on-primary-container: "#B8E9D2"
    secondary: "#506259"
    on-secondary: "#FFFFFF"
    secondary-container: "#D0E4D9"
    on-secondary-container: "#162A21"
    tertiary: "#6D3D3B"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#FFDAD8"
    on-tertiary-container: "#4E2423"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#F9FAF6"
    on-background: "#1A1C1B"
    surface: "#F9FAF6"
    surface-dim: "#D9DAD7"
    surface-bright: "#F9FAF6"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F3F4F1"
    surface-container: "#EDEEEB"
    surface-container-high: "#E7E8E5"
    surface-container-highest: "#E2E3E0"
    on-surface: "#1A1C1B"
    surface-variant: "#DCE5DE"
    on-surface-variant: "#414944"
    outline: "#717974"
    outline-variant: "#C0C9C2"
    inverse-surface: "#2E312F"
    inverse-on-surface: "#F0F1EE"
    inverse-primary: "#A0D1BA"
  dark:
    primary: "#A0D1BA"
    on-primary: "#033828"
    primary-container: "#3D6B58"
    on-primary-container: "#B8E9D2"
    secondary: "#B7CBC0"
    on-secondary: "#23342C"
    secondary-container: "#394B42"
    on-secondary-container: "#D3E7DC"
    tertiary: "#F9B6B2"
    on-tertiary: "#4E2423"
    tertiary-container: "#895452"
    on-tertiary-container: "#FFD5D3"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#111412"
    on-background: "#E2E3E0"
    surface: "#111412"
    surface-dim: "#111412"
    surface-bright: "#373A38"
    surface-container-lowest: "#0C0F0D"
    surface-container-low: "#1A1C1B"
    surface-container: "#1E201E"
    surface-container-high: "#282B29"
    surface-container-highest: "#333533"
    on-surface: "#E2E3E0"
    surface-variant: "#414944"
    on-surface-variant: "#C0C9C2"
    outline: "#8A938D"
    outline-variant: "#414944"
    inverse-surface: "#E2E3E0"
    inverse-on-surface: "#2E312F"
    inverse-primary: "#396754"
```

## Typography

Pulse uses **Inter** across headlines and body copy for clean geometric legibility, paired with **Spline Sans Mono** for timestamps, keyboard shortcuts, streak counts, and tabular metrics. All numeric statistics, dates, and percentages use `tabular-nums` for crisp vertical alignment.

```yaml
typography:
  display-lg:
    fontFamily: "Inter"
    fontSize: 36px
    fontWeight: 600
    lineHeight: 42px
    letterSpacing: -0.025em
  display-lg-mobile:
    fontFamily: "Inter"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 34px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: "Inter"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: -0.015em
  title-sm:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: -0.01em
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Inter"
    fontSize: 11px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.02em
  mono-sm:
    fontFamily: "Spline Sans Mono"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop (1440px) uses a fixed 240px left navigation sidebar (`surface-container-low`) and a fluid main canvas (`surface`) with a centered reading/working column (max-width `960px` on list views, `1080px` on analytics). Mobile (~390px) collapses into a single-column layout with a compact sticky top bar, a fixed bottom navigation bar, and a floating quick-add button. Spacing follows a strict 4px/8px grid.

```yaml
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 24px
  2xl: 32px
  3xl: 48px
```

## Elevation & Depth

Pulse avoids heavy drop shadows. Hierarchy is established through subtle tonal surface shifts (`surface` -> `surface-container-lowest`) and 1px hairline borders (`border-hairline`). Only floating modals and the mobile floating action button use a soft, low-opacity ambient shadow.

## Shapes

Corners are crisp and restrained (8px–12px), giving interactive controls and containers a refined, modern feel without pill-shaped excess.

```yaml
rounded:
  sm: 6px
  DEFAULT: 8px
  md: 10px
  lg: 12px
  full: 9999px
```

## Motion & Micro-interaction

Interactions are immediate and tactile. Checkbox completions, hover highlights, and tab switches resolve within 120ms using `ease-out`; modals and drawers enter smoothly over 200ms.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
```

## Voice & Content Strategy

- **Tone:** Quiet, encouraging, direct. Never preachy or overly gamified.
- **Capitalisation:** Sentence case for headings, buttons, and task items; uppercase only for micro-section labels where helpful.
- **Labels:** Action-oriented verbs (`Add task`, `New routine`, `Move to tomorrow`, `Sign in`).
- **Numbers & Dates:** `tabular-nums` everywhere. Dates formatted concisely (`Mon, Dec 14`, `09:00 AM`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Checkbox** → `@components/checkbox.html` — `checkbox-standard`, `checkbox-group`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Modal** → `@components/modal.html` — `modal-standard`, `modal-alert`, `modal-drawer`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`

## Do's and Don'ts

- **Do** use clean list rows with subtle hairline dividers and generous whitespace.
- **Do** keep routines (circular/pill-ring or habit-style check) visually distinct from one-time tasks (rounded-square checkbox).
- **Don't** wrap every list item in a separate bordered card with shadows.
- **Don't** use bright saturated colors, gradients, or decorative illustrations.
