# Conventions

How the code is organised and the rules it follows. The test format, answer kinds and topics are in [CONTENT.md](CONTENT.md), deployment and Telegram setup in [DEPLOY.md](DEPLOY.md), later ideas in [ROADMAP.md](ROADMAP.md).

## Layout

```
backend/     FastAPI app, Alembic migrations, tests
web/         React Mini App
content/     an invented example test; real tests live in the private exam-content repository
docker/      nginx config, publish and backup scripts, initdb script for the test database
docs/
```

Code is organised by feature. Each feature owns its kind of content end to end: models, schemas, services, routes and screens. Code moves down into a shared layer only when every feature uses it the same way; a few lines repeated per feature, checked by a shared type, beat one function that knows every feature's models. The shared core imports no feature. Domain code imports nothing from the HTTP layer or from the Telegram integration. One module owns everything Telegram-specific: init data verification, Bot API calls and the webhook.

## Rules

1. **Attempts keep a copy of what they showed.** Starting an attempt copies the test's title, subject name, source, questions, options, answers and solutions into the attempt: what students see, and apart from it the keys, listed by unit (rule 5). Editing or deleting a test never changes past results. A student has one open attempt per test at most (a partial unique index); starting the test again returns it. An open attempt can be discarded: it is deleted with its answers and an `attempt_discarded` event records it, so a test started by mistake leaves no score. Submitted attempts can't be discarded.
2. **Everything exam-specific is data.** Duration, scoring, question kinds, topics, content language and the exam a test belongs to come from the content files. No code checks which exam a test is.
3. **Correct answers and solutions never reach the browser before submission.** The attempt endpoint returns questions without answers and solutions; review returns them only for submitted attempts. A test covers this.
4. **The server owns time.** Starting an attempt sets `deadline_at = started_at + duration`. The clock keeps running when the app is closed, as in the real exam. Answers saved up to `SAVE_GRACE` (5 seconds) after `deadline_at` are accepted, so an answer tapped in the last second isn't lost on the way; later ones are rejected. An attempt more than `SAVE_GRACE` past its deadline is submitted the next time anything reads it, the student's list of attempts included, so no background job is needed and the grace period is never cut short. Such a lazy submit records `deadline_at` as `submitted_at`, so dates don't depend on when the student came back. An attempt was submitted by the deadline when `submitted_at >= deadline_at`. Services take `now` as an argument instead of reading the clock. Times are stored in UTC; anything shown or grouped by day (dates on screen, reports) goes through one helper using `Asia/Tashkent`. Time taken is `submitted_at - started_at`, capped at the duration.
5. **Every answer is saved when it is given.** One endpoint saves an answer of any kind, validated against the question's kind. Answers are stored per unit: a single choice question or matching item, named by its slug, or a written part, named `slug.label`; a slug has no dot, so the names never collide. Units are named once, when the copy is made, and every question and part shown carries its unit. The primary key (attempt, unit) and an update on conflict handle two fast saves. Every operation on an attempt first locks its row (`SELECT … FOR UPDATE`) and submits it if its time is up, so operations on one attempt take turns and no answer lands after grading has read the answers. Submitting stores a graded row for every unit, answered or not.
6. **Grading is a pure function per answer kind.** Given the answer spec and the student's value it returns correct or not. Test totals come from the test's scoring method. Both follow the variant rules below. An attempt stores its score, fixed at submission; the maximum and the time taken are computed when needed.
7. **Images are content.** Import resizes them to a longest side of 1200 px and converts them to WebP: lossless when that is at most twice the size of quality 90, which keeps drawings, charts and tables exact, otherwise quality 90, which suits scans and photos and keeps their small text readable. They are stored under the hash of their bytes in `MEDIA_DIR` (a relative path is read from the repository root), and questions keep the hash with the image's width and height, so the app reserves its space before it loads. Every image URL is built by one function, so moving to object storage changes one place. nginx serves `/media` in production; in development, with `DEV_FAKE_USER` on, the API serves `MEDIA_DIR` there and Vite proxies it.
8. **YAML scalars are read as strings.** The loader drops YAML 1.1's implicit types, so `19:30`, `no` and `1e5` stay as written; Pydantic converts typed fields.
9. **Users are internal; Telegram is a way to log in.** Everything refers to `users.id`. A login method's own id lives only in `identities` (provider, external id, user), which login reads and the Telegram integration uses to send messages. The client sends Telegram's raw `initData` to the login endpoint; the server checks its signature, accepts it for one hour after `auth_date`, creates or updates the user and identity, and returns a session token. Tokens are stored hashed and last 24 hours, longer than any exam. The client keeps the token in memory only and logs in again at every launch. Every other request sends `Authorization: Bearer <token>`. No cookies, so the app also works in the web client's iframe. With `DEV_FAKE_USER` on, `POST /api/auth/dev` logs in one fixed development user (provider `dev`); the route always exists, so the API schema is the same everywhere, and answers 404 when the setting is off. The client reports Telegram's `platform` next to `initData`; it is unsigned and used only for events.
10. **Interface text is translated, content is not.** Every visible string in `web/` goes through a feature's `t()` with `uz` and `ru` catalogs. The interface follows Telegram's language until the student picks one, which is stored on the user and returned by `/api/me`. A test's text is shown in its own `language`.
11. **The Telegram webhook trusts nothing without its secret.** Requests whose `X-Telegram-Bot-Api-Secret-Token` header doesn't match `WEBHOOK_SECRET` get 403.
12. **Traffic limits are set in nginx,** keyed by the `Authorization` header for API calls and by IP address for login and the webhook. Answer saving starts at 30 requests per 10 seconds per token and is adjusted from the logs once real students use it. Limits that are product rules, such as one active attempt per test, belong in the services and the database.
13. **Grades follow the exam's official method and are recomputed, never stored per attempt.** `cli calibrate` runs nightly and keeps one row per test: for each raw score, how many counted students got it and, for an exam with a `scale`, its approximate score. The results screen reads that row, so a percentile or score can change overnight as more students take the test. Only a student's first submitted attempt at a test is placed; a retake, or an attempt whose test has changed since, gets none.
14. **A test may require joining Telegram channels.** Membership is checked with `getChatMember`. The test page asks `GET /api/tests/{id}/channels` when it opens, and again when the app comes back to the foreground or the student says they joined, and shows the channels to join in place of Start. That check only decides what the page shows: starting a new attempt checks again and refuses with `channels_required` (403), while an open attempt always resumes. Each channel's title and picture come from `GET /api/channels/{username}`, which answers only for channels some test lists, keeps the result in memory for an hour, and passes the picture as a data URL, because Telegram's file URLs carry the bot token. A check that fails, because Telegram doesn't answer or the bot isn't an admin, lets the student in and reports to Sentry, so a broken setup never locks students out. A user without a Telegram identity (the development user) is let in. The attempts service gets the check as a function from its route, so it imports nothing from the Telegram integration.

