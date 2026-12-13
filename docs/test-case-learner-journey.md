# Test case: complete learner journey

**ID:** TC-E2E-01
**Covers:** Sign in → Career goal → Skill assessment → Roadmap → Study and AI tutor → Quiz → Progress, and back to the roadmap
**Automated version:** `web/e2e/learner-journey.spec.ts`

## Objective

Check that one new learner can complete the whole flow, and that a quiz result changes the skill level, roadmap, dashboard and analytics.

## Preconditions

- API running on http://localhost:8000 and web app on http://localhost:5173.
- One AI provider configured in `.env` (needed for the study guide and tutor).
- A **new account**, so there is no earlier progress.

## Test data

| Field | Value |
| --- | --- |
| Name | Priya Test |
| Email | any unused address, e.g. `priya.test+1@example.com` |
| Password | `password-123` |
| Career goal | AI Engineer |
| Hours per week | 5 |
| Skill tested | SQL (target level 2.0) |
| Quiz length | 10 questions |

## Steps and expected results

| # | Flow stage | Action | Expected result | Pass/Fail |
| --- | --- | --- | --- | --- |
| 1 | Sign in / Register | Open `/register`, create the account | Dashboard shows "Welcome, Priya". Career readiness asks you to set a career goal | |
| 2 | Career goal | **Set career goal** → AI Engineer, 5 hours → **Save goal** | "Career goal saved". Dashboard shows AI Engineer | |
| 3 | Career goal | Open **Roadmap** | AI Engineer roadmap. SQL is "Up next"; PostgreSQL is "Locked" | |
| 4 | Skill assessment | **Assess & Learn** → skill `SQL`, 10 questions → **Start**. Answer all correctly (see answer key) → **Submit** | Score 100%. Card says SQL needs 1 more quiz | |
| 5 | Roadmap | **Back to roadmap** | SQL is "In progress" with "Score well on 1 more quiz". PostgreSQL is no longer locked | |
| 6 | Study material | On SQL, **Start learning** | Study guide opens and its sections are written until "Complete" | |
| 7 | Study material | **Mark as Understood** on one section | Button changes to "Understood" | |
| 8 | AI tutor | **AI Tutor** → ask "Explain SQL joins" | A reply streams in and is saved in the conversation list | |
| 9 | Quiz and evaluation | Take a second 10-question SQL quiz, all correct | Score 100%. Card says SQL is completed | |
| 10 | Progress | **Back to roadmap** | SQL is under "Completed". Summary shows 1 milestone done | |
| 11 | Progress | Open **Dashboard**, then **Analytics** | 2 assessments done. SQL appears in the proficiency and progression charts | |

## Additional checks

| ID | Action | Expected result | Pass/Fail |
| --- | --- | --- | --- |
| N-01 | With another new account, submit a SQL quiz with all answers wrong | Score 0%. SQL is not completed; PostgreSQL stays locked | |
| N-02 | On Roadmap, pick Data Engineer in the **Career** list | Preview shown; dashboard goal stays AI Engineer | |
| N-03 | Click **Make this my goal** | Dashboard, Roadmap and Skill Explorer all show Data Engineer | |
| N-04 | Sign in with a wrong password | An error message; no access | |
| N-05 | Sign out, then open `/roadmap` | Redirected to sign in | |

## Result

| Tester | Date | Build or commit | Overall result | Notes |
| --- | --- | --- | --- | --- |
| | | | | |

## Answer key: SQL

The quiz picks 10 of these 12 built-in questions, and the option order may differ from run to run, so match the answer text.
A database with extra AI-written SQL questions may show ones that are not listed.

| # | Question | Correct answer |
| --- | --- | --- |
| 1 | Which clause filters rows before grouping? | WHERE |
| 2 | Which join returns every row of the left table, with NULLs where the right table has no match? | LEFT JOIN |
| 3 | After changing a LEFT JOIN to an INNER JOIN, a report shows fewer customers. Why? | Customers with no matching orders are no longer returned |
| 4 | How does COUNT(column) differ from COUNT(*)? | COUNT(column) ignores NULLs in that column |
| 5 | What does `SELECT * FROM t WHERE c = NULL` return? | No rows, because comparing with NULL is never true |
| 6 | In standard SQL, what is wrong with `SELECT dept, name, COUNT(*) FROM emp GROUP BY dept`? | `name` is neither grouped nor aggregated |
| 7 | Which predicate can use a plain B-tree index on last_name? | last_name = 'Smith' |
| 8 | What does `ROW_NUMBER() OVER (PARTITION BY dept ORDER BY salary DESC) = 1` select? | One top-paid employee per department |
| 9 | A transaction fails halfway. Which ACID property ensures none of its changes persist? | Atomicity |
| 10 | What is a common reason to use a WITH (CTE) query? | To name a sub-query for readability or recursion |
| 11 | `SELECT * FROM orders WHERE customer_id = 42 ORDER BY created_at DESC LIMIT 10` is slow on 50M rows. What is the best first step? | Create a composite index on (customer_id, created_at) and check EXPLAIN |
| 12 | Storing comma-separated tags in one column mainly violates which normal form? | First (atomic values) |
