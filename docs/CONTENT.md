# Test content

A test is one YAML file in `<exam>/<subject>/` of the private repository `exam-content`, cloned next to this one, with its images next to it. The exam folder holds `exam.yaml` with the exam's name and, for an exam graded in points, its scale and latest published results, and each subject folder holds `topics.yaml` with the subject's name and topic list. `cli check` validates a file without a database; `cli import` adds or updates it by `slug`. This repository holds only the invented `content/example/`, and examples in this document are invented too.

```
exam-content/
  national-certificate/
    exam.yaml
    geography/
      topics.yaml
      2026-10-23.yaml
      2026-10-23/
        q02.png
        q07.png
```

The folders must match the file's `exam` and `subject`, because they decide which topic list applies; `check` refuses a test in the wrong folder.

```yaml
# exam.yaml
name: { uz: "Milliy sertifikat", ru: "Национальный сертификат" }
scale:
  max: 75
  grades: { "A+": 70, "A": 65, "B+": 60, "B": 55, "C+": 50, "C": 46 }
# all subjects, 2026 session, from the organiser's announcement
published:
  candidates: 1000000
  at_least: { "A+": 15000, "A": 55000, "C": 660000 }
```

## Topics

Every question has exactly one topic from its exam and subject's `topics.yaml`. The list is curated, not invented per test: for an exam with a published specification, topics follow the specification's content areas, one topic per area. A question's topic must exist in the list, or `check` fails.

```yaml
name: { uz: "Geografiya", ru: "География" }
topics:
  - slug: climate
    name: { uz: "Atmosfera va iqlim", ru: "Атмосфера и климат" }
    scope: "Atmosphere, climate types and belts, weather, climate maps."
  - slug: hydrosphere
    name: { uz: "Gidrosfera", ru: "Гидросфера" }
    scope: "Oceans, seas, rivers, lakes, glaciers and groundwater."
  - slug: maps
    name: { uz: "Geografik xaritalar", ru: "Географические карты" }
    scope: "Scale, coordinates, time zones, reading and measuring on a map."
```

- `slug` is permanent. Renaming a topic changes `name`; merging two topics changes the list and the questions that used them, then everything is imported again. A topic removed from the list is deleted at the next import once no imported test uses it.
- `scope` is one line saying what belongs to the topic. When a question could fit two topics, the one whose scope names it wins; if none does, the scope lines are fixed, not stretched per question.
- Topics stay at the level of the specification's content areas. A narrower level is added only when reports show the broad one hides what students need.

## File format

```yaml
exam: national-certificate # groups tests of one exam
subject: geography
slug: 2026-10-23 # unique within exam and subject
title: "23-oktabr, 2026"
source: "A. Karimov" # authors or organisation named on the paper
language: uz # content language: uz, ru, en, kaa
duration_minutes: 150
scoring: per_item # one point per single choice, matching item and written part
channels: ["@examples"] # optional: students join these before starting

items:
  - slug: q01
    kind: single_choice
    topic: hydrosphere
    prompt: "Which river is the longest?"
    options: ["Nile", "Amazon", "Yangtze", "Volga"]
    answer: A
    solution: "The Nile is about 6 650 km long."

  - slug: q02
    kind: single_choice
    topic: maps
    prompt: "Which strait is marked with a star on the map?"
    image: 2026-10-23/q02.png
    options: ["Bering", "Gibraltar", "Hormuz", "Malacca"]
    answer: D

  - slug: climate-belts # a matching group: shared intro and options
    kind: matching
    topic: climate
    intro: "Match each place with its climate belt."
    options:
      [
        "equatorial",
        "subequatorial",
        "tropical",
        "subtropical",
        "temperate",
        "subarctic",
      ]
    items:
      - slug: q03
        prompt: "Singapore"
        answer: A
      - slug: q04
        prompt: "Rome"
        answer: D

  - slug: q05
    kind: written
    topic: maps
    prompt: "A region measures 4 cm² on a map. It has 2 400 000 people, 50 per km²."
    parts:
      - label: a
        prompt: "Find the region's area."
        answer: { kind: number, value: 48000, unit: "km²" }
        solution: "2 400 000 : 50 = 48 000 km²"
      - label: b
        prompt: "Write the map's scale as a ratio."
        answer: { kind: text, accept: ["1:11 000 000", "1 : 11000000"] }
        solution: "48 000 : 4 = 12 000 km² per cm², so 1 cm is about 110 km."

  - slug: q06
    kind: written
    topic: maps
    prompt: "At 120° E it is 02:30 zone time."
    parts:
      - label: a
        prompt: "What is the zone time at 20° E?"
        answer: { kind: time, value: "19:30" }
      - label: b
        prompt: "At which longitude is the local time 21:20?"
        answer: { kind: coordinate, value: "42°30' E" }

  - slug: q07
    kind: single_choice
    topic: climate
    image: 2026-10-23/q07.png # the whole question and its options, as printed
    option_count: 4
    answer: C

  - slug: q08
    kind: written
    topic: hydrosphere
    prompt: "Which of these are lakes: I Caspian Sea, II Black Sea, III Aral Sea, IV Red Sea?"
    parts:
      - label: a
        answer: { kind: set, value: ["I", "III"] }
```

