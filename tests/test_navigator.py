import json

import pytest

from vectorless_rag.llm import MockLLM, ScriptedLLM
from vectorless_rag.navigator import TreeNavigator, parse_json_reply, selected_ids


@pytest.mark.parametrize(
    "reply,expected",
    [
        ('{"selected": ["1"]}', {"selected": ["1"]}),
        ('```json\n{"selected": ["2"], "reason": "x"}\n```', {"selected": ["2"], "reason": "x"}),
        ('Sure! Here you go: {"selected": ["3"]} hope it helps', {"selected": ["3"]}),
        ('["1", "2"]', {"selected": ["1", "2"]}),
        ("no json at all", {}),
        ('{broken {"selected": ["4"]}', {"selected": ["4"]}),
    ],
)
def test_parse_json_reply(reply, expected):
    assert parse_json_reply(reply) == expected


def test_selected_ids_filters_and_dedupes():
    ids, reason = selected_ids('{"selected": ["2", "9", "2", "1"], "reason": "r"}', ["1", "2", "3"], 2)
    assert ids == ["2", "1"] and reason == "r"


def test_selected_ids_maps_descendant_and_title():
    assert selected_ids('{"selected": ["2.3"]}', ["1", "2"], 2)[0] == ["2"]
    assert selected_ids('{"selected": ["Deadlocks"]}', ["1", "3"], 2, {"3": "Deadlocks"})[0] == ["3"]


def test_selected_ids_single_value_and_prose():
    assert selected_ids('{"selected": 3}', ["3"], 2)[0] == ["3"]
    assert selected_ids("I would open section 2 first", ["1", "2"], 2)[0] == ["2"]


def test_navigation_path_with_scripted_llm(os_tree):
    llm = ScriptedLLM(['{"selected": ["3"], "reason": "deadlock topic"}', '{"selected": ["3.2"]}'])
    r = TreeNavigator(os_tree, llm).retrieve("safe state?")
    assert [n.node_id for n in r.nodes] == ["3.2"]
    assert [s.selected for s in r.steps] == [["3"], ["3.2"]]
    assert r.llm_calls == 2
    assert "CANDIDATES" in llm.prompts[0] and "[3] 3 Deadlocks (pp. 4-5)" in llm.prompts[0]
    assert "CURRENT SECTION: [3] 3 Deadlocks" in llm.prompts[1]
    assert r.citations() == ["[3.2] 3.2 Banker's Algorithm (p. 4)"]


def test_none_selected_at_parent_keeps_parent_text(os_tree):
    llm = ScriptedLLM(['{"selected": ["2"]}', '{"selected": []}'])
    r = TreeNavigator(os_tree, llm).retrieve("goals of scheduling?")
    assert [n.node_id for n in r.nodes] == ["2"]


def test_none_selected_at_root_returns_nothing(os_tree):
    r = TreeNavigator(os_tree, ScriptedLLM(['{"selected": []}'])).retrieve("cricket score?")
    assert r.nodes == [] and r.context_words == 0


def test_two_branches_and_max_results(os_tree):
    llm = ScriptedLLM(['{"selected": ["2", "3"]}', '{"selected": ["2.1", "2.2"]}', '{"selected": ["3.1"]}'])
    r = TreeNavigator(os_tree, llm, max_results=3).retrieve("compare")
    assert [n.node_id for n in r.nodes] == ["2.1", "2.2", "3.1"]
    llm = ScriptedLLM(['{"selected": ["2", "3"]}', '{"selected": ["2.1", "2.2"]}'])
    r = TreeNavigator(os_tree, llm, max_results=2).retrieve("compare")
    assert [n.node_id for n in r.nodes] == ["2.1", "2.2"] and r.llm_calls == 2


def test_call_budget_keeps_subtree(os_tree):
    r = TreeNavigator(os_tree, ScriptedLLM(['{"selected": ["4"]}']), max_calls=1).retrieve("memory?")
    assert [n.node_id for n in r.nodes] == ["4"]
    assert r.context_words > 150


def test_history_in_prompt(os_tree):
    llm = ScriptedLLM(['{"selected": []}'])
    TreeNavigator(os_tree, llm).retrieve("and the second one?", history=["What is paging?"])
    assert "EARLIER QUESTIONS: What is paging?" in llm.prompts[0]


def test_answer_with_mock(os_tree):
    ans = TreeNavigator(os_tree, MockLLM()).answer("What are the four Coffman conditions for deadlock?")
    assert ans.sources == ["3.1"]
    assert "circular wait" in ans.text
    d = ans.to_dict()
    assert d["citations"] == ["[3.1] 3.1 Coffman Conditions (p. 4)"]
    assert d["llm_calls"] == 3 and d["path"][0]["selected"] == ["3"]
    json.dumps(d)


def test_answer_sources_validated(os_tree):
    llm = ScriptedLLM(
        ['{"selected": ["1"]}', '{"selected": ["1.2"]}', '{"answer": "Threads share code.", "sources": ["1.2", "9"]}']
    )
    ans = TreeNavigator(os_tree, llm).answer("threads?")
    assert ans.text == "Threads share code." and ans.sources == ["1.2"]


def test_answer_plain_text_reply(os_tree):
    llm = ScriptedLLM(['{"selected": ["5"]}', '{"selected": ["5.2"]}', "SCAN is the elevator algorithm."])
    ans = TreeNavigator(os_tree, llm).answer("elevator?")
    assert ans.text == "SCAN is the elevator algorithm." and ans.sources == ["5.2"]


def test_answer_when_nothing_found(os_tree):
    ans = TreeNavigator(os_tree, ScriptedLLM(['{"selected": []}'])).answer("cricket?")
    assert "could not find" in ans.text and ans.sources == []


def test_context_truncates(os_tree):
    nav = TreeNavigator(os_tree, MockLLM(), max_context_words=30)
    ctx = nav.context([os_tree.get("4"), os_tree.get("5")])
    assert ctx.startswith("### [4] 4 Memory Management (pp. 5-6)")
    assert "[5]" not in ctx
    assert len(ctx.split("\n", 1)[1].split()) == 30


def test_mock_navigation_is_deterministic(os_tree):
    q = "Which page replacement algorithm shows Belady's anomaly?"
    a = TreeNavigator(os_tree, MockLLM()).retrieve(q)
    b = TreeNavigator(os_tree, MockLLM()).retrieve(q)
    assert [n.node_id for n in a.nodes] == [n.node_id for n in b.nodes] and a.nodes[0].node_id == "4.3"
