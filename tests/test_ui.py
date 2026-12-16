"""Headless UI tests with Streamlit's AppTest (runs the real app.py against the real test database)."""
import json
import os
import tomllib

import pytest
from streamlit.testing.v1 import AppTest

from core import accounts, auth, chats, courses, quizzes, study
from tests.conftest import ROOT

APP = os.path.join(ROOT, "app.py")


def app(user=None, **state):
    at = AppTest.from_file(APP, default_timeout=60)
    if user:
        at.session_state["user"] = user
    for k, v in state.items():
        at.session_state[k] = v
    return at.run()


def clean_run(at):
    assert not at.exception, [e.value for e in at.exception]
    return at


def by_label(widgets, label):
    return next(w for w in widgets if w.label == label)


def go(at, view):
    at.sidebar.button(key=f"nav_{view}").click().run()
    return clean_run(at)


def texts(at):
    return " ".join(m.value for m in at.markdown) + " " + " ".join(c.value for c in at.caption)


# ---------------------------------------------------------------- authentication screens
def test_login_screen_has_sign_in_register_and_forgot_password():
    at = clean_run(app())
    assert [t.label for t in at.tabs] == [":material/login: Log in", ":material/person_add: Create account",
                                          ":material/lock_reset: Forgot password"]


def test_register_then_land_in_workspace_and_logout():
    at = clean_run(app())
    by_label(at.text_input, "Full name").set_value("Abebe Kebede")
    at.text_input(key="reg_email").set_value("abebe@astu.edu.et")
    at.text_input(key="reg_pw").set_value("Secret1234")
    at.text_input(key="reg_pw2").set_value("Secret1234")
    by_label(at.button, "Create account").click().run()
    clean_run(at)
    assert at.session_state["user"]["email"] == "abebe@astu.edu.et"
    assert "What would you like to learn today?" in texts(at)
    at.sidebar.button(key="nav_logout").click().run()
    assert "user" not in at.session_state and len(at.tabs) == 3                  # back on the sign-in screen


def test_login_rejects_wrong_password_and_accepts_correct(mkuser):
    u = mkuser()
    at = clean_run(app())
    at.text_input[0].set_value(u["email"]); at.text_input[1].set_value("wrongpass1")
    by_label(at.button, "Log in").click().run()
    assert any("Invalid email or password" in e.value for e in at.error)
    at.text_input[1].set_value("password123")
    by_label(at.button, "Log in").click().run()
    assert at.session_state["user"]["id"] == u["id"]


def test_forgot_password_without_email_setup_tells_the_user_to_contact_admin(mkuser, monkeypatch):
    from core import config
    monkeypatch.setattr(config, "SMTP_HOST", "")
    u = mkuser()
    at = clean_run(app())
    at.text_input(key="reset_email").set_value(u["email"])
    by_label(at.button, "Send OTP to my e-mail").click().run()
    assert any("contact the administrator" in e.value for e in at.error)
    assert at.session_state["reset_step"] if "reset_step" in at.session_state else True


@pytest.fixture
def smtp_outbox(monkeypatch):
    from core import config, mailer
    sent = []
    monkeypatch.setattr(config, "SMTP_HOST", "smtp.test"); monkeypatch.setattr(config, "SMTP_FROM", "noreply@astu.edu.et")
    monkeypatch.setattr(mailer, "send", lambda to, subject, body: sent.append((to, subject, body)))
    return sent


