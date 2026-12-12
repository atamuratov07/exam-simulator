# Roadmap

What may come after the first version. Rules and structure are in [CONVENTIONS.md](CONVENTIONS.md).

## Ideas

- **Practice sessions from the question bank.** A session of any size, picked by topic or from questions the student got wrong, untimed or timed by active time. An attempt gets a `kind` (`exam` or `session`); a session copies its questions like an exam does. Matching groups always move together. Every question already has a curated topic.
- **Required channel subscription.** Before the first test, the student is asked to join one or more channels; `getChatMember` checks membership, so the bot must be an admin of each channel. Channels are configured per exam. Agreed with each content partner, not on by default.
- **Grades and certificates.** Scores and grade bands follow the exam's official method, never an invented one. For the national certificate that is the Rasch model: each question's difficulty is estimated from all students' answers to it, so a test gets a Rasch score once it has enough submitted attempts; until then the raw count is shown. Every answer is already stored per question with its result, which is the data this needs. A certificate image or PDF with the student's name is generated on request and not stored, without a photo of the student.
- **Rankings.** A student chooses a region once. Rankings per test and per period, for the region and the whole country, kept in Redis sorted sets and rebuilt from attempts.
- **Daily questions.** A few questions a day from the bank, with a reminder message from the bot at a time the student picks.
- **Disputed answers.** "My answer is right" on the review screen stores the student's answer for checking; accepted variants are added to the content and grading reruns.
- **The app in a normal browser.** A second login method, the Telegram Login Widget, adds a row to `identities` for the same user. The browser fallbacks in `shared/telegram.ts` already cover everything else.
- **More exams, subjects and partners.** Content only: a new exam is a new `exam` value with its own settings and topic lists. A partner gets their own bot pointing at the same platform, with tests filtered by exam. A subject whose answers are formulas adds an `expression` answer kind.
- **Teacher view.** A teacher sees how their students did on each test and which questions and topics most of them got wrong.
- **Accepting typos in text answers.** The length and edit distance are chosen from the accepted variants of real converted tests, by checking which thresholds would make two different correct answers or a `reject` entry match.
- **Publishing content from CI.** A push to `exam-content` runs `cli check` on the changed tests, and a push to `main` runs `docker/publish.sh` for them, so content is published without a laptop. It needs an SSH key for the server held as a CI secret, limited in `authorized_keys` to the publish command, and rules for what a change means: an edited `topics.yaml` or `exam.yaml` imports every test that uses it, a deleted test file removes its test. Worth it once someone else edits content.
- **Object storage for images**, when there is more than one server: `media_url()` points to Cloudflare R2 and `import` uploads there.