## Variants

Question kinds, answer kinds and scoring methods are variants: a closed set of options chosen by a field in the content (`kind`, or `method` for scoring).

- **Each variant has its own schema**, joined in a discriminated union on that field. A variant's schema carries only its own fields; validation rejects fields from other variants. Shared base models hold only fields that mean the same for every variant (`slug`, `topic`, `image`, `solution`).
- **Behaviour is chosen by the variant, in one place per concern:** grading and answer validation in the backend (`match` with `assert_never`), rendering in the web app (`Record<Kind, Component>`). A missing handler is a type error, so CI fails until every variant is handled. No other code branches on a variant.
- **Adding a variant** means: its schema in the union, its handler for each concern, its format in [CONTENT.md](CONTENT.md), and a test for its edge cases. The API types are regenerated, which makes the web app fail to build until it renders the new kind.
- **Storage:** one row per numbered question; columns hold what is common or queried (test, slug, position, kind, topic, matching group); each variant's own content is a JSONB value validated by its schema on import. What a student sees (`content`) and the answers and solutions (`key`) are separate columns, so the query that serves questions never loads answers. A matching item's row carries its group's intro and options.
- **Scoring methods** are variants of the test's `scoring` field. A method that needs parameters takes a mapping (`scoring: {method: weighted, ...}`); a method without parameters may be written as its name alone.
- **A variant is added only when a real test needs it.** No settings or kinds in advance.

## Backend

- **Async throughout:** FastAPI, SQLAlchemy's async engine with psycopg, `httpx.AsyncClient` for the Bot API. Relationships are declared `lazy="raise"`, so a missing explicit load (`selectinload`) fails loudly instead of hitting the database by surprise. Sessions use `expire_on_commit=False`. Blocking work (image conversion) runs only in the import command, never in a request.
- **Routes stay thin:** read the request, call a service, choose the response. Services never import FastAPI.
- **Owned rows load through helpers that check ownership.** Someone else's object answers 404, never 403. An action that conflicts with the current state (answering a submitted attempt) answers 409. An answer the question can't take answers 400. Errors the app raises are JSON with a stable `code` and an English `message`; 401 when the token is missing or expired. The web app translates by `code`. Each feature's service raises one error class whose code comes from a closed `Literal` set; the feature's routes map each code to its status in an exhaustive `match` and declare the error shape on each route, so the API types carry the codes. A request that doesn't match the schema gets FastAPI's own 422 body.
- **The database enforces invariants:** unique and partial unique indexes, CHECK constraints. Services catch the integrity error, roll back and recover; never check-then-insert alone.
- **One commit per service write, at the end,** so related changes save together.
- **Limits are constants in one place,** next to the content schemas (options per question, image size, duration range). Validation, the conversion prompt and the docs read them from there.
- **Outbound redirects** (`/go/<target>`) only go to targets from a fixed list in config; any other value answers 404.
- **Paths come from constants in config,** never from `__file__` elsewhere. `__init__.py` files stay empty.