@pytest.mark.parametrize("role", ["user", "admin"])
def test_forgot_password_otp_flow_end_to_end(mkuser, smtp_outbox, role):
    """Enter e-mail -> OTP arrives automatically by e-mail -> confirm OTP -> new password works. No admin involved."""
    import re
    u = mkuser(role)
    at = clean_run(app())
    at.text_input(key="reset_email").set_value(u["email"])
    by_label(at.button, "Send OTP to my e-mail").click().run()
    clean_run(at)
    assert smtp_outbox and smtp_outbox[-1][0] == u["email"]                         # sent automatically to the registered address
    assert at.session_state["reset_step"] == "code"
    shown = " ".join(i.value for i in at.info)
    assert accounts.mask_email(u["email"]) in shown and u["email"] not in shown        # address is masked on screen
    otp = re.search(r"\(OTP\) for resetting your password is: (\d{6})", smtp_outbox[-1][2]).group(1)
    at.text_input(key="reset_code").set_value(otp)
    at.text_input(key="reset_new").set_value("Changed1234")
    at.text_input(key="reset_new2").set_value("Changed1234")
    by_label(at.button, "Confirm OTP and change password").click().run()
    clean_run(at)
    assert at.session_state["reset_step"] == "done" and any("password was changed" in s.value for s in at.success)
    assert auth.authenticate(u["email"], "Changed1234")["role"] == role


def test_wrong_otp_is_rejected_and_password_unchanged(mkuser, smtp_outbox):
    u = mkuser()
    at = clean_run(app())
    at.text_input(key="reset_email").set_value(u["email"])
    by_label(at.button, "Send OTP to my e-mail").click().run()
    at.text_input(key="reset_code").set_value("000000")
    at.text_input(key="reset_new").set_value("Changed1234"); at.text_input(key="reset_new2").set_value("Changed1234")
    by_label(at.button, "Confirm OTP and change password").click().run()
    assert any("Invalid or expired" in e.value for e in at.error)
    assert auth.authenticate(u["email"], "password123") and not auth.authenticate(u["email"], "Changed1234")


def test_unknown_email_looks_identical_to_the_requester(smtp_outbox):
    at = clean_run(app())
    at.text_input(key="reset_email").set_value("nobody@astu.edu.et")
    by_label(at.button, "Send OTP to my e-mail").click().run()
    assert at.session_state["reset_step"] == "code" and smtp_outbox == []


def test_resend_and_change_email_buttons(mkuser, smtp_outbox):
    u = mkuser()
    at = clean_run(app())
    at.text_input(key="reset_email").set_value(u["email"])
    by_label(at.button, "Send OTP to my e-mail").click().run()
    by_label(at.button, "Resend OTP").click().run()
    assert any("wait a minute" in w.value for w in at.warning) and len(smtp_outbox) == 1       # cooldown blocks spam
    by_label(at.button, "Use a different e-mail").click().run()
    assert "reset_step" not in at.session_state or at.session_state["reset_step"] == "email"


# ---------------------------------------------------------------- navigation + role-based access
@pytest.mark.parametrize("view,marker", [("courses", "My Courses"), ("documents", "My Documents"), ("quizzes", "Quizzes and Exams"),
                                         ("planner", "Study Planner"), ("progress", "Learning Progress"), ("settings", "Settings")])
def test_every_page_renders_with_empty_state(mkuser, view, marker):
    at = go(app(mkuser()), view)
    assert marker in [t.value for t in at.title]


def test_student_has_no_admin_entry_and_cannot_open_admin_view(mkuser):
    at = app(mkuser())
    assert "nav_admin" not in [b.key for b in at.sidebar.button]
    at.session_state["view"] = "admin"
    at.run()
    assert any("Administrators only" in e.value for e in at.error)


def test_admin_sees_admin_page(mkuser):
    at = app(mkuser("admin"))
    assert "nav_admin" in [b.key for b in at.sidebar.button]
    assert "Administration" in [t.value for t in go(at, "admin").title]


def test_revoked_admin_loses_access_on_next_run(mkuser):
    from core import db
    admin = mkuser("admin")
    at = app(admin, view="admin")
    with db.session_scope() as s:
        s.get(db.User, admin["id"]).role = "user"
    at.run()
    assert at.session_state["user"]["role"] == "user" and any("Administrators only" in e.value for e in at.error)


