# ASTU Study Companion

**Your Intelligent Academic Learning Partner.** *Learn smarter. Research deeper. Achieve more.*

An AI study agent for Adama Science and Technology University. Admins upload course PDFs and organise them by course.
Students chat with ONE orchestrating agent that decides when to search their course materials, the web, or both,
explains concepts step by step, builds graded quizzes, plans their studies and tracks progress. Every answer carries
citations.

Stack: **Streamlit** (UI) · **LlamaIndex** `FunctionAgent` · **Gemini** (LLM + embeddings) · **Supabase Postgres + pgvector**
· optional **Tavily/DuckDuckGo** (web) · optional **LangSmith** (tracing + evaluation).

> This is the existing Streamlit/Supabase/Gemini project, upgraded in place. It does not use FastAPI, SQLite, Ollama or
> ChromaDB. Access control is enforced in a server-side service layer (see Security).

## What's in this release (Phase 1 + Phase 2)

| Area | What you get |
|---|---|
| Agent | One orchestrator + **22 tools** (retrieval, web, tutor, quizzes, planner, progress, memory, PDF export, calculator) |
| Knowledge modes | **Auto**, **Course materials only**, **Web research**: enforced by which tools the agent is given, not just by prompt wording |
| Courses | Admins create courses and assign documents; students enroll; retrieval is limited to documents the student may read |
| Citations | Documents: title, course, page, similarity, passage. Web: title, URL, publication date when the provider returns one |
| Activity | Expandable agent activity with pending / running / completed / failed / cancelled states (no hidden reasoning shown) |
| Quizzes | Multiple choice, true/false, **numerical** (tolerance check) and **short answer** (AI-graded with a keyword fallback), hidden answer keys, partial credit, history and review, weak-topic tracking |
| Mock exams | Mixed-type exams by chapters/topics, timer enforced on the server, late flag, per-topic breakdown |
| Flashcards | Generated from course material with real page citations, Leitner spaced repetition (boxes 1-5), flip-card study page |
| Chapter summarizer | Page range of one document: section-by-section summary, definitions, formulas, takeaways; save as PDF note |
| Source viewer | Open the cited page of the original PDF from a citation (admins can attach originals to older documents; checksum verified) |
| Admin insights | Usage, helpfulness ratings, most-used tools, **knowledge gaps** (questions the materials could not answer), retrieval tester with raw similarity scores |
| Planner | Persistent plans with dated tasks, completion tracking, overdue detection, recommendations |
| Accounts | Profile photo, change password, forgot password (e-mail code or admin-issued code), for students AND admins |
| UI | Three-panel workspace, five task cards, light/dark palettes, Material icons (no emoji), responsive rules |
| Quality | 180+ automated tests on a real Postgres + pgvector, LangSmith tracing and an evaluation suite |

## Upgrading an existing deployment (documented migration strategy)

1. Replace the project files with this version. Keep your existing Secrets (add optional ones from `.streamlit/secrets.toml.example`).
2. Push to GitHub. On first start the app runs `core.db.init_db()`:
   * `create_all` creates the **new tables** (`courses`, `enrollments`, `study_tasks`, `password_resets`).
   * `migrate()` adds **new nullable columns** to existing tables with `ALTER TABLE ... ADD COLUMN` only when missing
     (`users.avatar`, `chats.course_id/mode`, `messages.feedback`, `documents.course_id`, `study_plans.course_id/goal`,
     `quiz_results.quiz_id/answers/course_id`, `quizzes.course_id/difficulty`). It is idempotent and never drops or rewrites data.
   * `rag.backfill_chunk_doc_ids()` repairs the vector table (see "Bug fixed" below).
3. Existing documents become **General** (visible to everyone). Create courses in Admin > Courses and move documents with the dropdown on each document.
4. Rollback: the changes are additive, so the previous version keeps working against the migrated database.