## Migrations

- A new non-null column on an existing table needs a server default.
- Read every autogenerated migration: renames come out as drop and add and lose data; CHECK constraints are not detected, so add them by hand.
- Data migrations get their own revision and a test.
- CI runs `upgrade head`, `alembic check`, `downgrade base`, then the tests, on PostgreSQL.

## User data

Stored per student: the internal id, Telegram's user id in `identities`, first and last name, username, Telegram's language code and the interface language they chose, the `start_param` of their first launch, and their attempts and events. No phone numbers, no contacts, nothing from chats. Names are shown only to the student themself until a feature that shows them to others (rankings) is added and says so. Deleting a user removes the user, their identities and sessions, and their unfinished attempts, which nobody can finish. Submitted attempts and events stay with `user_id` set to NULL (`ON DELETE SET NULL`), so reports and question statistics keep them. `cli delete-user <telegram id>` does this; `--purge` also deletes their submitted attempts and events, for a test account whose activity shouldn't count. Names and Telegram ids live only in `users` and `identities`, and attempts and event properties never copy them, so what stays no longer points to a person. Logs and error reports carry the internal user id, never names or answers.

## Logging, errors and reports

**Application logs.** JSON lines to stdout: time, level, request id, method, path, status, duration, internal user id, and every unhandled exception with its traceback. Each request is one line, written by a middleware; an unhandled exception adds its traceback to that line and the client gets a JSON 500 with the code `internal_error`. The request id comes from nginx's `X-Request-ID` header when present, otherwise it is generated, and it is returned in the response's `X-Request-ID`. Auth binds the user id to the request once it knows it. Docker rotates the logs (`max-size` 10 MB, 5 files). Answer values, names, tokens and `initData` are never logged: the path is logged without its query string, no headers or bodies are logged, and the database engine hides SQL parameters in errors.

**Error reporting.** Sentry for the backend and the web app, enabled when `SENTRY_DSN` is set for the backend and `VITE_SENTRY_DSN` when the web app is built. Both report the same release, `SENTRY_RELEASE` or else the git commit, and tell development from production. Reports carry the internal user id; backend reports also carry the request id, which finds the request's log line, and web reports Telegram's platform and version, because WebView-specific failures are invisible otherwise. Both SDKs collect nothing else from the request: no bodies, cookies, query strings or URL fragments (the page's hash holds Telegram's login data), no headers but the user agent, no stack variables. No session replay. The request middleware reports the crashes it turns into a JSON 500 itself, because they never reach Sentry's own handler.

**Uptime.** An external monitor calls `GET /api/health`, which checks the database.

**Product events.** An `events` table (user, name, properties, created_at), written by the server inside the same transaction as the action it records:

| Event               | When                                 | Properties                                |
| ------------------- | ------------------------------------ | ----------------------------------------- |
| `user_created`      | first login                          | `start_param`, `platform`                 |
| `app_opened`        | every login                          | `start_param`, `platform`                 |
| `attempt_started`   | an attempt starts                    | `test`                                    |
| `attempt_submitted` | submitted by the student or deadline | `test`, `score`, `max`, `seconds`, `auto` |
| `attempt_discarded` | an open attempt is discarded         | `test`                                    |
| `gate_shown`        | a start is refused for a channel     | `test`, `channel`                         |
| `review_opened`     | a submitted attempt's results load   | `test`                                    |
| `link_opened`       | an outbound link is followed         | `target`                                  |

Outbound links go through `GET /go/<target>`, which records `link_opened` and redirects, so no tracking runs in the browser. Channel links on the test page open `t.me` directly, because Telegram opens only `t.me` addresses inside the app. Sources are tracked with Telegram start parameters: `https://t.me/<bot>?startapp=<source>` puts `<source>` into the init data.

**Reports.** `cli report --from <date> --to <date>` prints numbers for the local days from and to, both included, in total and per source. The source is the `start_param` of a user's first launch, `direct` without one; deleted users' attempts and events count only in the total. The definitions are fixed here so numbers from different periods compare:

