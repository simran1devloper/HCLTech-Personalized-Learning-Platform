# Demo Video Script: HCL Personalized Learning Platform

**Length:** about 7 minutes including on-screen actions (roughly 5 to 6 minutes of speaking).
**How to use:** read the **Say** text aloud while doing the **Show** steps.

---

## 1. Introduction (0:00 – 0:40)

**Show:** the sign-in page.

**Say:**
> Hello. Today I'm going to walk you through the HCL Personalized Learning Platform, which we call LearnAI.
>
> Most training gives everyone the same material, and it's hard to tell what a person has actually learned. LearnAI works differently. It measures what each learner knows, finds the gaps, and builds a learning path around them.
>
> One principle runs through the whole product: scores come from assessment evidence and fixed rules. The AI helps people learn, but it never decides how good someone is.

---

## 2. Dashboard and career goal (0:40 – 1:20)

**Show:** sign in as a demo learner. Open **Set career goal**, choose a role, and save.

**Say:**
> This is the learner's dashboard. The first step is to choose a career goal. We currently offer ten roles, including AI Engineer, Data Engineer, DevOps Engineer and Software Engineer.
>
> Once the goal is saved, the dashboard shows career readiness, assessed skills, recent activity and the recommended next action. Where there isn't enough data yet, the platform says so instead of inventing a number.

---

## 3. Skill Explorer (1:20 – 1:55)

**Show:** open **Skill Explorer**. Select the career, then click one skill to show its prerequisites.

**Say:**
> The Skill Explorer shows how skills connect. Before someone learns an advanced topic, they can see what they need to know first.
>
> Selecting a skill shows the learner's current level, its prerequisites, and what it unlocks. This lets learners understand why a particular skill is recommended.

---

## 4. Assess & Learn: the quiz (1:55 – 3:00)

**Show:** open **Assess & Learn**, type a skill, select 5 questions, click **Start**. Answer them, click **Submit**, and show the results. Point at **Generate My Personalized Learning Plan** and **Full study guide**.

**Say:**
> Assess and Learn is where learners test themselves and then study. They can pick a listed skill or type any topic. Answers are saved automatically, so a page refresh doesn't lose progress.
>
> After submitting, we get the score, a breakdown by concept, and the specific gaps. Grading happens on the server, and the correct answers are never sent to the browser while the quiz is open.
>
> Each result becomes evidence. Skill level is measured on a scale from zero to five, with a confidence score that shows how much evidence supports it. Recent and harder work counts for more.
>
> From the same result, the learner chooses a focused plan on their weak areas, or a full study guide. Someone who did well gets a more advanced plan.

---

## 5. Roadmap (3:00 – 3:30)

**Show:** open **Roadmap**. Click **Generate roadmap** if there isn't one, then point at the milestones and **Re-plan**.

**Say:**
> The roadmap turns the career goal into ordered milestones, respecting prerequisites. As new results arrive, it can be re-planned. Completed work is kept, and each version can be compared with the previous one.

---

## 6. Study workspace (3:30 – 4:15)

**Show:** open a study session you prepared earlier from **Content History**. Show the section tabs, **Bookmark**, notes and a knowledge check.

**Say:**
> All learning content opens in one workspace. I prepared this one earlier to save time.
>
> A full study guide includes a summary, key concepts, a detailed explanation, practical guidance, flashcards and recommendations. Learners can bookmark sections, add notes, mark what they've understood, check their knowledge and ask follow-up questions.
>
> If one section fails to generate, only that section needs to be retried, and earlier versions are kept.

---

## 7. AI Tutor (4:15 – 4:55)

**Show:** open **AI Tutor**, choose a mode such as **Learn** or **Code**, and ask: "Explain async and await with a Python example."

**Say:**
> The AI Tutor answers questions as the response is generated. It supports different modes, such as learning, coding, practice, interview preparation and system design, and several experience levels.
>
> It can show formatted code, diagrams and formulas. It uses the learner's own goal and progress to make answers relevant, and conversations are saved for later.

---

## 8. History and analytics (4:55 – 5:20)

**Show:** open **Content History**, then **Analytics**.

**Say:**
> All generated material is saved in Content History, where it can be searched, reopened or archived.
>
> Analytics shows progress over time: skill growth, weekly activity, assessment accuracy, consistency and readiness for the chosen role.

---

## 9. Administration (5:20 – 6:25)

**Show:** sign in as a demo admin. Open **Users**. Then open **Compare learners**, choose **Skill** and a skill, select two demo learners and click **Compare selected**. Open one learner's performance. Briefly show **Manage skills**, **Career roles** and **Audit log**.

**Say:**
> Now the administrator view. Admins can manage accounts: grant access roles, disable a user, or permanently delete a user and their learning data.
>
> This comparison screen shows who is doing better on a particular skill or career role. We designed it to be fair. Only graded assessments count, self-reported results are ignored, and learners without enough data are not ranked. The written findings follow fixed rules, so they can be explained.
>
> I can also open one learner's performance and see the same figures that learner sees.
>
> Reviewers and admins can maintain skills and career roles as business needs change. Important actions, including who viewed a learner's performance, are recorded in the audit log.

---

## 10. Technology and closing (6:25 – 7:10)

**Show:** return to the dashboard. Press **Ctrl+K**, then switch between the light and dark themes.

**Say:**
> On the technical side, the web application is built with Vue and TypeScript, and the service behind it uses Python and FastAPI. Data is stored in PostgreSQL on Supabase, and the application is deployed on Vercel. The AI provider can be changed through configuration.
>
> For security, passwords are stored only as secure hashes, permissions are checked on the server, requests are rate limited, and each learner can reach only their own data. Admin access is the controlled exception, and it is logged.
>
> There is still work ahead. We plan an admin overview with AI usage and cost reporting, and screens for feedback and background jobs. Coding answers that need to be executed are not yet scored. Before wider use, we also need a privacy notice that tells learners their performance can be viewed and compared.
>
> To summarize: LearnAI measures real ability, shows the gaps, and guides each person toward their goal. Thank you. I'm happy to take your questions.

---

## Before recording

- [ ] Open the live site and check that sign-in works.
- [ ] Use **demo accounts and demo data only**. The Users and Compare screens show names and email addresses.
- [ ] Prepare one admin account and two learners. Give each learner **two assessments on the same skill** (5 or more questions each), so they can be ranked.
- [ ] Generate one study session in advance and run one test tutor question. Generation can be slow.
- [ ] Skip the **Improvement** comparison tab: it needs results at least 7 days apart.
- [ ] Close `.env`, Vercel and Supabase tabs, password managers and notifications.
- [ ] Rehearse once with a timer.

## Likely questions

| Question | Short answer |
| --- | --- |
| Can the AI change a learner's score? | No. Scores come from graded evidence and a fixed calculation. |
| Is readiness a hiring prediction? | No. It shows how well the evidence covers a role's required skills. |
| What does AI content cost? | We estimate about a third of a US cent per full study guide with the model we measured against, excluding retries and tutor chat. Check the provider's billing for actual figures. |
| Can it scale? | It has not been load tested in production yet. |
| Who can see learner data? | The learner, and administrators. Admin views of performance are logged. |
