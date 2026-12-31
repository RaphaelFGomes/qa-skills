# Manual checks

What a person checks by hand. The report lists, per audit, the success criteria no automated rule
covered; this file says how to check them, grouped by the way you test, so one pass covers several
criteria. A criterion the report shows as "No issues found by automated checks" still needs the
same human check: the rules behind it see only part of it (see [wcag-map.md](wcag-map.md)).

You need: a keyboard; a screen reader (VoiceOver on macOS and iOS, NVDA or JAWS on Windows,
TalkBack on Android); the browser's zoom and responsive design mode; a colour picker that reports
WCAG contrast ratios. Check every page and state in the audit, in the states users actually see
(errors shown, menus open, dialogs open).

## Keyboard

Put the mouse away. Start at the top of the page and use Tab, Shift+Tab, Enter, Space, the arrow
keys and Esc.

- **2.1.1 Keyboard**: every link, button, field, menu, tab, slider and custom widget can be reached
  and operated. Nothing needs a mouse, a hover or a timed key press.
- **2.1.2 No Keyboard Trap**: focus can always move on, out of menus, dialogs, editors and embedded
  frames. Where Esc is the way out, it works and is standard or explained.
- **2.1.4 Character Key Shortcuts**: if pressing a single letter, number or symbol does something,
  the shortcut can be turned off or remapped, or works only while its control has focus.
- **2.4.3 Focus Order**: focus follows the reading order. A dialog takes focus when it opens and
  gives it back to the control that opened it when it closes.
- **2.4.7 Focus Visible**: you can always see where focus is, with enough contrast to spot it.
- **2.4.11 Focus Not Obscured (Minimum)**: sticky headers, footers, cookie banners and chat buttons
  never cover the focused element entirely.
- **3.2.1 On Focus**: moving focus alone never submits a form, opens a window or moves you to
  another page.

## Screen reader

Turn the screen reader on, read the page from the top, then move by headings, landmarks, links
and form fields.

- **1.1.1 Non-text Content**: each meaningful image, icon and chart is announced with what it
  conveys. Decorative images are silent.
- **1.3.1 Info and Relationships**: headings, lists, tables (with their headers), groups of fields
  and labels are announced the way they look.
- **1.3.2 Meaningful Sequence**: the reading order keeps the meaning (columns, cards, dialogs).
- **2.4.4 Link Purpose (In Context)**: each link's purpose is clear from its text or its sentence.
- **2.4.6 Headings and Labels**: headings and labels describe their topic or purpose.
- **2.5.3 Label in Name**: a control's spoken name contains its visible label (speech input users
  say what they see).
- **3.1.2 Language of Parts**: passages in another language are read with that language's voice.
- **4.1.2 Name, Role, Value**: custom controls announce a name, a role and their state (expanded,
  selected, checked, pressed), and the state changes are announced.
- **4.1.3 Status Messages**: messages such as "Saved", "3 results" or an error summary are
  announced without moving focus.

## Zoom, reflow and spacing

- **1.4.4 Resize Text**: at 200% browser zoom, all text grows and nothing is cut off, overlapping or
  lost.
- **1.4.10 Reflow**: at 400% zoom on a 1280 px wide window, or a 320 px wide viewport, reading needs
  no sideways scrolling. Data tables, maps and diagrams may scroll.
- **1.4.12 Text Spacing**: with these styles added in the browser's developer tools, nothing is cut
  off or overlaps:

  ```css
  * { line-height: 1.5 !important; letter-spacing: 0.12em !important; word-spacing: 0.16em !important; }
  p { margin-bottom: 2em !important; }
  ```

- **1.3.4 Orientation**: the content works in portrait and in landscape (rotate the device or the
  responsive design mode), unless one orientation is essential.

## Colour and contrast

- **1.4.1 Use of Color**: colour is never the only way to tell something: errors, required fields,
  links inside text (underlined, or 3:1 against the text around them plus a visible cue on hover
  and focus), chart series, status.
- **1.4.3 Contrast (Minimum)**: text over images and gradients, text in states the scan did not see
  (hover, focus, error messages), and text in images: 4.5:1, or 3:1 for large text. Disabled
  controls and logos are exempt.