- **New users:** users created in the period.
- **Attempts started:** attempts started in the period. Every other attempt number is about these.
- **Attempts discarded:** `attempt_discarded` events in the period. Discarded attempts are deleted and count in no other number.
- **Attempts submitted, completion rate:** how many of them are submitted, and their share. An attempt nobody reads after its deadline stays unsubmitted, so this counts students who came back for their result.
- **Submitted by the deadline:** the share of submitted attempts where time ran out.
- **Median duration:** time taken, as in rule 4.
- **Active students:** users with a submitted attempt. **Active on 2+ days:** those whose submitted attempts started on two or more local days.
- **Outbound link opens:** `link_opened` events in the period, also per target.
- **Average score per test:** the mean of score divided by the maximum, over submitted attempts.
- **Correct answers per topic,** and the 10 questions or written parts with the lowest share of correct answers among those in at least 5 submitted attempts. Unanswered counts as wrong.

## Choices that have an obvious alternative

- **React instead of server-rendered pages.** The exam screen holds a lot of state, and page reloads flash inside Telegram's WebView.
- **No bot process.** The Mini App opens from the menu button and the bot's profile, set once. Replying to `/start` is one webhook route, which returns the reply in its HTTP response for Telegram to send, in the language the student chose in the app or else Telegram's; messages to students are Bot API calls. A conversational bot would call domain services directly, never the HTTP API.
- **Telegram's signature once, then our own token.** Login checks `initData` once and issues a 24-hour session token kept hashed in PostgreSQL, instead of sending `initData` with every request (its one-hour age limit would end sessions mid-exam, and a longer limit weakens replay protection) or using cookies (blocked or partitioned in the web client's iframe). Sessions stay in PostgreSQL: an indexed lookup is fast enough, and the app logs in again at every launch, so a separate session store adds a service without changing behaviour.
- **Async SQLAlchemy.** Requests mostly wait on the database and Telegram; async lets one process serve many waiting requests. Its usual trap, implicit lazy loading, is closed by `lazy="raise"`.
- **Local media.** Images are small and rebuilt from content by import; a Docker volume served by nginx is enough until there is more than one server.
- **Own events table instead of a hosted analytics service.** Events are written in the same transaction as the action, can't be blocked in the browser, and reports are SQL.

## Frontend

- Feature folders own their screens, hooks and strings; shared code holds only what two features use. Imports across folders go through the `@/` alias for `src/`.
- Routes are declared in code in `src/router.tsx` with TanStack Router; every screen but home loads as its own chunk. The router keeps its own history, so Telegram's BackButton, shown on every screen but home, goes back, or home when a reload left nothing to go back to. Outside Telegram the screens draw their own back button, which does the same.
- Server state through TanStack Query. The exam screen shows each answer at once and saves it in the background, one request per unit at a time: a choice on tap, a typed answer after a pause in typing or when the field loses focus. A failed save shows a floating error, marks the question in the grid and retries; submitting waits until every answer is saved.
- The exam and review take keys on a keyboard to move between questions, pick an option and bookmark. Keys are ignored while typing in a field or while the grid sheet or the image viewer is open.
- A horizontal swipe moves between screens of questions: the current screen fades out as it follows the finger, then the neighbour fades in from its side, and on release the neighbour becomes the current screen at once. A swipe starting at the screen's edge belongs to the system's back gesture; one starting in a field is ignored, and a mouse never drags. Only the current screen and its neighbours are rendered, which also loads their images ahead. The neighbours are fixed layers that come in showing their top, so nothing sizes or clips the page to the current screen.
- Waiting always shows. A screen whose data or code is still loading shows a spinner that fades in after a short delay, so fast loads don't flash; home shows placeholder cards instead. A button whose request is running shows a spinner and is disabled.
- An image's box takes its stored width and height before it loads, so text never jumps when an image arrives.
- Bookmarks, crossed-out options and the hidden timer never affect the score, so they stay on the device, in `localStorage` under `attempt:<id>`. Home removes the keys of attempts that are no longer open, and results remove their own.
- The countdown never reads the device's clock. The attempt response carries `deadline_at` and the server's `now`; the client takes the difference once and counts it down with `performance.now()`, so a phone set to the wrong time still shows the right remaining time. The app reloads the attempt whenever it comes back to the foreground, because a suspended WebView may stop that clock. Reaching zero submits once every pending save has finished; the server's deadline decides either way.
- Every Telegram API call (login data, theme, BackButton, viewport, safe areas, opening `t.me` links) goes through `shared/telegram.ts`, which has a plain browser fallback for each, so the app also runs outside Telegram once another login method exists. In a plain browser it mocks Telegram's environment so the SDK runs, and the app logs in through the development login. The viewport is only expanded, never mounted: mounting waits for an answer some clients never send, so heights come from CSS `dvh` units.
- shadcn/ui on Base UI provides buttons and behaviour-heavy primitives (menu, drawer, dialog), Sonner the toasts and Lucide the icons. Their files live in `shared/ui`, and their colour variables map to the app's palette in `index.css`. Exam components (options, the question grid, the timer, answer inputs) are the app's own.
- `pnpm gen:api` rebuilds the API types from the backend's OpenAPI schema, which `python -m app.cli openapi` prints without starting a server. `pnpm check:api` fails if the committed file differs; CI runs it. Requests go through the typed `openapi-fetch` client, so a renamed route or a changed body or response fails the type check. TypeScript stays on 5.x until `openapi-typescript` supports 7, which no longer ships the compiler API it uses.
- Each feature declares its strings with `catalog({ uz, ru })`. Both languages have the same keys, so a missing translation fails the type check.
- Messages are whole sentences with named placeholders, never fragments glued together.
- The interface language starts from Telegram's and changes from the language menu, which saves it to the user; the app renders again in the new language at once.

