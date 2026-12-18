# Roadmap

What may come after the first version. Rules and structure are in [CONVENTIONS.md](CONVENTIONS.md).

## Ideas

- **Practice sessions from the question bank.** A session of any size, picked by topic or from questions the student got wrong, untimed or timed by active time. An attempt gets a `kind` (`exam` or `session`); a session copies its questions like an exam does. Matching groups always move together. Every question already has a curated topic.
- **Tests behind an author's private channel.** A partner's exclusive tests require their private channel, which students join after paying the author. The channel is named by its numeric id with a link to where access is sold; a check that fails refuses instead of letting the student in, so paid content never leaks during an outage; home shows such a test as locked, or hides it from non-members on the partner's request, which needs a short cache of membership checks.
- **Certificates.** A certificate image or PDF for a graded first attempt, with the student's name and optional photo, generated on request and not stored. Besides the score and grade it shows the percentage the official certificate gives: the score as a share of a mark set per exam in `scale`, capped at 100%.
- **Rankings.** A student chooses a region once. Rankings per test and per period, for the region and the whole country, kept in Redis sorted sets and rebuilt from attempts.
- **Daily questions.** A few questions a day from the bank, with a reminder message from the bot at a time the student picks.
- **Disputed answers.** "My answer is right" on the review screen stores the student's answer for checking; accepted variants are added to the content and grading reruns.
- **The app in a normal browser.** A second login method, the Telegram Login Widget, adds a row to `identities` for the same user. The browser fallbacks in `shared/telegram.ts` already cover everything else.
- **More exams, subjects and partners.** Content only: a new exam is a new `exam` value with its own settings and topic lists. A partner gets their own bot pointing at the same platform, with tests filtered by exam. A subject whose answers are formulas adds an `expression` answer kind.
- **Teacher view.** A teacher sees how their students did on each test and which questions and topics most of them got wrong.
- **Accepting typos in text answers.** The length and edit distance are chosen from the accepted variants of real converted tests, by checking which thresholds would make two different correct answers or a `reject` entry match.
- **Publishing content from CI.** A push to `exam-content` runs `cli check` on the changed tests, and a push to `main` runs `docker/publish.sh` for them, so content is published without a laptop. It needs an SSH key for the server held as a CI secret, limited in `authorized_keys` to the publish command, and rules for what a change means: an edited `topics.yaml` or `exam.yaml` imports every test that uses it, a deleted test file removes its test. Worth it once someone else edits content.
- **Object storage for images**, when there is more than one server: `media_url()` points to Cloudflare R2 and `import` uploads there.
