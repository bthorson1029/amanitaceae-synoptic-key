# Field test plan: illustrated choices and "What should I examine next?"

Milestone 3, item 5. This plan describes a test that has **not been run yet**. It needs
real participants and real specimens; no results exist until it is carried out.

## What we want to learn

1. Do drawings help people answer the three illustrated questions (volva form, cap-margin
   striation, bulb form) the same way an expert would, compared with text-only choices?
2. Do drawings change how long answering takes, or how often people say *Can't tell*?
3. Can people tell a **missing base** (not dug up, broken) from an **observed bare base**?
4. Can people use *What should I examine next?*, skip a trait they can't check, and switch
   between the Simple and Advanced routes without losing answers?
5. After using the key, can people say why a section leads, and tell a poorly documented
   candidate from a supported one?

## Participants

| Group | Who | Target number |
| --- | --- | --- |
| Novice | Has looked at wild mushrooms, has not keyed an *Amanita* with a technical key | 6 to 8 |
| Experienced | Regularly identifies *Amanita* to section, for example a society identifier or voucher contributor | 4 to 6 |

Five to eight people per group finds most usability problems. These numbers cannot support
claims about accuracy rates; report counts, not percentages.

One or two experienced identifiers who are **not** participants score each specimen first.
Their consensus answer for every illustrated character is the reference. Where they disagree,
record both and exclude that character from agreement scoring for that specimen.

## Specimens

Use 6 collections, photographed and, where possible, physically present. Photograph each from
the same angles (whole fruit body, cap from above, cap edge side-on, base after digging,
base cleaned).

| # | Purpose | Example |
| --- | --- | --- |
| 1 | Clear saccate volva, smooth margin | Sect. *Phalloideae* or *Amidella* |
| 2 | Warts or ring-zones on a bulb, striate margin | Sect. *Amanita* |
| 3 | Grisette: sac, long-striate margin, no ring | Sect. *Vaginatae* |
| 4 | Marginate or rooting base | Sect. *Validae* or *Lepidella* |
| 5 | **Damaged:** base snapped off or left in the ground | Any section |
| 6 | **Weathered:** veil remnants washed off, ring collapsed | Any section |

Use the same specimens, in the same order, for both conditions (see below).

## Conditions

Each participant does three specimens with pictures on and three with pictures off. Turn
pictures off with the *Show pictures* switch; it is saved in the link, so prepare two links per
participant. Counterbalance: half the participants start with pictures, half without, and the
specimen-to-condition assignment rotates so that every specimen is seen in both conditions
across the group.

Everyone uses a phone (their own if possible) in portrait orientation. Run outdoors or in
daylight where possible.

## Session script (about 30 minutes)

1. **Intro (2 min).** "We are testing the tool, not you. Think aloud. There are no wrong
   answers, and *Can't tell* is always a fine answer." Get consent for notes and screen
   recording.
2. **Specimens 1 to 6 (4 min each).** Open the Simple route from the prepared link. Ask the
   participant to answer whatever they can, then:
   - "What would you look at next?" (watch whether they use the suggestion panel)
   - On the damaged specimen: "What did you answer for the base, and why?"
3. **Route switch (2 min).** On specimen 4, ask them to open the full key and back. Check the
   answers carried across.
4. **Comprehension (3 min).** On the last specimen: "Why is this group at the top?" and,
   pointing at a species with a low description percentage, "How sure is the tool about this
   one?"
5. **Debrief (3 min).** Hardest question? Any drawing that looked wrong or confusing? Did the
   pictures help, get in the way, or make no difference?

## What to record

For every participant x specimen x character:

| Field | How |
| --- | --- |
| Answer given | Read from the link at the end (`sel` in the URL hash) |
| Agrees with reference | Yes / No / Reference excluded |
| Said *Can't tell* | Yes / No |
| Time to answer | Screen recording, from first look at the question to the last tap on it |
| Stated confidence | Ask once per specimen: sure / fairly sure / guessing |
| Used suggestion panel | Yes / No; skipped a suggested trait: Yes / No |

Per participant: route switch kept answers (Yes / No), correct explanation of the leading
section (Yes / Partly / No), distinguished poorly documented from supported (Yes / No), and
any quotes about specific drawings.

## How to compare

- **Agreement:** answers matching the reference, pictures vs text-only, within each group.
  Report counts out of attempts (for example 14 of 18).
- **Time:** median seconds per question, pictures vs text-only.
- **Uncertainty:** rate of *Can't tell* and of "guessing", pictures vs text-only. A higher
  *Can't tell* rate on the damaged specimen is a good outcome, not a bad one.
- **Missing vs bare base:** on specimen 5, how many people chose *Nothing — the base is bare*
  (an error) instead of *Can't tell*.
- **Recurring errors:** list every drawing chosen wrongly by two or more people, with the
  choice they mistook it for.

## Pass criteria for this milestone

From the action plan: users can skip an unavailable trait, switch routes without losing
answers, explain why a section leads, and distinguish a poorly documented candidate from a
supported one. Add one for the drawings: no drawing is misread by more than one in three
participants in either group.

## After the test

1. Revise every drawing on the recurring-error list in `pipeline/build_illustrations.py` and
   change its `review` from `draft` only after a reviewer has checked the new version.
2. Record the results, the revisions and anything left unresolved in `QA_FINDINGS.md`.
3. Only then draw further characters (ring type and cap veil remnants are next by section
   power).

## Kit checklist

- Phones with the two prepared links per participant
- Six specimens (or photo sets) labelled 1 to 6, reference answers sealed
- Screen recorder, timer, scoring sheet (one row per participant x specimen x character)
- Trowel and brush, to show what digging out a base means if asked
