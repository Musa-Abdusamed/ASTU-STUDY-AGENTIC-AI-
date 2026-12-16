import pytest

from core import chats


def test_conversation_roundtrip_with_citations(mkuser):
    u = mkuser()
    cid = chats.create_chat(u["id"], "  What   is psychology? ", mode="web")
    chats.add_message(u["id"], cid, "user", "What is psychology?")
    chats.add_message(u["id"], cid, "assistant", "It is ...", {"sources": [{"file": "psy.pdf", "page": 8}],
                                                              "web": [{"title": "T", "url": "https://x.org"}]})
    chat = chats.get_chat(u["id"], cid)
    assert chat["title"] == "What is psychology?" and chat["mode"] == "web"
    assert chat["messages"][1]["sources"][0]["page"] == 8 and chat["messages"][1]["web"][0]["url"] == "https://x.org"
    assert chat["messages"][0]["steps"] == []                       # missing payload keys default safely


def test_conversations_are_private(mkuser):
    a, b = mkuser(), mkuser()
    cid = chats.create_chat(a["id"], "secret")
    mid = chats.add_message(a["id"], cid, "assistant", "private answer")
    assert chats.get_chat(b["id"], cid) is None and chats.list_chats(b["id"]) == []
    with pytest.raises(PermissionError):
        chats.add_message(b["id"], cid, "user", "intrusion")
    assert chats.delete_chat(b["id"], cid) is False
    assert chats.set_feedback(b["id"], mid, 1) is False
    assert chats.drop_last_assistant(b["id"], cid) is False
    assert chats.get_chat(a["id"], cid) is not None


def test_feedback_regenerate_and_delete(mkuser):
    u = mkuser()
    cid = chats.create_chat(u["id"], "t")
    chats.add_message(u["id"], cid, "user", "q")
    mid = chats.add_message(u["id"], cid, "assistant", "a")
    assert chats.set_feedback(u["id"], mid, -1) and chats.get_chat(u["id"], cid)["messages"][1]["feedback"] == -1
    assert chats.set_feedback(u["id"], mid, None) and chats.get_chat(u["id"], cid)["messages"][1]["feedback"] is None
    assert chats.drop_last_assistant(u["id"], cid) and len(chats.get_chat(u["id"], cid)["messages"]) == 1
    assert chats.drop_last_assistant(u["id"], cid) is False        # last message is now the user's
    assert chats.messages_today(u["id"]) == 1
    assert chats.delete_chat(u["id"], cid) and chats.get_chat(u["id"], cid) is None


def test_scope_persists_per_conversation(mkuser):
    u = mkuser()
    cid = chats.create_chat(u["id"], "t")
    chats.update_scope(u["id"], cid, "course", None)
    assert chats.get_chat(u["id"], cid)["mode"] == "course"
    chats.update_scope(u["id"], cid, "bogus", None)
    assert chats.get_chat(u["id"], cid)["mode"] == "auto"
