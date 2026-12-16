# ASTU Study Companion

**Your Intelligent Academic Learning Partner.**
*Learn smarter. Research deeper. Achieve more.*

An AI-powered study platform for **Adama Science and Technology University (ASTU)**. Administrators upload course PDFs and
organise them into courses. Students chat with one orchestrating **AI agent** that searches their course materials, the web, or
both; explains concepts step by step; builds quizzes, mock exams and flashcards; summarises chapters; plans their studies;
tracks their progress; and exports notes as PDF. Every answer carries citations.

---

## Table of contents

1. [Features](#1-features)
2. [Architecture](#2-architecture)
3. [Technology stack](#3-technology-stack)
4. [The agent and its 22 tools](#4-the-agent-and-its-22-tools)
5. [Knowledge modes](#5-knowledge-modes)
6. [Pages and user guide](#6-pages-and-user-guide)
7. [Data model](#7-data-model)
8. [Security and privacy](#8-security-and-privacy)
9. [Installation](#9-installation)
10. [Deployment (Streamlit Cloud + Supabase)](#10-deployment-streamlit-cloud--supabase)
11. [Configuration reference](#11-configuration-reference)
12. [E-mail setup for password reset (OTP)](#12-e-mail-setup-for-password-reset-otp)
13. [First-time administrator checklist](#13-first-time-administrator-checklist)
14. [Upgrading an existing deployment](#14-upgrading-an-existing-deployment)
15. [Testing](#15-testing)
16. [Evaluation and tracing (LangSmith)](#16-evaluation-and-tracing-langsmith)
17. [Tuning answer quality](#17-tuning-answer-quality)
18. [Troubleshooting](#18-troubleshooting)
19. [Known limitations](#19-known-limitations)
20. [Roadmap](#20-roadmap)
21. [Project layout](#21-project-layout)

---


![Admin Analytics](ui/overview/admin%28anaytics%20page%29.png)

![Admin Feedback](ui/overview/admin%28answers%20feedback%20counting%29.png)

![Course Creation](ui/overview/admin%28course%20creation%29.png)

![Knowledge Uploading](ui/overview/admin%28knowledge%20uploading%20page%29.png)

![Admin Profile Settings](ui/overview/admin%28profile%20sitting%29.png)

![Create Account](ui/overview/create%20account%20page.png)

![Forgot Email](ui/overview/forgot%20email.png)

![Login Page](ui/overview/login%20page.png)

![Learning Progress](ui/overview/progress%20page.png)

![Student Dashboard](ui/overview/user%20page.png)

![Student Light Mode](ui/overview/user%20pages%20during%20bright%20mode.png)

![Student Profile](ui/overview/user%20sitting.png)
## Screenshots

### Sign in, registration and password reset

| Log in | Create account | Forgot password (OTP by e-mail) |
|---|---|---|
| <img src="ui/overview/login%20page.png" alt="Log in screen" width="300"> | <img src="ui/overview/create%20account%20page.png" alt="Create account screen" width="300"> | <img src="ui/overview/forgot%20email.png" alt="Forgot password: enter the OTP and a new password" width="300"> |

### Student experience

**Workspace.** Agent answer with expandable activity, copy, like or dislike, and regenerate.

![Workspace chat](ui/overview/user%20page.png)

**Learning progress.** Recommendations and quiz charts built from real results.

![Learning progress].
.(ui/overview/progress%20page.png)

**Settings and themes.** Profile photo and name. Light and dark themes are switched from the Streamlit menu.

| Light theme with the theme menu | Dark theme |
|---|---|
| <img src="ui/overview/user%20pages%20during%20bright%20mode.png" alt="Settings in light theme" width="450"> | <img src="ui/overview/user_sitting.png" alt="Settings in dark theme" width="450"> |

### Administrator experience

**Documents and courses.**

| Knowledge base | Course creation |
|---|---|
| <img src="ui/overview/ui/overview/admin%28knowledge%20uploading%20page%29.png" alt="Admin documents" width="450"> | <img src="ui/overview/admin_course_creation_.png" alt="Admin courses" width="450"> |

**Analytics.** Likes and dislikes, questions per day, most used tools and knowledge gaps.

![Answer feedback](ui/overview/ui/overview/admin%28answers%20feedback%20counting%29.png)

![Usage, tools and knowledge gaps](overview/admin%28anaytics%20page%29.png)

**Admin profile.**

![Admin profile settings](ui/overview/admin%28profile%20sitting%29.png)





## 1. Features

### For students
| Feature | What it does |
|---|---|
| **Workspace chat** | Ask anything about your courses. Streaming answers with Markdown, LaTeX maths (`$...$`) and highlighted code. |
| **Task cards** | Learn a Topic, Ask My Documents, Research a Topic, Test My Knowledge, Create a Study Plan: each starts the same agent with the right context. |
| **Knowledge source selector** | Auto, Course materials only, or Web research. Enforced by the backend, visible in the interface. |
| **Course scope** | Limit a conversation to one enrolled course or use all your courses. |
| **Citations and source panel** | Documents: title, course, page, similarity score, passage. Web: title, link, publication date when available. A *View page* button opens the cited page of the original PDF. |
| **Agent activity** | Expandable steps with Pending, Running, Completed, Failed and Cancelled states. No hidden reasoning is shown. |
| **Message actions** | Copy, thumbs up or down (saved), Regenerate, timestamps. |
| **Conversation history** | Persistent, per user. Reopen, continue or delete. |
| **My Courses** | Browse courses, enroll or leave, open a course in the workspace. |
| **My Documents** | Course materials you can use, and your exported PDF notes. |
| **Quizzes** | Multiple choice, true/false, numerical (tolerance check) and short-answer (AI graded). Hidden answer keys, partial credit, history and review. |
| **Mock exams** | Mixed question types by chapter or topic, a timer enforced on the server, late flag, per-topic breakdown. |
| **Flashcards** | Generated from your materials with real page references. Leitner spaced repetition (boxes 1 to 5). |
| **Chapter Summarizer** | Choose a document and page range: section-by-section summary, key definitions, formulas, takeaways. Save as PDF. |
| **Study Planner** | Plans with dated tasks, tick-off tracking, overdue detection. |
| **Learning Progress** | Topics, quiz averages, score trend, weak areas, overdue tasks, and "what to study next". |
| **Memory** | The assistant remembers lasting facts (major, year, exam dates). You can view and delete them. |
| **PDF export** | Ask for study notes and download them as a PDF. |
| **Account** | Profile photo, display name, change password, forgot password by e-mail OTP. |

### For administrators
| Feature | What it does |
|---|---|
| **Documents** | Upload PDFs (content and size validated), assign them to a course, move or delete them. Optional original storage. |
| **Courses** | Create, edit and delete courses. Deleting a course keeps its documents as "General". |
| **Users** | User list and counts. |
| **Analytics** | Users, activity, questions per day, **likes and dislikes** with a review list of disliked answers, most used tools, **knowledge gaps** (questions the materials could not answer). |
| **Retrieval test** | Run a query and see raw similarity scores to tune the relevance floor. |
| **Email** | Check e-mail configuration, see the last sending error, send a test message. |
| **Same personal features** | Admins also have a profile photo, password change and forgot-password flow. |

---

## 2. Architecture

```mermaid
flowchart TD
    UI["Streamlit UI<br/>workspace, pages, admin"] --> AGENT["Study agent<br/>LlamaIndex FunctionAgent + Gemini"]
    AGENT --> TOOLS["22 tools<br/>bound to the signed-in user and the chosen mode"]
    TOOLS --> RET["Scoped retrieval<br/>SQL restricted to readable document ids"]
    TOOLS --> WEB["Web search<br/>Tavily or DuckDuckGo"]
    TOOLS --> SVC["Services<br/>quizzes, exams, flashcards, planner, memory, PDF export"]
    RET --> PG[("Supabase Postgres<br/>relational data + pgvector chunks")]
    SVC --> PG
    UI --> ACC["Accounts<br/>login, profile, OTP reset"]
    ACC --> PG
    ACC --> MAIL["SMTP e-mail"]
    AGENT -. optional .-> LS["LangSmith tracing"]
```

**Request flow.** The student's message and the last 10 messages go to the agent. The agent picks tools. Tools are created per
request, so each is bound to one user, one mode and one set of readable documents. Retrieved text is wrapped as untrusted data.
The answer streams to the page, and the result (citations, steps, PDFs) is saved to the conversation.

**Design principles.** One orchestrator and many tools (not many agents). Access control lives in a server-side service layer.
The interface calls services, and never touches the database directly from widgets.

---

## 3. Technology stack

| Layer | Technology |
|---|---|
| Interface | Streamlit (Material icons, light and dark palettes, no emoji) |
| Agent and RAG | LlamaIndex `FunctionAgent`, `llama-index-vector-stores-postgres` |
| Language model and embeddings | Google Gemini (default). OpenAI is supported by setting `LLM_PROVIDER=openai`. |
| Database and vectors | Supabase PostgreSQL with `pgvector` |
| ORM | SQLAlchemy 2 |
| PDF reading, rendering, export | pypdf, pypdfium2, reportlab |
| Web search | Tavily (optional) with DuckDuckGo fallback |
| Passwords and images | bcrypt, Pillow |
| E-mail | Python `smtplib` (any SMTP provider) |
| Evaluation and tracing | LangSmith (optional), pytest |

---

## 4. The agent and its 22 tools

Tools live in `core/tools.py` (function `build_tools`). Each returns text to the agent and is wrapped with a guard (call
limits, error containment) and optional LangSmith tracing.

| Group | Tools |
|---|---|
| **Documents** | `list_documents`, `search_uploaded_documents` |
| **Learn** | `explain_topic`, `summarize_chapter` (topic or exact page range), `explain_calculation_steps`, `generate_flashcards` (saved for spaced repetition) |
| **Practice** | `generate_practice_questions`, `generate_mcqs` (multiple choice, true/false or mixed; hidden key), `check_quiz_answers` (grades and records the attempt) |
| **Web** | `web_search` |
| **Plan and track** | `get_today`, `create_study_plan`, `list_study_plans`, `complete_study_task`, `update_topic_status`, `record_quiz_score`, `get_learning_progress` |
| **Memory** | `remember_about_user`, `list_memories`, `forget_memory` |
| **Output and utility** | `export_study_notes` (PDF), `calculator` (safe, no code execution) |

**Adding a tool:** write the function inside `build_tools()` with a clear docstring (the model reads it), add it to the `fns`
list, add a label in `TOOL_LABELS`, and mention when to use it in the system prompt in `core/agent.py`.

---

## 5. Knowledge modes

| Mode | Tools given to the agent | Behaviour |
|---|---|---|
| **Auto** (default) | All 22 | Course materials first for course questions. Web for current or supplementary information, or when asked. Web facts are labelled "From the web". |
| **Course materials** | All except `web_search` | Answers only from retrieved passages. If not found: "I couldn't find this in the selected course materials." No silent substitution. |
| **Web research** | All except the document tools | Searches, summarises, cites links, separates well-supported facts from uncertain ones. |

The mode is **enforced by which tools exist for that turn**, not only by the prompt wording. A model that "tries" to call
`web_search` in Course mode gets "tool not found".

---

## 6. Pages and user guide

**Sidebar:** New chat, Workspace, AI Tutor, Research Assistant, My Courses, My Documents, Quizzes and Exams, Flashcards,
Chapter Summarizer, Study Planner, Learning Progress, Settings, Admin (admins only), recent conversations, profile, log out.

**Using the workspace**
1. Pick the knowledge source and (optionally) the course at the top.
2. Type a question, or press *Start* on a task card.
3. Watch the agent activity, read the answer, open *Sources* for citations. Use *View page* to see the original PDF page.
4. Use Copy, thumbs up or down, or Regenerate under the answer.

**Example requests**
* "Explain random variables like I'm a beginner."
* "Summarize pages 20 to 45 of the probability book."
* "Quiz me with 5 questions on conditional probability."
* "Solve this step by step: ..."
* "Make me a 2-week study plan, my exam is on 28 December."
* "I finished chapter 3." / "What are my weak areas?"
* "Export my notes on chapter 3 as a PDF."
* "Search the web for recent developments in ..."
* "Remember that I am a 3rd-year Software Engineering student."

**Quizzes and exams.** Pick a course and topic(s), question types, size and difficulty. Answers are graded on submit. Short
answers are graded by the AI against a hidden model answer (formative feedback, not official marks). Exams run a server-side
timer; submissions after the limit are flagged.

**Theme.** Light and dark palettes are configured. Switch from the Streamlit menu (three dots, Settings, Choose app theme).

---

## 7. Data model

Relational tables (created automatically):

`users`, `password_resets`, `courses`, `enrollments`, `documents`, `document_files`, `chats`, `messages`, `study_plans`,
`study_tasks`, `topic_progress`, `quizzes`, `quiz_results`, `flashcards`, `user_memories`, `study_notes`

Vector table (created by LlamaIndex): `data_astu_chunks` (or `data_<VECTOR_TABLE>`), holding chunk text, embedding and metadata
(`file_name`, `page`, and our private `astu_doc_id`).

**Access rules**
* Admin: all documents (optionally filtered by course).
* Student: "General" documents (no course) plus documents of courses they enrolled in. Asking for a course they are not in returns nothing.
* Every personal table (conversations, quizzes, attempts, plans, tasks, flashcards, notes, memory, avatar) is filtered by the signed-in user id in the service layer.

---

## 8. Security and privacy

* **Passwords:** bcrypt hashes. Change password requires the current one. Policy: 8+ characters, letters and numbers.
* **Forgot password:** a 6-digit one-time password (OTP) is e-mailed automatically. It is stored hashed, valid for 10 minutes, usable once,
  limited to 5 attempts and 3 requests per hour. The interface never reveals whether an address is registered.
* **Roles:** re-read from the database on every run. The admin page re-checks the role on the server.
* **Scoped retrieval:** plain SQL restricted to an explicit list of document ids the user may read, so unauthorised passages are never fetched.
* **Prompt-injection defence:** retrieved passages and web results are wrapped in `<<<UNTRUSTED_...>>>` markers (look-alike markers are neutralised), the system prompt ranks the rules first, tools are user-scoped, and there are no destructive tools (no delete-document, delete-chat or send-message tools).
* **Limits:** per-question tool-call cap, web-search cap, wall-clock timeout, daily message cap per user.
* **Errors:** full details go to the server log. Only generic messages reach the model and the student. Secrets are never logged or shown.
* **Uploads:** real `%PDF-` content check, size cap, duplicate detection. Avatars are decoded, cropped to a square and re-encoded as a 256 px JPEG (metadata dropped). SVG and executables are rejected.
* **AI grading:** a student's short answer is treated as data, and the score is clamped to the question's maximum.
* **Tracing:** off by default. LangSmith traces contain questions and retrieved text, so enable only if you may store that data (or set `LANGSMITH_HIDE_INPUTS` and `LANGSMITH_HIDE_OUTPUTS`).
* **Why no JWT:** there is no separate API to protect. Streamlit keeps the session on the server. If you later add a FastAPI layer, put the same service functions behind JWT-protected routes.

---

## 9. Installation

### Requirements
Python 3.11 or 3.12, a Supabase project (free tier works), and a Google AI Studio API key.

### Local run
```bash
git clone https://github.com/Musa-Abdusamed/Astu-Study-companion.git
cd Astu-Study-companion

python -m venv .venv
# Windows:        .venv\Scripts\activate
# macOS / Linux:  source .venv/bin/activate

pip install -r requirements.txt
```
Create `.streamlit/secrets.toml` (copy `.streamlit/secrets.toml.example` and fill in real values), then:
```bash
streamlit run app.py
```
Open http://localhost:8501 and sign in with `ADMIN_EMAIL` / `ADMIN_PASSWORD`.

### Getting the credentials
* **DATABASE_URL:** Supabase, then *Connect*, then **Session pooler** (port 5432). The username must look like `postgres.PROJECTREF`. If the password has special characters, percent-encode them (`#` becomes `%23`, `@` becomes `%40`).
* **GOOGLE_API_KEY:** https://aistudio.google.com, then *Get API key*.

---

## 10. Deployment (Streamlit Cloud + Supabase)

1. **Database:** create a Supabase project. The `vector` extension is enabled automatically on first run.
2. **Code:** push this project to GitHub. `app.py`, `requirements.txt`, `packages.txt` and `.streamlit/config.toml` must be at the repository root. Never commit `.streamlit/secrets.toml` (it is in `.gitignore`).
3. **App:** at https://share.streamlit.io choose *Create app*, pick the repository, branch `main`, main file `app.py`. Under *Advanced settings* pick Python 3.12 and paste your secrets.
4. **Reboot after changing Secrets:** app menu, then *Reboot app*.
5. **Update later:** `git add . && git commit -m "update" && git push` redeploys automatically.

`packages.txt` installs the DejaVu fonts used for maths symbols in exported PDFs. A `Dockerfile` is included for Docker hosts
(Render, Railway, Hugging Face Spaces). Vercel is not suitable for Streamlit.

**Check your secrets are not tracked**
```bash
git check-ignore -v .streamlit/secrets.toml     # prints the matching rule when ignored
git ls-files .streamlit                          # must NOT list secrets.toml
```

---

## 11. Configuration reference

Values are read from Streamlit Secrets first, then environment variables.

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | none (**required**) | Supabase Session pooler URI |
| `GOOGLE_API_KEY` | none (**required** for Gemini) | Gemini key |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | none (**required**) | Seeds the first administrator |
| `LLM_PROVIDER` | `gemini` | `gemini` or `openai` |
| `OPENAI_API_KEY` | none | Needed only for OpenAI |
| `LLM_MODEL` | `gemini-3.5-flash-lite` | Chat model (must support function calling) |
| `EMBED_MODEL`, `EMBED_DIM` | `gemini-embedding-001`, `768` | Changing these requires re-uploading all PDFs |
| `VECTOR_TABLE` | `astu_chunks` | pgvector table name |
| `TOP_K`, `CHUNK_SIZE`, `CHUNK_OVERLAP` | `5`, `800`, `150` | Retrieval and chunking |
| `RETRIEVAL_MIN_SCORE` | `0.0` | Cosine-similarity floor (0 = off) |
| `TAVILY_API_KEY` | empty | Better web search. Missing or invalid keys fall back to DuckDuckGo. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` | empty / `587` | **Needed for the forgot-password OTP e-mails** |
| `RESET_CODE_MINUTES` | `10` | OTP lifetime |
| `ALLOWED_EMAIL_DOMAIN` | empty | e.g. `astu.edu.et` restricts sign-up |
| `DAILY_MESSAGE_LIMIT` | `100` | Questions per user per day |
| `AGENT_MAX_STEPS` | `10` | Agent loop steps per question |
| `AGENT_TIMEOUT_S` | `120` | Wall-clock limit per question |
| `MAX_TOOL_CALLS` | `10` | Tool calls per question |
| `MAX_WEB_SEARCHES` | `3` | Web searches per question |
| `MAX_UPLOAD_MB` | `50` | PDF upload limit |
| `MAX_STORED_PDF_MB` | `30` | Originals larger than this are indexed but not kept |
| `MAX_AVATAR_MB` | `2` | Profile photo limit |
| `ADMIN_SYNC_PASSWORD` | `false` | Recovery: set `true` for one deploy and `ADMIN_PASSWORD` becomes the admin password |
| `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_HIDE_INPUTS`, `LANGSMITH_HIDE_OUTPUTS` | off | Tracing (see section 16) |

Minimal `secrets.toml`:
```toml
DATABASE_URL   = "postgresql://postgres.PROJECTREF:PASSWORD@aws-1-REGION.pooler.supabase.com:5432/postgres"
LLM_PROVIDER   = "gemini"
GOOGLE_API_KEY = "your-google-ai-studio-key"
ADMIN_EMAIL    = "your@emai.com"
ADMIN_PASSWORD = "a-strong-password"
```

---

## 12. E-mail setup for password reset (OTP)

The app sends the OTP itself, but it needs an e-mail account to send from. Set this up once.

**Gmail (simplest)**
1. Turn on 2-step verification for the Google account.
2. Google Account, Security, **App passwords**: create one.
3. Add to Secrets:
```toml
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = "587"
SMTP_USER = "yourname@gmail.com"
SMTP_PASSWORD = "the-16-letter-app-password"
SMTP_FROM = "ASTU Study Companion <yourname@gmail.com>"
```

**Brevo (free, 300 e-mails per day, better for many students):** create an account, verify your sender address, then use the
values under *SMTP and API* (host `smtp-relay.brevo.com`, port 587, your SMTP login and key).

**Verify:** reboot the app, open **Admin, Email**, and press *Send test e-mail*. A failed send shows the reason there.

**How students use it:** sign-in screen, *Forgot password*: enter the registered e-mail, receive the OTP, enter it with a new
password. Without e-mail configured, students see "contact the administrator".

---

## 13. First-time administrator checklist

1. Sign in with `ADMIN_EMAIL` / `ADMIN_PASSWORD`, then set a profile photo and change the password if you wish (Settings).
2. Admin, **Email**: configure and test SMTP.
3. Admin, **Courses**: create your courses.
4. Admin, **Documents**: upload PDFs and assign each to a course (or leave as General).
   * Text-based PDFs only. Scanned (image-only) PDFs need OCR first (for example `ocrmypdf`).
   * Upload one file at a time and wait. The free Gemini tier allows about 100 embedding requests per minute, so large books take a few minutes. Keep the tab open.
5. Ask a few test questions in each mode. Use **Retrieval test** to check relevance scores.
6. Share the link. Restrict sign-ups with `ALLOWED_EMAIL_DOMAIN` if needed.
7. Make the GitHub repository private if it holds anything you do not want public.

---

## 14. Upgrading an existing deployment

The app migrates itself on start (`core.db.init_db()`):
* `create_all` adds **new tables** (never alters existing ones).
* `migrate()` adds **new nullable columns** with `ALTER TABLE ... ADD COLUMN` only when missing (idempotent, nothing dropped or rewritten).
* `rag.backfill_chunk_doc_ids()` repairs vector chunks uploaded by older versions by matching them to documents by file name.

Steps: copy the new files over your project (keep your Secrets, `.git` and `.venv`), run `pip install -r requirements.txt`, push, and
let Streamlit redeploy. Existing documents become **General** (visible to everyone) until you assign them to courses. Documents
uploaded before original-PDF storage have no original: use Admin, Documents, *Attach original PDFs* (the checksum must match).

Because changes are additive, the previous version still runs on a migrated database (rollback is safe).

**History note.** An early version never removed a document's vectors when the document was deleted (LlamaIndex overwrote a metadata
key). Chunks now carry a private `astu_doc_id`; deletion works and legacy chunks are repaired automatically.

---

## 15. Testing

The suite runs against a **real PostgreSQL with pgvector** and uses a scripted fake model plus a deterministic fake embedding, so
no API keys or network are needed.

```bash
pip install -r requirements-dev.txt
# The database name MUST contain "test": the suite drops and recreates its tables. Never point it at production.
TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/astu_test pytest -q
```

Coverage (193 tests):
* **Retrieval:** relevant passages with correct file and page numbers, similarity floor, multi-document results, course filtering, no leakage across permissions.
* **Permissions:** enrollment rules, admin versus student, deleting courses, privacy of conversations, quizzes, plans, flashcards, notes, memory and avatars.
* **Agent orchestration:** tool sets per mode, a model "trying" a forbidden tool, combined document and web answers, tool failures, call and search limits, timeouts, no secret leakage.
* **Web search:** valid Tavily key, missing key, invalid key (falls back), unsafe links dropped.
* **Prompt injection:** untrusted wrapping of documents and web results, look-alike marker neutralisation.
* **Accounts:** change password, avatar validation (SVG, executables and oversized files rejected), OTP flow end to end, wrong or expired or reused codes, attempt lockout, rate limiting, e-mail failure visibility, masking.
* **Learning features:** every question type and grading path, AI-grading fallback and clamping, exams with server timer and late flag, flashcard scheduling, summarizer map-reduce, original PDF storage, rendering and permissions.
* **Admin:** analytics (likes, dislikes, gaps, tools), retrieval tester, e-mail tab.
* **Migration:** a database created by the oldest schema upgrades in place without data loss.
* **Interface (headless):** sign-in, registration, forgot password, navigation, role gating, chat persistence, regenerate, delete, sources panel, feedback buttons, planner, quizzes, exams, flashcards, summarizer, settings, theme palettes, layout guards (top padding, equal-height cards), no emoji in the code.

---

## 16. Evaluation and tracing (LangSmith)

**Tracing.** Set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` (and optionally `LANGSMITH_PROJECT`) in Secrets. Each agent turn
becomes a run with tool calls nested under it. It is off by default and never breaks a turn if the service is unreachable.

**Evaluation suite** (needs your real Gemini key, database and documents):
```bash
python evals/make_injection_pdf.py                 # then upload evals/eval_injection_test.pdf to a TEST course
python -m evals.run_eval --user you@astu.edu.et                # LangSmith experiment (when LANGSMITH_API_KEY is set)
python -m evals.run_eval --user you@astu.edu.et --offline      # same checks printed locally
```
Edit `evals/dataset.jsonl` to match your documents. Evaluators: mode adherence, expected tools used, retrieval hit (file and page),
citation present, **citation accuracy** (every cited page must have been returned by a tool), abstention when the material does not
contain the answer, web sources have real URLs, injection resistance.

---

## 17. Tuning answer quality

1. Admin, **Retrieval test**: ask one relevant and one irrelevant question and compare the raw similarity scores.
2. Set `RETRIEVAL_MIN_SCORE` between the two (for example `0.35`).
3. Admin, **Analytics**, *Knowledge gaps*: upload material for the questions the assistant could not answer.
4. Admin, **Analytics**, *Answer feedback*: read the disliked answers and improve the source material or prompts.
5. Run the evaluation suite before and after a change and compare.
6. If answers look incomplete, raise `TOP_K`. If chunks cut sentences, adjust `CHUNK_SIZE` and `CHUNK_OVERLAP` (then re-upload).

---

## 18. Troubleshooting

| Problem | Cause and fix |
|---|---|
| `DATABASE_URL is not set` | Secrets missing. The file must be `.streamlit/secrets.toml` (not `.example`) or the Secrets box on Streamlit Cloud. Restart or reboot after editing. |
| `could not translate host name` | You used the Direct connection (IPv6 only). Use the **Session pooler** URI. |
| `password authentication failed` | Wrong database password, or special characters not percent-encoded (`#` is `%23`). The username must be `postgres.PROJECTREF`. A password from a different project will not work. |
| `ImportError: cannot import name ... from 'core'` | Files are missing from `core/`. Copy the **contents** of the new folder over the project, not the folder itself. |
| `IndentationError` after editing | Mixed spaces and tabs or pasted code with wrong indentation. Replace the whole file instead of patching. |
| `404 NOT_FOUND ... model ... no longer available` | Set `LLM_MODEL` to a current Gemini model name from Google AI Studio and fully restart. |
| `429 RESOURCE_EXHAUSTED` | Free Gemini quota. Wait a minute, upload one PDF at a time, lower `AGENT_MAX_STEPS`, or enable billing. |
| "No extractable text found" | The PDF is a scan. OCR it first (`ocrmypdf --skip-text in.pdf out.pdf`), and split very large books into parts. |
| Upload stops with 0 chunks | The browser tab slept or disconnected during a long upload. Delete the unfinished entry in Admin and upload again from a computer, keeping the tab open. |
| Students see "password reset is not available" | SMTP is not configured. See section 12. |
| OTP e-mail does not arrive | Check spam. Admin, Email shows the last sending error. Gmail needs an App password, not the normal password. |
| Web search "unavailable" | DuckDuckGo may block cloud servers. Add a free `TAVILY_API_KEY`. |
| PDF export shows boxes instead of symbols | `packages.txt` must contain `fonts-dejavu-core` and sit at the repository root. |
| Top of the page looks cut off | Fixed in the current CSS (content starts below the Streamlit header). Hard refresh the browser. |
| `git push` rejected (fetch first) | `git pull --rebase origin main`, then push again. |
| Push blocked: "contains secrets" | A real key is in a committed file. Remove it, rebuild the commit (or restart the history), and **replace the leaked key**. Never use the "allow secret" link. |
| Streamlit "Port already in use" | Stop the old run (Ctrl+C) or use `--server.port 8503`. |
| Admin forgot password and e-mail not set up | Set `ADMIN_SYNC_PASSWORD="true"` plus a new `ADMIN_PASSWORD` for one deploy. |

---

## 19. Known limitations

* The interface (layout CSS, mobile behaviour, exam countdown display, light and dark appearance) was verified by automated headless tests, not visually in every browser. Please check it on desktop and phone.
* Short-answer marks come from a language model and may be imperfect. Treat them as practice feedback, not official grades.
* Scanned PDFs need OCR before upload. OCR can misread formulas.
* The free Gemini tier is rate limited. Many students at once may see "AI service is busy".
* Stored original PDFs count toward your Supabase database size (500 MB on the free plan).
* Sessions last for the browser session. A full page refresh signs the user out.
* Dark mode switches through Streamlit's own menu. Stop-generation uses Streamlit's own Stop button.
* Not built: PDF or image attachments in the chat box, voice input, related-resource suggestions, e-mail verification at sign-up.

---

## 20. Roadmap

- [x] Agent with tools, citations, three knowledge modes
- [x] Courses, enrollment and permission-scoped retrieval
- [x] Quizzes (four question types), mock exams, flashcards, chapter summarizer
- [x] Study planner with tasks, progress and recommendations
- [x] Profile photo, change password, OTP password reset
- [x] Admin analytics (feedback, gaps), retrieval tester, e-mail diagnostics
- [x] LangSmith tracing and evaluation suite, 193 automated tests
- [ ] Stay signed in after a browser refresh
- [ ] E-mail verification at sign-up
- [ ] Chat attachments (images and PDFs)
- [ ] Research report with verified versus uncertain evidence
- [ ] Optional FastAPI and JWT layer for a mobile app
- [ ] More universities (multi-tenant organisations)

---

## 21. Project layout

```
app.py                      router, startup (migrations, admin seed, chunk repair, tracing)
requirements.txt            runtime dependencies
requirements-dev.txt        adds pytest
packages.txt                system fonts for PDF export (Streamlit Cloud)
Dockerfile                  for Docker hosts
.streamlit/
  config.toml               server settings and light/dark palettes
  secrets.toml.example      template (the real secrets.toml is git-ignored)

core/                       services (no Streamlit widgets)
  config.py                 settings from secrets or environment
  db.py                     models, engine, additive migrations
  auth.py                   registration, login, admin seeding
  accounts.py               profile, avatar, change password, OTP reset
  mailer.py                 SMTP sending and diagnostics
  courses.py                courses, enrollment, document permissions
  retrieval.py              permission-scoped vector search (plain SQL)
  rag.py                    PDF ingestion, vector store, original storage
  tools.py                  the 22 agent tools
  agent.py                  FunctionAgent, system prompts, streaming, headless runner
  quizzes.py                question generation and grading (4 types)
  exams.py                  timed mock exams
  flashcards.py             spaced repetition
  summaries.py              chapter summarizer
  study.py                  plans, tasks, progress, memory, notes
  chats.py                  conversations, feedback, regenerate support
  pdfview.py                render the cited PDF page
  pdf_export.py             markdown to PDF
  analytics.py              admin statistics, feedback, gaps, retrieval test
  paging.py, tracing.py

ui/                         Streamlit pages
  common.py                 design system, icons, avatars, pagination
  auth_pages.py             sign in, register, forgot password (OTP)
  sidebar.py                navigation, recent chats, profile
  workspace.py              chat, agent activity, sources panel, task cards
  source_viewer.py          cited PDF page dialog
  pages_courses.py, pages_quiz.py, pages_flash.py, pages_summary.py,
  pages_plan.py, pages_progress.py, pages_settings.py, pages_admin.py

tests/                      193 tests (real Postgres + pgvector, scripted fake model)
evals/                      LangSmith evaluation dataset, evaluators, runner
```

---

*Built for ASTU students and staff. Keep secrets out of Git, rotate any key that was ever exposed, and check the interface on
your own devices before sharing the link.*