**Bug fixed during this work:** in the previous version, deleting a document in Admin did not remove its vectors (a metadata
key was overwritten by LlamaIndex). Chunks now carry a private `astu_doc_id`, deletion works, and a one-time idempotent
backfill matches legacy chunks to documents by file name. Covered by regression tests.

## Configuration

See `.streamlit/secrets.toml.example`. Required: `DATABASE_URL`, `GOOGLE_API_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`.

| Variable | Default | Purpose |
|---|---|---|
| `TAVILY_API_KEY` | empty | Web search provider. Missing or invalid keys fall back to DuckDuckGo; if that fails the agent says web search is unavailable |
| `SMTP_HOST/PORT/USER/PASSWORD/FROM` | empty | **Required for forgot-password OTP e-mails** (Gmail app password on port 587, or Brevo) |
| `LANGSMITH_*` | off | Tracing. Off unless `LANGSMITH_TRACING=true` **and** a key are set |
| `AGENT_TIMEOUT_S` / `MAX_TOOL_CALLS` / `MAX_WEB_SEARCHES` | 120 / 10 / 3 | Limits per question |
| `RETRIEVAL_MIN_SCORE` | 0.0 | Cosine-similarity floor for retrieved passages; tune using the evaluation suite |
| `MAX_UPLOAD_MB` / `MAX_AVATAR_MB` | 50 / 2 | Upload limits |
| `ADMIN_SYNC_PASSWORD` | false | Admin recovery: set `true` for one deploy and `ADMIN_PASSWORD` becomes the admin password |
| `ALLOWED_EMAIL_DOMAIN`, `DAILY_MESSAGE_LIMIT` | empty / 100 | Sign-up restriction and per-user daily cap |

## Password help

* **Change password:** Settings > Password (students and admins).
* **Forgot password (automatic, by e-mail):** sign-in screen > *Forgot password*. The user enters their registered e-mail, receives a
  6-digit one-time password (OTP) automatically, enters it with a new password, and is done. The OTP is valid for 10 minutes, works
  once, allows 5 attempts, and at most 3 are sent per hour. It is stored hashed, and the screen never reveals whether an address is
  registered (the address is masked on screen). Works the same for students and admins; no administrator is involved.
* **One-time setup you must do: configure an e-mail account** so the app can send the OTP. See Admin > **Email** for a step-by-step
  guide (Gmail app password or Brevo), a status check and a *Send test e-mail* button; failed sends show the reason there.
  Without it students see "password reset is not available, contact the administrator".
* **Admin forgot their own password and e-mail is not configured yet:** set `ADMIN_SYNC_PASSWORD = "true"` and a new `ADMIN_PASSWORD`
  in Secrets for one deploy.

## Security model

* Roles are re-read from the database on every run; the admin page re-checks the role server-side.
* Every service function takes the signed-in user id and filters by it: conversations, quizzes, attempts, plans, tasks,
  notes, memory, avatars. Retrieval runs plain SQL restricted to the explicit document ids the user may read
  (`core/courses.py` > `core/retrieval.py`), so unauthorized passages are never fetched.
* Prompt injection: retrieved passages and web results are wrapped in `<<<UNTRUSTED_...>>>` markers (look-alike markers are
  neutralized), the system prompt ranks these rules first, tools are user-scoped, and there are no delete/destructive tools.
* Limits: per-question tool-call cap, web-search cap, wall-clock timeout, daily message cap. Tool errors are logged in full but
  only a generic message reaches the model and the student.
* Uploads: real `%PDF-` content check, size cap, duplicate detection. Avatars are decoded, cropped and re-encoded as 256px JPEG
  (metadata and embedded payloads are dropped); SVG/executables are rejected.
* Why not JWT: there is no separate API for tokens to protect; Streamlit keeps the session server-side. If you later add a
  FastAPI layer, put these same service functions behind JWT-protected routes.

## Tests and evaluation