def test_sidebar_has_branding_navigation_and_profile(mkuser):
    u = mkuser(name="Hana Tesfaye")
    at = clean_run(app(u))
    side = " ".join(m.value for m in at.sidebar.markdown)
    assert "ASTU Study Companion" in side and "Your Intelligent Academic Learning Partner." in side
    assert "Hana Tesfaye" in side and "Recent conversations" in side
    keys = {b.key for b in at.sidebar.button}
    assert {"nav_new", "nav_workspace", "nav_tutor", "nav_research", "nav_courses", "nav_documents", "nav_quizzes",
            "nav_planner", "nav_progress", "nav_settings", "nav_logout"} <= keys


def test_no_emoji_anywhere_in_the_interface_code():
    import re
    ui_dir = os.path.join(ROOT, "ui")
    source = open(APP).read() + "".join(open(os.path.join(ui_dir, f)).read() for f in os.listdir(ui_dir) if f.endswith(".py"))
    source += open(os.path.join(ROOT, "core", "tools.py")).read()
    assert not re.findall("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2705]", source), "emoji found"


# ---------------------------------------------------------------- workspace chat
def test_empty_workspace_shows_greeting_and_five_cards(mkuser):
    at = clean_run(app(mkuser()))
    t = texts(at)
    assert "What would you like to learn today?" in t and "Your personal academic assistant is ready" in t
    for card in ("Learn a Topic", "Ask My Documents", "Research a Topic", "Test My Knowledge", "Create a Study Plan"):
        assert card in t
    assert len([b for b in at.button if b.key and b.key.startswith("card_")]) == 5


def test_chat_message_is_answered_persisted_and_survives_reload(library, mkuser, llm):
    u = mkuser()
    m = llm([("tool", "search_uploaded_documents", {"query": "scientific study behavior"}), ("text", "Psychology studies behavior, see handbook.")])
    at = clean_run(app(u))
    at.chat_input[0].set_value("What is psychology?").run()
    clean_run(at)
    saved = chats.list_chats(u["id"])
    assert len(saved) == 1 and saved[0]["title"] == "What is psychology?"
    msgs = chats.get_chat(u["id"], saved[0]["id"])["messages"]
    assert [x["role"] for x in msgs] == ["user", "assistant"] and msgs[1]["content"].startswith("Psychology studies")
    assert msgs[1]["steps"][-1] == {"label": "Preparing the answer", "status": "completed"}
    assert any(s["status"] == "completed" and "Searching course materials" in s["label"] for s in msgs[1]["steps"])
    # fresh session, same user: the conversation is restored from the database
    at2 = app(u)
    at2.sidebar.button(key=f"chat_{saved[0]['id']}").click().run()
    clean_run(at2)
    assert "Psychology studies behavior" in texts(at2)


def test_selected_mode_and_course_are_enforced_by_the_backend(library, mkuser, llm):
    s = mkuser()
    courses.enroll(s["id"], library["c_prob"])
    m = llm([("text", "I couldn't find this in the selected course materials.")])
    at = app(s, mode="course", course_sel=library["c_prob"])
    at.chat_input[0].set_value("What is Bayes theorem?").run()
    clean_run(at)
    assert "web_search" not in m.log[0]["tools"] and "search_uploaded_documents" in m.log[0]["tools"]
    assert chats.get_chat(s["id"], chats.list_chats(s["id"])[0]["id"])["mode"] == "course"
    m = llm([("text", "ok")])
    at = app(s, mode="web")
    at.chat_input[0].set_value("research bayes").run()
    assert not ({"search_uploaded_documents", "explain_topic"} & set(m.log[0]["tools"])) and "web_search" in m.log[0]["tools"]


def test_start_card_launches_the_agent_with_task_context(mkuser, llm):
    m = llm([("text", "Which topic would you like to learn?")])
    at = clean_run(app(mkuser()))
    at.button(key="card_Research a Topic").click().run()
    clean_run(at)
    assert at.session_state["mode"] == "web" and "web_search" in m.log[0]["tools"]
    assert "Which topic would you like to learn?" in texts(at)