## Design

- During an exam the screen is calm: question text first, large readable type, options as full-width rows that are clearly tappable, the timer and question grid one tap away. No animation inside the exam except state changes.
- Results and history may be livelier: the score as a large number, correct and wrong in one consistent green and red, a short celebration once after submitting.
- The look is exam paper: cream paper with white surfaces in light, deep grey in dark. Buttons are slate, and navy ink marks the student's answers: chosen options, answered cells, the score ring and the last result on a test card. Tests on home and the test intro are white exam papers with a plum header strip, so the tests stand apart from lists. The other colours each have one meaning: green and red for right and wrong, amber for bookmarks, red again for the last five minutes. The timer and solutions stay in the text colour. Surfaces have no shadows or gradients; only option rows, test cards and the main button have a solid pressed edge.
- Cards on home, the test intro and the results list rise into place when the screen opens, one after another. The exam and review don't.
- The app has its own palette in `index.css`; Telegram's theme only decides between light and dark, and Telegram's header takes the app's background colour.
- Interface text is Onest, question text, options and solutions are Source Serif 4. Hierarchy comes from size and weight.
- On wide screens the exam and review put the question in a card beside the question grid; on a phone the grid opens as a sheet, which blocks the screen behind it.
- Every page is checked on a phone first, in both languages and in light and dark.
- Every action has a visible shape: filled for the main action, outlined for the others, an icon button, or an underlined link inside text. No bare text buttons. Buttons are at least 44 px tall.

## Commands

```bash
docker compose up -d --wait db
cd backend
uv sync
uv run alembic upgrade head
uv run fastapi dev app/main.py
uv run pytest                                   # on app_test; tables recreated per test
uv run ruff check . && uv run ruff format --check .
uv run pyright
uv run alembic revision --autogenerate -m "..."  # read the file before upgrading
uv run alembic check
uv run python -m app.cli check ../../exam-content/<path>.yaml
uv run python -m app.cli import ../../exam-content/<path>.yaml
uv run python -m app.cli report --from 2026-12-01 --to 2026-12-31
uv run python -m app.cli calibrate              # nightly: percentiles, grades, flagged questions
uv run python -m app.cli delete-user <telegram id> [--purge]
uv run python -m app.cli channel @<username>     # can the bot check this channel's members?
cd ../web
pnpm dev
pnpm gen:api                                    # after changing an API schema
pnpm check:api
pnpm typecheck && pnpm lint && pnpm build
```

Formatting is ruff for the backend and Prettier for the web app. CI runs lint, type checks, the build, the migration checks and the tests on every push and is the check of record.

## Tests

- Three levels: pure rules with no database (grading, parsing, init data), services against a real database per test, routes through an async test client.
- What they cover: init data verification (valid, tampered, expired), answers hidden before submission, saving inside the grace period and just after it, two fast saves, someone else's attempt, every answer kind with its edge cases, YAML values that YAML 1.1 would change, and report numbers on a small fixed set of attempts.
- A bug fix starts with a test that fails because of the bug.
- Library warnings fail the run.
- Test setup pins every setting the tests depend on, so a local `.env` can't change them.
- Tests guard what silently rots: `content/example/` passes `check`, every CHECK and partial index exists after migrating.

## Commits

`type(scope): summary` with scopes `api`, `web`, `content`, `tests`, `attempts`, `auth`, `telegram`, `events`, `deploy`, `docs`.