```bash
pip install -r requirements-dev.txt
# needs a Postgres with the pgvector extension. The database NAME MUST CONTAIN "test": the suite drops its tables.
TEST_DATABASE_URL=postgresql://user:pass@localhost:5432/astu_test pytest -q
```
Covers retrieval correctness and page numbers, course filtering, permissions, web search (valid key, missing key, bad key),
mode enforcement, tool failures, limits, timeouts, injection defences, accounts, avatars, resets, migration from the old
schema, and headless UI flows (navigation, chat persistence, theme palettes, forms, empty/error states).

**LangSmith evaluation** (needs your real Gemini + database + documents):
```bash
python evals/make_injection_pdf.py            # upload evals/eval_injection_test.pdf to a TEST course in Admin
LANGSMITH_API_KEY=... LANGSMITH_TRACING=true python -m evals.run_eval --user you@astu.edu.et
python -m evals.run_eval --user you@astu.edu.et --offline     # same checks, no LangSmith account
```
Edit `evals/dataset.jsonl` to match your documents. Evaluators: mode adherence, expected tools, retrieval hit (file + page),
citation present, **citation accuracy** (every cited page must have been returned by a tool), abstention when the material
does not contain the answer, web sources have real URLs, injection resistance. Use the scores to tune `RETRIEVAL_MIN_SCORE`
and the prompts.

## Using the interface

* **Workspace:** pick the knowledge source and course at the top; the right panel shows context and the sources of the selected
  answer (use *Sources* under a message). Under each answer: Copy, thumbs feedback (saved), Regenerate, timestamp.
* **AI Tutor / Research Assistant** open a fresh workspace preset for tutoring (Auto) or web research (Web mode).
* **Theme:** both light and dark palettes are configured; switch from the Streamlit menu (three dots > Settings > Choose app theme).
* **Stop:** use Streamlit's own Stop button in the top bar while an answer is generating.

## Phase 2 notes

* **Upgrade:** same as Phase 1. New tables (`flashcards`, `document_files`) and nullable columns (`quizzes.kind/time_limit_min/started_at`,
  `quiz_results.kind`) are added automatically. Old quiz attempts still display.
* **Original PDFs** are stored in the database (`document_files`) up to `MAX_STORED_PDF_MB` (default 30). Documents uploaded before this
  release have none: Admin > Documents > *Attach original PDFs* (the file must be byte-identical to the indexed one).
  Mind your Supabase database size (500 MB on the free plan).
* **Short-answer grading** uses the language model against a hidden model answer; the student's text is treated as data, the score is
  clamped to the question's maximum, and if the model is unavailable a keyword check is used and labelled as such. Treat AI marks as
  formative feedback, not official grades.
* **Tuning answer quality:** Admin > Retrieval test shows raw similarity scores; compare a relevant and an irrelevant question and set
  `RETRIEVAL_MIN_SCORE` between them. Admin > Analytics shows likes and dislikes (counts, per-day chart, and the disliked answers with their questions for review) and Knowledge gaps (what to upload next).
* **Chapter summaries** read at most 40 pages per request and use several model calls for long ranges (free-tier quota).

## Still not built (deliberately not faked in the UI)

PDF/image attachments in the composer, voice input, "related learning resources", persistent login across browser refresh (needs a
cookie component I cannot verify without a browser), e-mail verification at sign-up, and a FastAPI/JWT layer. The architecture supports
them: add a tool in `core/tools.py`, a service in `core/`, a page in `ui/`.

## Project layout

```
app.py                 router + bootstrap
core/  config, db (models + migrations), auth, accounts, mailer, courses (permissions), retrieval (scoped SQL),
       rag (ingestion + originals), quizzes, exams, flashcards, summaries, pdfview, analytics, paging,
       study (plans/tasks/progress/memory/notes), chats, tools (22), agent, tracing, pdf_export
ui/    common (design system), auth_pages, sidebar, workspace, source_viewer, pages_* (courses, quiz+exams, flashcards, summary, plan, progress, settings, admin)
tests/ evals/
```