def test_agent_failure_is_shown_gracefully(mkuser, llm, monkeypatch):
    from core import agent as core_agent
    llm([("text", "never reached")])
    monkeypatch.setattr("ui.workspace.stream_events", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("RESOURCE_EXHAUSTED 429")))
    at = app(mkuser())
    at.chat_input[0].set_value("hello").run()
    clean_run(at)
    assert any("busy or the free quota" in e.value for e in at.error)


def test_regenerate_replaces_the_last_answer(mkuser, llm):
    u = mkuser()
    llm([("text", "first answer")])
    at = clean_run(app(u))
    at.chat_input[0].set_value("question").run()
    llm([("text", "second answer")])
    regen = next(b for b in at.button if b.key and b.key.startswith("regen_"))
    regen.click().run()
    clean_run(at)
    msgs = chats.get_chat(u["id"], chats.list_chats(u["id"])[0]["id"])["messages"]
    assert [m["content"] for m in msgs] == ["question", "second answer"]


def test_delete_conversation_from_sidebar(mkuser):
    u = mkuser()
    cid = chats.create_chat(u["id"], "to delete")
    chats.add_message(u["id"], cid, "user", "hi")
    at = clean_run(app(u))
    at.sidebar.button(key=f"del_{cid}").click().run()
    assert chats.get_chat(u["id"], cid) is None


def test_sources_panel_lists_document_and_web_citations(mkuser):
    u = mkuser()
    cid = chats.create_chat(u["id"], "t")
    chats.add_message(u["id"], cid, "user", "q")
    chats.add_message(u["id"], cid, "assistant", "answer", {
        "sources": [{"file": "probability.pdf", "page": 2, "course": "STAT201 - Probability", "score": 0.81, "snippet": "Bayes theorem relates"}],
        "web": [{"title": "Bayes theorem", "url": "https://en.wikipedia.org/wiki/Bayes%27_theorem", "published": "2024-05-01", "snippet": "s"}]})
    at = app(u, chat_id=cid)
    t = texts(at)
    assert "probability.pdf" in t and "Page 2" in t and "similarity 0.81" in t
    assert "[Bayes theorem](https://en.wikipedia.org/wiki/Bayes%27_theorem)" in t and "wikipedia.org" in t


def test_sources_panel_can_be_collapsed(mkuser):
    at = clean_run(app(mkuser(), show_panel=False))
    assert "Sources appear here" not in texts(at)


def test_other_users_conversation_cannot_be_opened(mkuser):
    a, b = mkuser(), mkuser()
    cid = chats.create_chat(a["id"], "private")
    chats.add_message(a["id"], cid, "user", "my secret question")
    at = clean_run(app(b, chat_id=cid))
    assert "my secret question" not in texts(at) and at.session_state["chat_id"] is None


# ---------------------------------------------------------------- courses / documents
def test_enroll_and_leave_course(library, mkuser):
    s = mkuser()
    at = go(app(s), "courses")
    at.button(key=f"enroll_{library['c_prob']}").click().run()
    assert library["c_prob"] in courses.enrolled_ids(s["id"])
    at.button(key=f"leave_{library['c_prob']}").click().run()
    assert courses.enrolled_ids(s["id"]) == []


def test_documents_page_only_lists_authorized_files(library, mkuser):
    s = mkuser()
    t = texts(go(app(s), "documents"))
    assert "handbook.pdf" in t and "probability.pdf" not in t
    courses.enroll(s["id"], library["c_prob"])
    assert "probability.pdf" in texts(go(app(s), "documents"))


# ---------------------------------------------------------------- planner
def test_planner_create_toggle_and_add_task(mkuser):
    u = mkuser()
    at = go(app(u), "planner")
    by_label(at.text_input, "Plan title").set_value("Final exam")
    next(w for w in at.text_area if w.label.startswith("Tasks")).set_value("2030-01-02 | Read chapter 1\nPractice")
    by_label(at.button, "Save plan").click().run()
    clean_run(at)
    plan = study.list_plans(u["id"])[0]
    assert plan["total"] == 2
    at.checkbox(key=f"task_{plan['tasks'][0]['id']}").check().run()
    assert study.list_plans(u["id"])[0]["done"] == 1