- **1.4.5 Images of Text**: text is real text, not a picture of text (logos are exempt).
- **1.4.11 Non-text Contrast**: field borders, focus indicators, icons that carry meaning and the
  parts of charts have 3:1 against what is next to them.

## Forms and errors

Fill each form in, with mistakes first.

- **1.3.5 Identify Input Purpose**: fields for the user's own data (name, email, phone, address,
  card) have the matching `autocomplete` value.
- **3.2.2 On Input**: changing a field, checkbox or select does not submit, navigate or move focus
  unless the user was told before.
- **3.3.1 Error Identification**: each error is described in text and tied to its field.
- **3.3.2 Labels or Instructions**: fields have visible labels; formats and required fields are
  explained before input.
- **3.3.3 Error Suggestion**: where a correction is known (a date format, a missing @), the message
  suggests it.
- **3.3.4 Error Prevention (Legal, Financial, Data)**: orders, payments and data changes can be
  reviewed and corrected before submitting, or reversed after.
- **3.3.7 Redundant Entry**: information already given in the same process is filled in or
  offered, not asked again (re-entering a password for security is allowed).
- **3.3.8 Accessible Authentication (Minimum)**: signing in needs no memory or transcription test
  (remembering a password is fine if paste and password managers work; a puzzle needs an
  alternative).

## Pointer and touch

- **1.4.13 Content on Hover or Focus**: tooltips and popovers can be dismissed with Esc without
  moving the pointer, can be hovered themselves, and stay until dismissed.
- **2.5.1 Pointer Gestures**: anything done with a pinch, a swipe or a path also works with single
  taps or clicks.
- **2.5.2 Pointer Cancellation**: actions run on release, not on press, or can be aborted (slide off)
  or undone.
- **2.5.4 Motion Actuation**: features triggered by shaking or tilting have a button alternative and
  can be turned off.
- **2.5.7 Dragging Movements**: sliders, sortable lists, maps and drag-and-drop also work with
  single clicks or taps.
- **2.5.8 Target Size (Minimum)**: small controls the scan listed or could not judge are at least 24
  by 24 CSS px, or have enough space around them.

## Media, motion and time

- **1.2.1 Audio-only and Video-only (Prerecorded)**: recorded audio has a transcript; silent video
  has a text or audio alternative.
- **1.2.2 Captions (Prerecorded)**: recorded videos with sound have accurate, synchronised captions.
- **1.2.3 Audio Description or Media Alternative (Prerecorded)**: videos have audio description or a
  full text alternative.
- **1.2.4 Captions (Live)**: live video with sound has real-time captions.
- **1.2.5 Audio Description (Prerecorded)**: recorded videos describe the important visual content
  in audio.
- **1.4.2 Audio Control**: sound that plays by itself for more than 3 seconds can be paused, stopped
  or turned down independently of the system volume.
- **2.2.1 Timing Adjustable**: time limits (session expiry, timed steps) can be turned off, adjusted
  or extended with a warning.
- **2.2.2 Pause, Stop, Hide**: carousels, animations and tickers that start by themselves and last
  more than 5 seconds, and content that updates by itself, can be paused, stopped or hidden.
- **2.3.1 Three Flashes or Below Threshold**: nothing flashes more than three times per second.

## Structure and consistency

Compare several pages of the same site or app.

- **1.3.3 Sensory Characteristics**: instructions do not rely only on shape, colour, size, position
  or sound ("the round button on the right").
- **2.4.1 Bypass Blocks**: a skip link, landmarks or headings let users jump past repeated
  navigation.
- **2.4.2 Page Titled**: each page title says where the user is (and changes in single-page apps).
- **2.4.5 Multiple Ways**: pages can be found in more than one way (navigation, search, site map),
  except steps of a process.
- **3.1.1 Language of Page**: the page language set on `html` matches the content.
- **3.2.3 Consistent Navigation**: repeated navigation keeps the same order on every page.
- **3.2.4 Consistent Identification**: components with the same function have the same name and
  icon everywhere.
- **3.2.6 Consistent Help**: help (contact details, chat, a help page link) is in the same relative
  place on every page that offers it.

## Recording what you found

Record each problem with the page or state, the element, the criterion, what happened and what
was expected, then file it with the `bug-report` skill. Do not edit the HTML report: it records
what the automated checks found.
