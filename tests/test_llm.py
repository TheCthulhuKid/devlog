import json

import anthropic
import httpx2
import pytest
from pydantic import BaseModel

from miskatonic_log.llm import AnthropicClient, LLMAccessError, LLMError, SavedAnswers, Tool, Usage


class Summary(BaseModel):
    what_changed: str


class Commit(BaseModel):
    link: str


ANSWER = {"type": "text", "text": '{"what_changed": "Added retries."}'}
TOOL_CALL = {"type": "tool_use", "id": "toolu_1", "name": "read_diff", "input": {"link": "abc123"}}


def client_answering(stop_reason: str, *texts: str) -> AnthropicClient:
    return client_replying(stop_reason, [{"type": "text", "text": text} for text in texts])


def client_replying(
    stop_reason: str,
    content: list[dict],
    sent: list[dict] | None = None,
    usage: dict | None = None,
) -> AnthropicClient:
    message = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-5",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": usage or {"input_tokens": 1, "output_tokens": 1},
    }
    return client_receiving(200, message, sent)


def client_receiving(status: int, body: dict, sent: list[dict] | None = None) -> AnthropicClient:
    def reply(request: httpx2.Request) -> httpx2.Response:
        if sent is not None:
            sent.append(json.loads(request.content))
        return httpx2.Response(status, json=body)

    transport = httpx2.MockTransport(reply)
    http_client = anthropic.DefaultHttpxClient(transport=transport)
    sdk = anthropic.Anthropic(api_key="test", http_client=http_client, max_retries=0)
    return AnthropicClient(sdk, "claude-opus-5-5")


def test_adapter_returns_the_parsed_structured_output():
    client = client_answering("end_turn", json.dumps({"what_changed": "Added retries."}))

    answer = client.complete("You summarise work.", "Summarise this thread.", Summary)

    assert answer == Summary(what_changed="Added retries.")


def test_a_refusal_is_an_error_not_an_empty_answer():
    client = client_answering("refusal")

    with pytest.raises(LLMError, match="refusal"):
        client.complete("You summarise work.", "Summarise this thread.", Summary)


def test_a_rejected_key_is_an_access_error_not_a_failed_answer():
    error = {"type": "authentication_error", "message": "invalid x-api-key"}
    client = client_receiving(401, {"type": "error", "error": error})

    with pytest.raises(LLMAccessError, match="rejected"):
        client.complete("You summarise work.", "Summarise this thread.", Summary)


def test_tool_calls_stop_at_the_cap():
    client = client_replying("tool_use", [TOOL_CALL])
    runs = []

    def read_diff(commit: Commit) -> str:
        runs.append(commit)
        return "a diff"

    tool = Tool("read_diff", "The diff of a commit.", Commit, read_diff)
    with pytest.raises(LLMError, match="tool_use"):
        client.complete("You summarise work.", "Summarise this thread.", Summary, [tool])

    assert len(runs) == 8


def test_a_failing_tool_fails_the_answer():
    client = client_replying("tool_use", [TOOL_CALL])

    def read_diff(commit: Commit) -> str:
        raise RuntimeError("git failed")

    tool = Tool("read_diff", "The diff of a commit.", Commit, read_diff)
    with pytest.raises(LLMError, match="a tool failed"):
        client.complete("You summarise work.", "Summarise this thread.", Summary, [tool])


def test_usage_adds_up_over_every_request_of_an_answer():
    client = client_replying("tool_use", [TOOL_CALL])
    tool = Tool("read_diff", "The diff of a commit.", Commit, lambda commit: "a diff")

    with pytest.raises(LLMError):
        client.complete("You summarise work.", "Summarise this thread.", Summary, [tool])

    assert client.usage == Usage(input=10, cached=0, output=10)


def test_usage_shows_cache_writes_apart_from_reads():
    spent = {
        "input_tokens": 2,
        "cache_read_input_tokens": 30,
        "cache_creation_input_tokens": 500,
        "output_tokens": 7,
    }
    client = client_replying("end_turn", [ANSWER], usage=spent)

    client.complete("You summarise work.", "Summarise this thread.", Summary)

    assert client.usage == Usage(input=532, cached=30, output=7, written=500)


def test_a_request_with_tools_asks_for_caching():
    sent: list[dict] = []
    client = client_replying("end_turn", [ANSWER], sent)
    tool = Tool("read_diff", "The diff of a commit.", Commit, lambda commit: "a diff")

    client.complete("You summarise work.", "Summarise this thread.", Summary, [tool])

    assert sent[0]["cache_control"] == {"type": "ephemeral"}


def test_a_request_without_tools_does_not_ask_for_caching():
    sent: list[dict] = []
    client = client_replying("end_turn", [ANSWER], sent)

    client.complete("You summarise work.", "Summarise this thread.", Summary)

    assert "cache_control" not in sent[0]


def test_saved_answer_is_reused_without_asking_again(tmp_path):
    client = client_answering("end_turn", json.dumps({"what_changed": "Added retries."}))
    first = SavedAnswers(client, tmp_path).complete("You summarise.", "This thread.", Summary)

    again = SavedAnswers(client, tmp_path).complete("You summarise.", "This thread.", Summary)

    assert again == first
    assert client.usage.output == 1


def test_changed_prompt_or_model_asks_again(tmp_path):
    client = client_answering("end_turn", json.dumps({"what_changed": "Added retries."}))
    saved = SavedAnswers(client, tmp_path)
    saved.complete("You summarise.", "This thread.", Summary)

    saved.complete("You summarise.", "Another thread.", Summary)
    client.model = "claude-sonnet-5-5"
    saved.complete("You summarise.", "This thread.", Summary)

    assert client.usage.output == 3