# ---------------------------------------------------------------- quizzes
def test_quiz_page_generate_answer_and_review(library, monkeypatch):
    payload = {"questions": [{"type": "mcq", "q": "What maps outcomes to numbers?", "options": {"A": "a", "B": "Random variable", "C": "c", "D": "d"},
                              "answer": "B", "explanation": "Definition.", "subtopic": "rv"}]}
    monkeypatch.setattr(quizzes, "complete", lambda p: json.dumps(payload))
    admin = library["admin"]
    at = go(app(admin), "quizzes")
    by_label(at.text_input, "Topic").set_value("random variable")
    by_label(at.button, "Generate quiz").click().run()
    clean_run(at)
    assert "What maps outcomes to numbers?" in at.radio[0].label and "Definition." not in texts(at)   # key not shown yet
    at.radio[0].set_value("B")
    by_label(at.button, "Submit answers").click().run()
    clean_run(at)
    assert [m.value for m in at.metric][:2] == ["1/1 points", "100%"]
    assert quizzes.attempts(admin["id"])[0]["score"] == 1


# ---------------------------------------------------------------- settings (user + admin)
@pytest.mark.parametrize("role", ["user", "admin"])
def test_change_password_from_settings(mkuser, role):
    u = mkuser(role)
    at = go(app(u), "settings")
    by_label(at.text_input, "Current password").set_value("password123")
    by_label(at.text_input, "New password (8+ characters, letters and numbers)").set_value("Brand9new1")
    by_label(at.text_input, "Confirm new password").set_value("Brand9new1")
    by_label(at.button, "Change password").click().run()
    assert any("Password changed" in s.value for s in at.success)
    assert auth.authenticate(u["email"], "Brand9new1")


def test_settings_wrong_current_password_is_rejected(mkuser):
    at = go(app(mkuser()), "settings")
    by_label(at.text_input, "Current password").set_value("nope12345")
    by_label(at.text_input, "New password (8+ characters, letters and numbers)").set_value("Brand9new1")
    by_label(at.text_input, "Confirm new password").set_value("Brand9new1")
    by_label(at.button, "Change password").click().run()
    assert any("current password is incorrect" in e.value for e in at.error)


def test_rename_updates_profile_and_session(mkuser):
    u = mkuser()
    at = go(app(u), "settings")
    by_label(at.text_input, "Display name").set_value("Meron Alemu")
    by_label(at.button, "Save name").click().run()
    assert at.session_state["user"]["name"] == "Meron Alemu" and accounts.get_user(u["id"])["name"] == "Meron Alemu"


def test_memory_can_be_viewed_and_deleted(mkuser):
    u = mkuser()
    study.add_memory(u["id"], "3rd year software engineering")
    at = go(app(u), "settings")
    assert "3rd year software engineering" in texts(at)
    at.button(key=f"dm_{study.list_memories(u['id'])[0]['id']}").click().run()
    assert study.list_memories(u["id"]) == []


# ---------------------------------------------------------------- admin
def test_admin_creates_course_and_issues_reset_code(mkuser):
    admin, student = mkuser("admin"), mkuser()
    at = go(app(admin), "admin")
    by_label(at.text_input, "Code").set_value("CS101")
    by_label(at.text_input, "Name").set_value("Intro to Programming")
    by_label(at.button, "Create course").click().run()
    clean_run(at)
    assert [c["code"] for c in courses.list_courses()] == ["CS101"]
    assert "Generate reset code" not in [b.label for b in at.button]          # admins no longer generate codes


# ---------------------------------------------------------------- design system / theme / responsive
def test_light_and_dark_palettes_are_configured():
    cfg = tomllib.load(open(os.path.join(ROOT, ".streamlit", "config.toml"), "rb"))["theme"]
    assert {"light", "dark"} <= set(cfg) and cfg["light"]["backgroundColor"] != cfg["dark"]["backgroundColor"]
    assert cfg["dark"]["backgroundColor"].lower() < "#202020"               # deep navy/charcoal, not white


