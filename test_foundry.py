import pytest
from azure.core.exceptions import ClientAuthenticationError

from agents.foundry_client import enable_foundry_tracing, get_openai_client


def test_foundry_client_optional():
    oai = get_openai_client()
    if oai is None:
        pytest.skip("OpenAI client not configured in local mode")

    try:
        resp = oai.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": "Reply OK"}],
            max_tokens=5,
        )
    except ClientAuthenticationError:
        pytest.skip("Azure auth not available in this environment")
    assert resp.choices[0].message.content


def test_tracing_enable_runs():
    enable_foundry_tracing()
