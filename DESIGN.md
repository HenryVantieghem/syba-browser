# SYBA Browser design system

SYBA Browser uses Ardia's design system. Every size, control, layout and movement below is Ardia's, and so is every color
except SYBA's blue
([source](https://github.com/ardia-browser/ardia/tree/8b25755537f6e9850031542a9ea399ede35983c3/.agents/skills/ardia-design-system)).
SYBA adds its name, its icon, a white start with its blue, two fixes on the setup screens and its own pages for warnings and sign-in,
and nothing else.

`tests/same-design.sh <branded checkout>` proves it: it fails when a shared control, color, spacing, type, motion or sidebar
file differs from Ardia's in anything but the product's name and the blue listed in `tests/syba-blue.txt`.

## What is SYBA's

| Part | Choice |
|---|---|
| App icon | Ardia's glass plate, light, size (824 of 1024) and shadow, with SYBA's word in place of the ridge and sun. Dark mode has a near-black plate. `brand/make_icons.py` draws all of them |
| Name | SYBA in menus, pages and the address field. Never "Ardia", "Shield" or "extension" |
| First look | Light and white: `appearance` starts at Light, the first profile is Neutral, and pages don't tint the sidebar |
| Blue | The logo's word is `#007BFF`. The New Tab wordmark, on the white profile, is `#0066FF`. Accent, setup choices, Go and Continue are `#0066FF`, hover `#0052CC`, pressed `#0047B3`, with white text; in dark mode `#81A8FD` with black text. A profile with another color keeps Ardia's tint |
| Addresses | Built-in pages read `syba://`. The code keeps `ardia://` inside |
| Warning page | Says what was stopped and why, in plain words. The strongest button leads away from the danger |
| Setup screens | A tile that stands for two browsers shows both icons (Brave or Edge). Quiet labels use tab text, not secondary |
| AI agents | Settings › General › Protection has one row, "Keep AI agents away from sensitive sites", with Ardia's switch and explanation. When it stops a program, Ardia's own notice says which site was the reason |
| Sites without encryption | The engine's full-page warning, never a blank page |
| iPhone | Ardia's iPhone app. It starts in Blue instead of Plum, and on that color buttons are `#0066FF` with white text, or `#81A8FD` with black text in dark mode. The stopped page has a red mark, says what and why, and Back to Safety is its only filled button |

## Principles

1. **The page comes first.** Browser parts stay calm and sit back.
2. **One control per job.** Buttons, menus, lists, fields and dialogs come from `crates/ardia-ui/src/primitives/`. Pick a
   variant; a call site may add size, flex, margin and position only.
3. **One place for values.** Colors come from `Palette`, sizes from `ardia_theme::tokens`. No raw values in a view.
4. **Glass is for floating things.** Menus, popovers, the command bar and dialogs. Never glass on glass, never on pages,
   list rows or tooltips.
5. **Glass off is a finished look too.** Solid surfaces, crisp hairlines, quiet shadows. The same goes for Reduce Transparency,
   Increase Contrast and Windows.
6. **Frequent actions are instant.** No bounce on tabs, menus or the command bar.

## Layers

| Layer | Holds | Material | Depth |
|---|---|---|---|
| 0 Window | Sidebar ground, tab strip | Profile color, subtle grain | None |
| 1 Page | Websites, Settings, History, Downloads | Always solid | Hairline |
| 2 Controls | Selected tab, pinned tiles, toolbar, address field | Soft washes | Hairline or a slight lift |
| 3 Floating | Menus, popovers, command bar, dialogs, toasts | One sheet of glass, or solid with glass off | Hairline and one shadow |

## Light colors

| Role | Value |
|---|---|
| Text, tab text, secondary, tertiary | black at 100%, 68%, 50%, 35% |
| Icon, disabled icon | black at 78%, 30% |
| Panel, field, button | `#FFFFFF`; button hover `#F7F7F7`, pressed `#EBEBEB` |
| Row hover, row selected | black at 5%, `rgba(15,24,44,.08)` |
| Border, divider | black at 14%, 9% |
| Accent, form accent | `#0066FF`, `#007AFF` (pressed `#0060D0`) |
| Go button | `#0066FF`, hover `#0052CC`, pressed `#0047B3` |
| Destructive, warning, success | `#FF3B30`, `#FF9500`, `#34C759` |

Dark values are in `crates/ardia-theme/src/tokens.rs`. Ardia's rule is at least 4.5:1 for text and 3:1 for controls. Its light
secondary text misses that: 3.8 to 4.0:1 on the setup screens. Use tab text (about 7:1) where a label has to be read.

## Sizes

| Scale | Values in points |
|---|---|
| Spacing | 2, 4, 6, 8, 10, 12, 16, 20, 24, 32 |
| Corners | mark 4, control 8, tab row and pinned tile 10, card and menu 12, dialog and large panel 16, pill half its height. Nested: outer minus inset |
| Type | 9, 10, 11, 12, **13 for normal text**, 15, 17, 22, 26. System font; monospace for addresses and codes only |
| Icon buttons | 20, 22, 24, 26, toolbar 30 |
| Popover width | 300, 340, 360 |
| Dialog width | 320, 420, 440, 480, 560 |

## Shadows

| Use | Offset, blur | Strength in light, dark |
|---|---|---|
| Menus, popovers, toasts | 8, 18 | .16, .45 |
| Dialogs, command bar | 10, 24 | .18, .50 |
| Floating sidebar | 6, 20 | .18, .50 |
| Tooltips, small page buttons | 1, 4 | .08, .15 |

## Motion

| Movement | Time |
|---|---|
| Hover in, out | 50 ms, 200 ms |
| Command bar opens | 140 ms |
| Sidebar slides in | 150 ms, ease out |
| Hover card | waits 800 ms, fades 100 ms |
| Steps to choose from | 100, 150, 250, 400 ms |

Reduce Motion replaces movement with a fade or nothing.

## Changing something

Change `brand/apply.py` or `overlay/`, never a copy of Ardia. Then look at the real app in light, dark, glass off and a small
window, on Mac and Windows, and run `tests/same-design.sh`.
