# Slide 1: LearnAI

**HCLTech Personalized Learning Platform**

A learning path built around what you already know and the career you want.

Presented by: `<Name>` | `<Date>`

---

# Slide 2: Problem

- Same course for everyone, whatever their current skill
- Learners don't know what to study next
- Course completion does not prove skill
- Progress toward a career goal is hard to see

---

# Slide 3: Solution

- Learner picks a career goal
- Quizzes measure current skills
- A personal roadmap shows what to learn, in order
- AI creates study material and answers questions
- The roadmap updates as skills improve

---

# Slide 4: How It Works

**Set goal → See roadmap → Study → Take quiz → Track progress**

Each quiz updates the roadmap automatically.

---

# Slide 5: Key Features

| Feature          | What it does                                                        |
| ---------------- | ------------------------------------------------------------------- |
| Learning Roadmap | Ordered milestones with checklist, progress and finish date         |
| Assess & Learn   | Adaptive quizzes and study guides with notes, bookmarks, flashcards |
| AI Tutor         | Chat help with code, diagrams and math                              |
| Skill Explorer   | Visual map of skills and prerequisites                              |
| Analytics        | Skill progress, gaps and career readiness                           |
| Content History  | Saved study guides, ready to reopen                                 |
| Admin Panel      | Manage users, skills and roles; compare learners; audit log         |

---

# Slide 6: Personalized Roadmap

- 10 built-in tech career paths; admins can add more
- Preview any career before making it your goal
- Built from your current skills; updates when the goal or skills change
- Shows the next step, weekly schedule and finish date
- Locked skills show what is needed first
- One click to a study guide or quiz, and back to the roadmap

---

# Slide 7: Role of AI

| AI does              | Fixed rules do                        |
| -------------------- | ------------------------------------- |
| Write quiz questions | Score answers                         |
| Create study guides  | Measure skill level                   |
| Tutor the learner    | Find skill gaps and order the roadmap |

**AI creates content. It never assigns scores.**

---

# Slide 8: Saving AI Tokens and Cost

| Technique           | How it saves                                                          |
| ------------------- | --------------------------------------------------------------------- |
| Rate limiting       | 10 quiz or study-guide AI requests per minute per learner             |
| Question bank       | Saved quiz questions are reused; AI writes only the missing ones      |
| Saved study guides  | Finished sections are never generated again                           |
| Shared cache        | Matching guide requests reuse content for 24 hours                    |
| Duplicate control   | Learners needing the same new questions share one AI call             |
| Token budget        | Tutor sends only relevant context, with a capped reply length         |
| Rules instead of AI | Scoring, skill gaps and roadmaps use no tokens                        |

---

# Slide 9: Architecture

```
Vue 3 Web App
      │  REST API + live streaming
FastAPI Backend
      ├── Skill, quiz and roadmap engines
      ├── AI model router (with failover)
      └── PostgreSQL / SQLite
```

---

# Slide 10: Tech Stack

| Layer      | Technology                              |
| ---------- | --------------------------------------- |
| Frontend   | Vue 3, TypeScript, Tailwind CSS         |
| Backend    | Python, FastAPI, SQLAlchemy, LangGraph  |
| Database   | PostgreSQL (Supabase), SQLite           |
| AI models  | OpenRouter, Gemini, Ollama              |
| Testing    | pytest, Vitest, Playwright, axe-core    |
| Deployment | Vercel                                  |

---

# Slide 11: Security and Quality

- Secure login with role-based access
- Password reset by one-time email link
- Each learner sees only their own data
- Quiz answers are checked on the server
- Rate limiting against misuse
- Automated tests, including accessibility checks

---

# Slide 12: Benefits

| For learners                        | For organizations             |
| ----------------------------------- | ----------------------------- |
| Clear next step                     | Visible skill gaps            |
| No time wasted on known topics      | Compare learner performance   |
| Proof of skill, not just completion | Training aligned to job roles |

---

# Slide 13: Future Scope

| Enhancement                            | Value                                                  |
| -------------------------------------- | ------------------------------------------------------ |
| Smart reminders and weekly study plans | "This week" tasks that fit the learner's weekly hours  |
| Hands-on coding labs with auto-grading | Proves practical skill, not just theory                |
| AI mock interviews                     | Prepares learners for job roles                        |
| Study time tracking                    | More realistic finish dates                            |
| Manager and team dashboards            | Shows team skill gaps for workforce planning           |
| Mobile app and more languages          | Learning anywhere, for more people                     |

---

# Slide 14: Thank You

**Demo and Questions**
