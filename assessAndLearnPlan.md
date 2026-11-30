# Plan: Merge Assessments and Diagnostic Study into "Assess & Learn"

**Status:** stages 1 to 4 are built, and most of stage 5. Not yet released.

| Stage | Status |
| --- | --- |
| 0. Prepare | **Not done:** background question preparation has not been checked on the live site |
| 1. One rule set | Built |
| 2. One quiz path | Built |
| 3. One screen | Built |
| 4. One content step and workspace | Built |
| 5. Clean up | Old web pages and client code removed; documents updated. **The older server routes (`/api/v1/diagnostic-study`, `/learning/*`) are kept** until the new flow is verified live |

**Changed after release (replaces rules R6 and R2's content choice below):** there is one **Generate study material** button, which creates the full study guide. Each quiz has its own guide, and its learning roadmap starts according to the score. The focused plan is no longer offered in the web app; earlier plans remain in Content History.

Decisions taken: every new quiz counts; the name is "Assess & Learn"; four level bands; the admin Questions screen is restored, without its built-in / AI source filter. No database migration was needed.

---

## 1. Problem

Learners see two menu entries that look alike. Both give a quiz and then create study content, but they behave differently.

| | Assessments | Diagnostic Study |
| --- | --- | --- |
| Topic | Skill picked from a list | Any typed topic |
| Questions | 3 to 20 | 10 in the web app |
| Preparing the quiz | Runs in the background with live progress | Waits inside one request |
| Counts toward skill level, readiness and admin comparison | Yes | No |
| Level labels | Four bands (below 50, 50–69, 70–84, 85+) | Three (below 50, 50–79, 80+) |
| Content | Focused or advanced plan | Full 10-section study guide |
| Where content opens | Saved content page | Study workspace |

**Shared already:** question store, grading, attempt tables and saved content sessions. The two experiences can therefore be merged **without a database migration**.

**Effect today:** a score of 82% is "Good" on one screen and "Expert" on the other, and a learner can work hard in Diagnostic Study without their skill level changing.

---

## 2. Goal

One path from "I want to learn or test X" to "here is my result and my learning content".

```text
Choose a skill or type a topic
        │
        ▼
   One quiz (3–20 questions, default 10)
        │
        ▼
   One result page: score, level, concepts, gaps, answer review
        │
        ├── Focused plan      weak concepts, or advanced ones if none   (default)
        └── Full study guide  the whole topic at the learner's level
                    │
                    ▼
            One study workspace  ──►  Content History
```

**Out of scope:** changing how proficiency is calculated, new question types, and the admin panel beyond what this merge requires.

---

## 3. Options considered

| Option | What changes | For | Against | Verdict |
| --- | --- | --- | --- | --- |
| A. Rename and explain | Labels and help text | Very small | Duplicate code and conflicting levels remain | Rejected: does not solve the problem |
| B. One menu, two modes | One screen with a "test" or "study" switch | Moderate work | Learners still choose between two behaviours; two back ends remain | Rejected: hides the duplication |
| C. Rewrite in one release | New screen, API and viewer together | Clean result | High risk, long period without a usable release | Rejected: too risky |
| **D. Merge in stages** | One rule set, then one quiz path, screen, content step and viewer | Each stage can be released and checked | Old and new code coexist for a while | **Recommended** |

---

## 4. Proposed product rules

These are the recommended defaults. Confirm them in section 11.

| # | Rule | Reason |
| --- | --- | --- |
| R1 | **Every new quiz counts** toward the learner's skill level once submitted with at least one answer. | One kind of quiz is easy to understand. An optional "practice" mode would let learners hide poor results from comparisons. |
| R2 | The start screen says so: "This result counts toward your skill level." | No surprises. |
| R3 | **Old Diagnostic Study results never count.** They stay readable and are labelled "not counted". | Learners took them under different rules. |
| R4 | **Knowledge checks inside study content do not count.** | They are taken with the material open. |
| R5 | One level scale everywhere: Needs improvement (below 50), Developing (50–69), Good (70–84), Strong (85+). | Removes conflicting labels. |
| R6 | Focused plan is the default content; full study guide is the second choice. Both can be created for one result. | Keeps the value of both features. |
| R7 | A typed topic that is not yet a skill is added as a **proposed** skill. | Existing behaviour; admins and reviewers can merge or approve it. |
| R8 | The screen does not say whether questions were stored beforehand or newly generated. Remove source badges and "saved questions" counts. | Matches the earlier decision not to show this. |

---

## 5. Design

### 5.1 Screens and routes

| Today | After |
| --- | --- |
| Menu: Assessments, Diagnostic Study | Menu: **Assess & Learn** |
| `/assessments` | Start screen and history (same address) |
| `/assessments/:id` | Quiz and result |
| `/study`, `/study?topic=…`, `/study?session=…` | Redirect to `/assessments` with the same topic, or to the old session |
| `/study/learn/:id` and `/history/:id` | One workspace at `/study/learn/:id`; `/history/:id` redirects to it |

**Start screen:** one search box that suggests skills and accepts free text, a question count, and one **Start** button. History lists new and old attempts together.

**Entry points to update:** Dashboard, Roadmap, Skill Explorer ("Start learning", "Revise", "Assess"), Content History ("New content"), the command palette, assessment links inside study content, and AI tutor links.

### 5.2 Backend

| Area | Change |
| --- | --- |
| Starting a quiz | `POST /api/v1/assessments` accepts a skill **or** a typed topic, using the same topic checks and skill registration as today. Retired skills stay refused. |
| Preparing questions | Use the background lifecycle with live progress for all quizzes. |
| Submitting | One submit endpoint. Whether a result counts depends on the stored attempt kind: `assessment` counts, old `diagnostic` does not. Old open sessions can still be finished. |
| Levels | One function defines the four bands. One mapping converts them to the content generator's Beginner, Intermediate and Expert. |
| Content | `POST /api/v1/assessments/{id}/content` with `type: focused` or `guide`. It reuses an existing session instead of creating a duplicate. |
| Personalisation | `services/personalization.py` reads weak areas only from `diagnostic` attempts. **It must accept the new attempts**, otherwise study guides silently lose personalisation. |
| AI tutor | Update `get_assessment_results`, `open_study_material` and the learner context so they read one history and link to the new screen. |
| Rate limit | Apply the AI generation limit when starting a quiz or content needs the model. |
| History | One list returning both kinds, each marked as counted or not. |

### 5.3 One workspace

The workspace already has bookmarks, notes, "understood" marks, knowledge checks and the progress monitor. The saved content page has versions and follow-up questions.

1. Move versions and follow-ups into the workspace.
2. Make the workspace generate through the **content session endpoints**. Today it calls the study-guide generator directly, which cannot continue a focused plan.
3. Show section tabs from the saved session, so plans and guides both work.
4. Redirect the old saved content page.

---

## 6. Delivery stages

Sizes are rough: **S** small, **M** medium, **L** large.

| Stage | Deliverable | Size | Done when |
| --- | --- | :---: | --- |
| **0. Prepare** | Confirm that the fix for plans after high scores (commit `fbd9f9c`, pushed) works on the live site. Check that background question preparation completes on Vercel. | S | Fix is verified live; a new topic quiz finishes on production |
| **1. One rule set** | Shared level bands; personalisation accepts both attempt kinds | S | The same score shows the same level everywhere |
| **2. One quiz path** | API accepts typed topics; shared submit; combined history; rate limit | M | Both old screens still work; new quizzes count; old ones do not |
| **3. One screen** | Assess & Learn start and result pages; redirects; menu and links | L | One menu entry; every old link lands correctly |
| **4. One content step and workspace** | Content choice; workspace handles plans and guides | L | Plans and guides open, resume and regenerate in one place; saved content is intact |
| **5. Clean up** | Remove the old study page, diagnostic start endpoints, unused quiz routes and client code; update documents and the demo script | M | No unused routes; documents match the product |

**Stage 0 decides stage 2.** If background preparation stalls on serverless hosting, either keep a time-limited wait inside the request or move the backend to an always-running server before continuing.

---

## 7. Testing

| Check | Cover |
| --- | --- |
| Counting | New typed-topic and listed-skill quizzes change proficiency; old diagnostic submissions and knowledge checks do not |
| Levels | Boundaries at 49, 50, 69, 70, 84 and 85 |
| Existing data | Old attempts, saved guides, plans, notes and bookmarks open correctly |
| Redirects | Every old address, including links with a topic or session |
| Content | Focused, advanced and full guide; reuse without duplicates; failed section retry |
| Personalisation | A guide created from a new attempt includes its weak and strong concepts |
| Admin | Performance and comparison include only counted results |
| Browser | Start, submit, generate and study on desktop and mobile, with accessibility scans |

Rewrite the existing diagnostic and assessment tests around the single path. Do not delete a test until its behaviour is covered or deliberately removed.

---

## 8. Success measures

- One menu entry and one result page.
- No place in the product shows a different level for the same score.
- Share of started quizzes that are submitted does not fall after stage 3. Record the current figure first.
- No loss of saved content, notes or history.

---

## 9. Risks

| Risk | Effect | Mitigation |
| --- | --- | --- |
| Trying a new topic now lowers a learner's figures | Learners avoid exploring | Show the notice (R2); confidence stays low after one quiz; comparison needs at least two assessments |
| Typed topics create many near-duplicate skills | Cluttered catalogue | Suggest existing skills first; reviewers merge proposed skills |
| AI-generated questions for new topics are not reviewed | Poor questions affect scores | Automatic checks; retire bad questions. **The admin Questions screen is currently hidden: restore it, or accept that fixes need the API.** |
| Repeating a quiz inflates a level | Unfair comparison | Recently used questions are avoided where enough exist; consider a waiting period if abuse appears |
| Background preparation stops on Vercel | Quiz never becomes ready | Stage 0 check; stalled attempts already close with a retry option |
| Old links break | Frustrated users | Redirects with tests |

---

## 10. Rollback

- Each stage is a separate release and can be reverted on its own.
- No database migration is needed, and old records are not rewritten.
- Skill evidence recorded after stage 2 remains even if the code is reverted. Back up the database before releasing stage 2.

---

## 11. Decisions to confirm

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | Does every new quiz count toward skill level? | Yes (R1) |
| 2 | Keep both focused plan and full study guide? | Yes, focused plan first (R6) |
| 3 | Name of the merged screen? | Assess & Learn |
| 4 | Use the four level bands everywhere? | Yes (R5) |
| 5 | Restore the admin Questions screen before typed-topic results count? | Yes, because those results affect comparisons |
