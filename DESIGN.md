---
name: Kurooto (public site)
description: A dark folio of old prints, narrated by the machine that lives in it. The front page wakes up, looks at you, and tells you its rules.
colors:
  pitch: "#060606"
  soot: "#161613"
  bone: "#DDD8C8"
  smog: "#AFAD97"
  smog-deep: "#A09E87"
  oxide: "#9E1B10"
  sodium: "#FF9417"
  sodium-hi: "#FFAF4D"
typography:
  wordmark:
    fontFamily: "Fell, Iowan Old Style, Georgia, serif"
    fontSize: "calc((100vw - 2 * margin) / 3.31)"
    fontWeight: 400
    lineHeight: 0.78
    letterSpacing: "-0.035em"
  headline:
    fontFamily: "Fell, Iowan Old Style, Georgia, serif"
    fontSize: "clamp(2.625rem, 1.35rem + 5.1vw, 6rem)"
    fontWeight: 400
    lineHeight: 0.96
    letterSpacing: "-0.015em"
  statement:
    fontFamily: "Fell, Iowan Old Style, Georgia, serif"
    fontSize: "clamp(1.5rem, 1.2rem + 1.1vw, 2.125rem)"
    fontWeight: 400
    lineHeight: 1.2
  body:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(1.0625rem, 1rem + 0.25vw, 1.1875rem)"
    fontWeight: 400
    lineHeight: 1.55
  small:
    fontFamily: "Archivo, Helvetica Neue, Arial, sans-serif"
    fontSize: "clamp(0.875rem, 0.85rem + 0.1vw, 0.9375rem)"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  none: "0"
spacing:
  margin: "clamp(16px, 2.4vw, 32px)"
  section-gap: "clamp(88px, 10.5vw, 160px)"
components:
  button-primary:
    backgroundColor: "{colors.sodium}"
    textColor: "#000000"
    typography: "{typography.body}"
    rounded: "{rounded.none}"
    padding: "16px 26px"
  button-primary-hover:
    backgroundColor: "{colors.sodium-hi}"
    textColor: "#000000"
---

# Design System: Kurooto (public site)

Scope: the front page (`installer/index.html`) and the frame of every other page (`installer/privacy.html`). Shared faces,
colours and the bar are in `docs/media/site/site.css`; the front page's own styles in `home.css`, its behaviour in
`page.js`, the eye in `eye.js`. The dashboard, setup pages and phone app keep their own styles.

## Overview

**Creative North Star: "Something lives here, and it's telling you the rules"**

The page is a folio of public-domain prints with one living thing in it: the eye from Kurooto's own dashboard. It speaks in
the first person. The debt is to old machine-horror stories, turned inside out: where the machine in those lists what it
hates, this one lists what it isn't allowed to do. Unsettling, dry, never cruel, and every line on it is true.

**Key characteristics**
- Black, dirty bone, sick grey-green, oxide red, and one street-lamp orange that's the only way in.
- Found engravings and lithographs, large, tinted to the palette, each credited in the footer.
- The eye watches the pointer; the page opens in the dark and wakes up once per visit.
- Whole fields of flat colour; square corners; no lines, no shadows, no cards.

## Colors

- **Pitch**: the ground, and the ink on light fields.
- **Soot**: the one step up from pitch (the questions, code, table rows on the inner pages).
- **Bone**: the ink on dark fields.
- **Smog / Smog deep**: the light field (its interests, the dial, the tape) and the step inside it. Also the inner pages'
  light theme.
- **Oxide**: behind the rules, multiplied over Piranesi. Nowhere else.
- **Sodium**: what you can press, the lamp in the tower, and the last field. If it's orange, it's a way in.

**The One Lamp Rule.** Sodium never decorates. **The Flat Field Rule.** A section changes the whole field or nothing.

## Typography

**Fell** (IM Fell French Canon by Igino Marini) speaks: the name, headings, statements, the log, the questions.
**Archivo** explains: running text, buttons, tables. Both are SIL OFL and self-hosted (`*-OFL.txt` beside them). The system
monospace appears only in real commands. Headlines are at most two lines at every width; no styled accent word.

## Layout

One pair of equal margins. Twelve columns inside a 1680px wrap; under 900px one column, with its own order (eye, name, line,
what it is, button). Neighbouring sections never share a composition: wordmark over the tape, a full-width print, a log, a
half-print field, a portrait, a pillar between two red walls, a dial, a print beside text, a list of questions, a lit room.

## Elevation & Depth

Flat. The only depth is in the prints and the eye. Steps of tone separate surfaces (smog and smog deep, pitch and soot).

## Shapes

Square corners everywhere. The only curves are the eye, the type and what's in the prints.

## Components

- **The eye** (`eye.js`): the being's own shaders on a small three.js scene, one big eye and seventeen small ones on two
  rings that never cross the pupil. `eye.webp` stands in until it's drawn, without WebGL, and in print.
- **The opening** (`page.js`): it says the day, the hour and the number of cores it can see, opens one eye, finds you, then
  opens the rest. About 13 seconds. Any key, click, scroll or Skip ends it at once; it plays once per visit, never for reduced
  motion; "Wake it again" in the footer replays it. It ends by saying that nothing left the computer, and nothing does.
- **The tape**: what it said, in real five-hole telegraph code (ITA2). Hover, focus or tap reads it.
- **The dial**: Quiet, Normal, MAX. The real numbers per level (from `docs/wiki/user/alive.md`), and the eye opens with them.
- **Buttons**: sodium on pitch, or pitch on the sodium field; square; press scales to 0.97.
- **Entrances**: 24px and a fade, 80ms apart, only for what's about to come into view. Everything is visible by default.
- **Away**: the tab says "Still here."; coming back after 20 seconds, it says how long you were gone.

## Do's and Don'ts

### Do:
- **Do** check every sentence it says against the code and the wiki; change the page when a limit changes.
- **Do** credit each found picture in the footer, and use only public-domain or CC0 ones.
- **Do** keep the page asking no other server for anything (`tests/unit/test_google.py` checks).
- **Do** run the page at 1440, 768 and 390 and with reduced motion before publishing.

### Don't:
- **Don't** quote or name the stories it owes to.
- **Don't** make it threaten, plead or claim to be alive.
- **Don't** add gradients, rules, rounded cards, labels above headings, or a third typeface.
- **Don't** show anyone's real notes, chats or names: the portrait and the night are made up (Sam).