def test_css_has_focus_states_responsive_rules_and_inter_font():
    from ui.common import CSS
    assert "Inter" in CSS and ":focus-visible" in CSS and "@media (max-width: 768px)" in CSS


# ---------------------------------------------------------------- feedback is counted in the admin analytics
def test_like_and_dislike_in_the_ui_are_counted_for_the_admin(mkuser, llm):
    admin, student = mkuser("admin"), mkuser()
    llm([("text", "first answer")])
    at = clean_run(app(student))
    at.chat_input[0].set_value("question one").run()
    at.feedback[0].set_value(1).run()                                          # thumbs up
    llm([("text", "second answer")])
    at.chat_input[0].set_value("question two").run()
    at.feedback[1].set_value(0).run()                                          # thumbs down on the 2nd answer
    from core import analytics
    o = analytics.overview(admin["id"])
    assert (o["helpful"], o["not_helpful"]) == (1, 1)
    admin_at = go(app(admin), "admin")
    metrics = {m.label: m.value for m in admin_at.metric}
    assert metrics["Likes"] == "1" and metrics["Dislikes"] == "1" and metrics["Rated answers"] == "2" and metrics["Satisfaction"] == "50%"
    shown = " ".join(m.value for m in admin_at.markdown)
    assert "question two" in shown                                              # the disliked answer is listed for review (default filter)


def test_feedback_can_be_changed_and_removed(mkuser, llm):
    from core import analytics, chats
    u, admin = mkuser(), mkuser("admin")
    llm([("text", "answer")])
    at = clean_run(app(u))
    at.chat_input[0].set_value("q").run()
    at.feedback[0].set_value(1).run()
    at.feedback[0].set_value(0).run()                                          # changed their mind
    assert (analytics.overview(admin["id"])["helpful"], analytics.overview(admin["id"])["not_helpful"]) == (0, 1)


# ---------------------------------------------------------------- admin e-mail tab
def test_admin_email_tab_shows_status_and_sends_test(mkuser, smtp_outbox):
    admin = mkuser("admin")
    at = go(app(admin), "admin")
    assert any("E-mail is configured" in s.value for s in at.success)
    by_label(at.text_input, "Send a test e-mail to").set_value("me@astu.edu.et")
    by_label(at.button, "Send test e-mail").click().run()
    assert smtp_outbox[-1][0] == "me@astu.edu.et" and any("Test e-mail sent" in s.value for s in at.success)


def test_admin_email_tab_warns_when_not_configured(mkuser, monkeypatch):
    from core import config
    monkeypatch.setattr(config, "SMTP_HOST", "")
    at = go(app(mkuser("admin")), "admin")
    assert any("NOT configured" in e.value for e in at.error)


# ---------------------------------------------------------------- layout regressions reported by users
def test_page_content_is_not_hidden_under_the_fixed_top_bar():
    import re
    from ui.common import CSS
    pad = re.search(r"\.block-container \{ padding-top: ([\d.]+)rem", CSS)
    assert pad and float(pad.group(1)) >= 4.0                                  # Streamlit's header is ~3.75rem tall


def test_task_cards_have_identical_structure_and_height(mkuser):
    from ui import workspace
    from ui.common import CSS
    at = clean_run(app(mkuser()))
    html_blocks = [m.value for m in at.markdown if m.value.startswith("<div class='card-title'")]
    assert len(html_blocks) == 5 == len(workspace.CARDS)
    assert all(b.count("card-title") == 1 and b.count("card-desc") == 1 for b in html_blocks)   # same structure for all five
    assert isinstance(workspace.CARD_HEIGHT, int) and workspace.CARD_HEIGHT >= 200
    assert "min-height" in CSS.split(".card-title")[1] and "min-height" in CSS.split(".card-desc")[1]
