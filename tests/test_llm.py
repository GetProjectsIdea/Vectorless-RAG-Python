import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from vectorless_rag.llm import LLM, LLMError, MockLLM, OllamaLLM, ScriptedLLM, get_llm
from vectorless_rag.navigator import TreeNavigator

CHOOSE = """TASK: choose_sections
QUESTION: How does round robin use a time quantum?
MAX_SELECT: 2
CANDIDATES:
[2.1] 2.1 FCFS and SJF (p. 2)
    summary: First come first served and shortest job first. Keywords: fcfs, sjf.
[2.2] 2.2 Round Robin (p. 3)
    summary: Every process gets a fixed time quantum. Keywords: quantum, robin.
[2.3] 2.3 Priority Scheduling (p. 3)
    summary: Priority numbers and aging. Keywords: priority, aging.
"""


def test_mock_choose_picks_best():
    reply = json.loads(MockLLM().complete(CHOOSE))
    assert reply["selected"] == ["2.2"]
    assert "Round Robin" in reply["reason"]


def test_mock_choose_none_when_no_overlap():
    prompt = CHOOSE.replace("How does round robin use a time quantum?", "Who won the cricket match?")
    assert json.loads(MockLLM().complete(prompt))["selected"] == []


def test_mock_choose_runner_up():
    prompt = CHOOSE.replace("How does round robin use a time quantum?", "Compare fcfs with priority")
    sel = json.loads(MockLLM(runner_up_ratio=0.5).complete(prompt))["selected"]
    assert set(sel) == {"2.1", "2.3"}


def test_mock_respects_max_select():
    prompt = CHOOSE.replace("MAX_SELECT: 2", "MAX_SELECT: 1").replace(
        "How does round robin use a time quantum?", "Compare fcfs with priority"
    )
    assert len(json.loads(MockLLM(runner_up_ratio=0.1).complete(prompt))["selected"]) == 1


def test_mock_answer_extracts_sentences():
    prompt = """TASK: answer
QUESTION: What is starvation?
CONTEXT:
### [2.3] 2.3 Priority Scheduling (p. 3)
Each process gets a priority. Low priority processes may never run, which is called starvation. Aging fixes it.
INSTRUCTIONS: reply"""
    reply = json.loads(MockLLM().complete(prompt))
    assert "starvation" in reply["answer"]
    assert reply["sources"] == ["2.3"]


def test_mock_answer_not_found():
    prompt = "TASK: answer\nQUESTION: zebra?\nCONTEXT:\n### [1] A (p. 1)\nNothing here.\nINSTRUCTIONS: x"
    assert json.loads(MockLLM().complete(prompt))["sources"] == []


def test_mock_unknown_task_and_call_count():
    m = MockLLM()
    assert "error" in json.loads(m.complete("hello"))
    assert m.calls == 1


def test_mock_reads_real_navigator_prompt(os_tree):
    nav = TreeNavigator(os_tree, MockLLM())
    reply = json.loads(MockLLM().complete(nav.choose_prompt("What is a deadlock?", os_tree.root)))
    assert reply["selected"][0] == "3"


def test_scripted_llm_records_prompts():
    s = ScriptedLLM(["a", "b"])
    assert s.complete("p1") == "a" and s.complete("p2") == "b"
    assert s.prompts == ["p1", "p2"]
    with pytest.raises(LLMError):
        s.complete("p3")


def test_protocol_and_factory():
    assert isinstance(MockLLM(), LLM)
    assert isinstance(get_llm("mock"), MockLLM)
    o = get_llm("ollama", model="llama3.2:3b", host="localhost:9999", timeout=5)
    assert isinstance(o, OllamaLLM) and o.model == "llama3.2:3b" and o.host == "http://localhost:9999"
    assert o.timeout == 5
    with pytest.raises(ValueError):
        get_llm("gpt")


def test_ollama_payload():
    body = OllamaLLM("qwen2.5:1.5b").payload("hi", json_mode=True)
    assert body["format"] == "json" and body["stream"] is False and body["options"]["temperature"] == 0.0
    assert "format" not in OllamaLLM().payload("hi")


def test_ollama_env_host(monkeypatch):
    monkeypatch.setenv("OLLAMA_HOST", "http://box:1234/")
    assert OllamaLLM().host == "http://box:1234"


class _Handler(BaseHTTPRequestHandler):
    replies: list = []
    seen: list = []

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Handler.seen.append((self.path, body))
        data = json.dumps(_Handler.replies.pop(0)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


@pytest.fixture
def fake_ollama():
    server = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    _Handler.seen = []
    yield server, f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_ollama_complete_against_fake_server(fake_ollama):
    _, url = fake_ollama
    _Handler.replies = [{"response": '{"selected": ["1"]}'}]
    out = OllamaLLM("tiny", host=url).complete("prompt text", json_mode=True)
    assert out == '{"selected": ["1"]}'
    path, body = _Handler.seen[0]
    assert path == "/api/generate" and body["model"] == "tiny" and body["prompt"] == "prompt text"


def test_ollama_error_field(fake_ollama):
    _, url = fake_ollama
    _Handler.replies = [{"error": "model not found"}]
    with pytest.raises(LLMError, match="model not found"):
        OllamaLLM("missing", host=url).complete("x")


def test_ollama_unreachable():
    with pytest.raises(LLMError, match="Cannot reach Ollama"):
        OllamaLLM(host="http://127.0.0.1:9", timeout=2).complete("x")