Items are numbered in file order; each matching item and each written question takes one number, as on the printed paper.

## Fields

- `scale`: the exam's score scale, from the organiser's published rules. `max` is the highest score; `grades` maps each grade, highest first, to its lowest score, inclusive. A score below the lowest grade gets no grade.
- `published`: the exam's latest national results, which place the app's estimated scores on `scale`. `candidates` is how many sat the exam, `at_least` how many reached a grade or higher, for two grades or more. Copy the counts as the organiser gives them, name the source and session in a comment, and update them when new results come out.
- A question's `slug` names that question for good, because answers are compared across all students by slug. Fixing a typo or a wrong answer keeps the slug; a question rewritten to ask something else gets a new one.
- `source`: who made the test, as named on the paper (authors, a publisher or a learning centre). Shown on the test card.
- `scoring`: a method name (`per_item`), or a mapping with `method` and that method's own parameters.
- `channels`: public Telegram channels, by `@username`, that a student must join before starting the test. The bot must be an admin of each; see the channel gate in [DEPLOY.md](DEPLOY.md). Leave it out for a test anyone can start.
- `topic`: one slug from the exam and subject's `topics.yaml`. On a matching group it covers all its items.
- `options`: 2 to 6 strings, shown with letters A to F, on single choice questions and matching groups. When the question's image already shows the options, write `option_count` (2 to 6) instead and only the letters are shown. `answer` is a letter.
- `image`: a path relative to the YAML file, inside the test's folder: written with `/`, never `..` or an absolute path, PNG, JPEG or WebP. Every question kind may have one; a matching group may have one for the whole group. When the image shows the whole question exactly as printed (formulas, a map, a table), `prompt` may be left out. Every question has a `prompt`, an `image` or both.
- `prompt`, `intro` and `solution` are plain text; `\n` starts a new paragraph.
- `solution`: shown in review. Optional on every single choice question, matching item and written part.
- Answer specs for written parts:
  - `number`: `value` with a decimal point, optional `unit`, optional `tolerance` (absolute, default 0).
  - `time`: `value` as `HH:MM`.
  - `coordinate`: `value` as degrees, minutes and a hemisphere letter (N, S, E, W), like `42°30' E`; minutes may be left out when they are zero.
  - `set`: `value` as a list; order is ignored.
  - `text`: `accept` with every acceptable variant, optional `reject` with near answers that must never be accepted. See [Answer kinds](#answer-kinds).

All values are written as strings in quotes when in doubt. The loader reads every scalar as a string, so an unquoted `19:30` stays `19:30`.

## Answer kinds

| Kind            | Student gives           | Correct when                                                      |
| --------------- | ----------------------- | ----------------------------------------------------------------- |
| `single_choice` | one letter              | it equals the answer letter                                       |
| `matching` item | one letter of the group | it equals the item's letter                                       |
| `number`        | text                    | the parsed number is within `tolerance` of `value`; unit optional |
| `time`          | text                    | it parses to the same hours and minutes                           |
| `coordinate`    | text                    | degrees and minutes match and the hemisphere letter matches       |
| `set`           | text                    | the same items, in any order                                      |
| `text`          | text                    | it equals an accepted variant after normalisation                 |

- **Letters** are saved in capitals; a letter beyond the question's options is refused.
- **Numbers** accept a decimal comma or point, spaces as thousand separators, a typographic minus, `2` and `3` for `²` and `³`, and the unit written or left out. Any other unit makes the answer wrong.
- **Times** accept `9:05`, `09:05` and `9.05`.
- **Coordinates** accept `°`, `'` or `′` between the numbers, or only spaces (`42 30 E`), and a lowercase hemisphere letter.
- **Sets** are typed with commas, semicolons or the word `va` between the items; spaces separate them too when no item contains a space. Each item is compared like text.
- **Text** is normalised before comparing: lowercase, every apostrophe form (`'`, `ʻ`, `‘`, `’`, `ʼ`, a backtick, `′`) turned into `'`, runs of spaces collapsed, spaces around hyphens removed, trailing punctuation removed.
- **Review** shows the expected answer as written in the file: a number with its tolerance and unit, a set joined with commas, the first `accept` variant for text.
- **Typos** are not accepted; a missing spelling is added to `accept`.

## Checking a converted file

1. `uv run python -m app.cli check ../../exam-content/.../file.yaml` (from `backend/`) until there are no errors. Errors name the line. The format is checked first; topics, duplicate slugs and images are checked once the format passes, so fixing one round can reveal the next.
2. Compare the file with the original paper side by side: question count, wording, every answer against the answer key, every image present, every topic plausible.
3. `uv run python -m app.cli import ../../exam-content/.../file.yaml`. Importing again replaces the test's questions; attempts already taken keep their own copy. Take the test once in the app and look at the review screen.

## Converting a PDF with a chatbot

Give a chatbot that can read PDFs the paper, its answer key, the subject's `topics.yaml` and the prompt below. Crop the images it lists yourself and save them under the names it gives.

```text
Convert the attached exam paper into one YAML file in the format below. Output only the YAML, no commentary.

Format:
<paste the "File format" example from docs/CONTENT.md here>

Topics:
<paste the subject's topics.yaml here>

Rules:
- Copy every question, option and passage exactly as printed, in the paper's language and script. Do not fix spelling, do not translate, do not shorten.
- Put every string in double quotes.
- Answers come only from the answer key provided. Never solve a question yourself. If the key has no answer for a question, write `answer: TODO` so the file fails validation.
- Questions that share one list of options (for example "33-35") become one `matching` group.
- Open-answer questions become `written` with one part per lettered sub-question. Choose the answer kind from: number, time, coordinate, set, text. For `number`, give the value and the unit separately. For `text`, list in `accept` every spelling a student could reasonably write, including the shortest correct form, and list in `reject` answers that are close but wrong.
- Copy the worked solution from the key into `solution` when the key has one.
- Give every question exactly one `topic`, chosen from the topics list by its scope line. If no scope fits, write `topic: TODO`. Never invent a topic.
- A question with a map, chart, table drawn as an image or diagram gets `image: <slug>/<question slug>.png`. If its text depends on formulas, a drawing or a layout that plain text can't reproduce, the image covers the whole question and `prompt` is left out; if the options are inside that image too, write `option_count` instead of `options`. After the YAML, list the images to crop in a YAML comment block: file name, page number, and what the image shows.
- Fill `source` with the authors or organisation named on the paper. If none is named, leave it out.
- Slugs: q01, q02, ... in paper order; a matching group gets a descriptive slug.
- Fill exam, subject, slug, title, language and duration_minutes from the paper.
```
