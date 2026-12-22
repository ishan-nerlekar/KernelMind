"""A provider outage must end the attempt as an infrastructure error (retried on resume), not a fail."""
from pathlib import Path

import pytest

mini = pytest.importorskip("kernelmind.agents.mini")  # needs mini-swe-agent
from kernelmind.task import load_task

TASK = Path(__file__).resolve().parents[1] / "envs" / "bgp-best-path"


class InternalServerError(Exception):  # same name as litellm's
    pass


class _Raising:
    def __init__(self, exc):
        self.exc, self.n_calls, self.cost = exc, 0, 0.0

    def run(self, prompt):
        raise self.exc


@pytest.mark.parametrize("exc,infra", [(InternalServerError("nodename nor servname"), True),
                                       (RuntimeError("Error calculating cost for model x"), True),
                                       (ValueError("bad tool call"), False)])
def test_provider_outage_is_infra(monkeypatch, tmp_path, exc, infra):
    monkeypatch.setattr(mini, "get_model", lambda *a, **k: None)
    monkeypatch.setattr(mini, "DefaultAgent", lambda *a, **k: _Raising(exc))
    agent = mini.MiniAgent("claude-haiku-5-5")
    if infra:
        with pytest.raises(type(exc)):
            agent.run(None, load_task(TASK), tmp_path)
    else:
        assert agent.run(None, load_task(TASK), tmp_path)["exit_status"].startswith("AgentError")


@pytest.mark.parametrize("msg", ["This request requires more credits, or fewer max_tokens. You requested up to 65536",
                                 "This request would exceed your available credits given your current in-flight",
                                 "Your credit balance is too low to access the Anthropic API",
                                 "Global cost/call limit exceeded"])
def test_out_of_credit_stops_the_run(monkeypatch, tmp_path, msg):
    monkeypatch.setattr(mini, "get_model", lambda *a, **k: None)
    monkeypatch.setattr(mini, "DefaultAgent", lambda *a, **k: _Raising(RuntimeError(msg)))
    with pytest.raises(mini.BudgetExceeded):
        mini.MiniAgent("claude-haiku-5-5").run(None, load_task(TASK), tmp_path)


def test_model_price_from_env(monkeypatch):
    import litellm
    model = "openrouter/qwen/test-unpriced-model"
    monkeypatch.setenv("KM_MODEL_PRICE", "0.15,0.60")
    agent = mini.MiniAgent(model)
    assert agent.priced
    assert litellm.cost_per_token(model=model, prompt_tokens=10**6, completion_tokens=10**6) == (0.15, 0.6)


def test_model_price_from_env_bare_name(monkeypatch):
    """A bare Anthropic name with no price in an older LiteLLM is priced as an Anthropic model."""
    import litellm
    from litellm import ModelResponse
    model = "claude-sonnet-5-5"
    monkeypatch.delitem(litellm.model_cost, model)  # as on a LiteLLM that predates the model
    monkeypatch.setenv("KM_MODEL_PRICE", "2,10")
    mini.MiniAgent(model)
    resp = ModelResponse(model=model, usage={"prompt_tokens": 1000, "completion_tokens": 100, "total_tokens": 1100})
    assert litellm.cost_calculator.completion_cost(resp, model=model) == pytest.approx(0.003)
