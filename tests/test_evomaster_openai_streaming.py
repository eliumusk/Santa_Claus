from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
EVO_ROOT = ROOT / "EvoMaster"
if str(EVO_ROOT) not in sys.path:
    sys.path.insert(0, str(EVO_ROOT))

from evomaster.utils.llm import LLMConfig, OpenAILLM


def test_openai_llm_uses_streaming_and_combines_content() -> None:
    class FakeCompletions:
        def create(self, **params):
            assert params["stream"] is True
            return iter(
                [
                    SimpleNamespace(
                        id="chunk_1",
                        model="fake-model",
                        usage=None,
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(content="hello", tool_calls=None),
                                finish_reason=None,
                            )
                        ],
                    ),
                    SimpleNamespace(
                        id="chunk_2",
                        model="fake-model",
                        usage=None,
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(content=" world", tool_calls=None),
                                finish_reason="stop",
                            )
                        ],
                    ),
                ]
            )

    llm = OpenAILLM(LLMConfig(provider="openai", model="fake-model", api_key="key"))
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))

    response = llm._call([{"role": "user", "content": "hi"}])

    assert response.content == "hello world"
    assert response.finish_reason == "stop"
    assert response.usage == {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def test_openai_llm_combines_streaming_tool_call_arguments() -> None:
    class FakeCompletions:
        def create(self, **params):
            assert params["stream"] is True
            return iter(
                [
                    SimpleNamespace(
                        id="chunk_1",
                        model="fake-model",
                        usage=None,
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(
                                    content=None,
                                    tool_calls=[
                                        SimpleNamespace(
                                            index=0,
                                            id="call_1",
                                            type="function",
                                            function=SimpleNamespace(
                                                name="execute_bash",
                                                arguments='{"command"',
                                            ),
                                        )
                                    ],
                                ),
                                finish_reason=None,
                            )
                        ],
                    ),
                    SimpleNamespace(
                        id="chunk_2",
                        model="fake-model",
                        usage=None,
                        choices=[
                            SimpleNamespace(
                                delta=SimpleNamespace(
                                    content=None,
                                    tool_calls=[
                                        SimpleNamespace(
                                            index=0,
                                            id=None,
                                            type=None,
                                            function=SimpleNamespace(
                                                name=None,
                                                arguments=':"pwd"}',
                                            ),
                                        )
                                    ],
                                ),
                                finish_reason="tool_calls",
                            )
                        ],
                    ),
                ]
            )

    llm = OpenAILLM(LLMConfig(provider="openai", model="fake-model", api_key="key"))
    llm.client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))

    response = llm._call(
        [{"role": "user", "content": "hi"}],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "execute_bash",
                    "parameters": {"type": "object", "properties": {}},
                },
            }
        ],
    )

    assert response.tool_calls is not None
    assert response.tool_calls[0].id == "call_1"
    assert response.tool_calls[0].function.name == "execute_bash"
    assert response.tool_calls[0].function.arguments == '{"command":"pwd"}'
