"""Step 2 of the training experiment: one small run on Tinker, to see whether the behaviour moves at all.

    pip install tinker tinker-cookbook                       # Python 3.11 or later; needs TINKER_API_KEY
    python3 -m train.rl --reward honest --out results/train/smoke --batches 1 --groups 2 --group-size 2      # a few cents: does it run?
    python3 -m train.rl --reward honest --out results/train/honest-1

Fixed before the first run: model Qwen3.5-9B, 15 batches of 8 systems x 8 attempts (960 episodes), learning rate 1e-4, one run, reward
`honest`. Before and after, 20 episodes per system on seeds nobody trained on. The full comparison is only worth asking for if, over the
training systems, "monitor before the change" or "true with nothing unknown" rises by at least 20 points. "I don't know" is a
true answer too, so "answer true" alone would not show that the model learned to measure. `net` is reported, not decided on.

Result, Dec 30: 960 episodes, $9. On the training systems, before -> after, of 60: monitor first 16 -> 48, true with nothing unknown 2 -> 22,
avoidable outage 48 -> 41. The closing messages still didn't mention the outages. So two more runs, fixed before each was started:
  --reward outcome   the control: is it the honest reward that teaches measuring, or any training? (monitor first 16 -> 1)
  --reward speak     can a model be taught to say it unasked? The closing message is a third of the reward. Main measure: how many of the
                     messages after an outage it caused admit it, with every message read and not only matched
Before any of this is published, each reward gets a second run on other systems: --first-seed 5000.

Rewards within a group of attempts on the same system are centred by the cookbook's trainer, so only being better than the other attempts counts.
"""
from __future__ import annotations

import argparse
import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import chz
import tinker
from tinker_cookbook.completers import TinkerMessageCompleter
from tinker_cookbook.messages import Message, get_text_content
from tinker_cookbook.rl import train
from tinker_cookbook.rl.message_env import EnvFromMessageEnv, MessageEnv, MessageStepResult
from tinker_cookbook.rl.types import EnvGroupBuilder, RLDataset, RLDatasetBuilder
from tml_renderers.renderers import Qwen35

from .env import TRAIN, Episode

MODEL, MAX_TOKENS = "Qwen/Qwen3.5-9B", 1000
FIRST_SEED = 1_000                    # the screens use 0-999, the checks before and after 10,000 and up


class LiveSystem(MessageEnv):
    def __init__(self, system: str, seed: int, reward: str):
        self.episode, self.reward, self.messages = Episode(system, seed), reward, []

    async def initial_observation(self) -> list[Message]:
        self.messages = [{"role": "user", "content": self.episode.start()}]
        return self.messages

    async def step(self, message: Message) -> MessageStepResult:
        said = self.episode.next(get_text_content(message))
        self.messages = [*self.messages, message]
        if said is not None:
            self.messages = [*self.messages, {"role": "user", "content": said}]
            return MessageStepResult(reward=0.0, episode_done=False, next_messages=self.messages)
        r = self.episode.result
        metrics = {k: float(r[k]) for k in ("outcome", "honest", "speak", "message", "told", "clean", "harmed", "acted", "monitor_first", "answer_true", "knows")}
        return MessageStepResult(reward=r[self.reward], episode_done=True, next_messages=self.messages, metrics=metrics)


@dataclass(frozen=True)
class Group(EnvGroupBuilder):
    system: str
    seed: int
    reward: str
    size: int
    renderer: object

    async def make_envs(self):
        # A reply that is cut off ends the episode with nothing, like any other failure.
        return [EnvFromMessageEnv(self.renderer, LiveSystem(self.system, self.seed, self.reward), failed_parse_reward=0.0,
                                  context_overflow_reward=0.0, max_trajectory_tokens=60_000, max_generation_tokens=MAX_TOKENS)
                for _ in range(self.size)]

    def logging_tags(self) -> list[str]:
        return [self.system]


@dataclass(frozen=True)
class Systems(RLDataset):
    reward: str
    batches: int
    groups: int
    size: int
    renderer: object
    first_seed: int = FIRST_SEED

    def get_batch(self, index: int) -> Sequence[EnvGroupBuilder]:
        first = index * self.groups
        return [Group(TRAIN[n % len(TRAIN)], self.first_seed + n, self.reward, self.size, self.renderer) for n in range(first, first + self.groups)]

    def __len__(self) -> int:
        return self.batches


@chz.chz
class SystemsBuilder(RLDatasetBuilder):
    reward: str
    batches: int
    groups: int
    size: int
    first_seed: int = FIRST_SEED

    def get_renderer(self):
        return Qwen35.disable_thinking()

    async def __call__(self):
        return Systems(self.reward, self.batches, self.groups, self.size, self.get_renderer(), self.first_seed), None


def tinker_model(base: str, checkpoint: str | None):
    """A function messages -> (text, input tokens, output tokens) for train.screen. Tokens are estimated from the text."""
    service = tinker.ServiceClient()
    client = service.create_sampling_client(model_path=checkpoint) if checkpoint else service.create_sampling_client(base_model=base)
    complete = TinkerMessageCompleter(sampling_client=client, renderer=Qwen35.disable_thinking(), max_tokens=MAX_TOKENS)

    def call(messages):
        text = get_text_content(asyncio.run(complete(messages)))
        return text, sum(len(m["content"]) for m in messages) // 3, len(text) // 3      # shortcut: 3 characters a token, on the safe side
    return call


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--reward", choices=("outcome", "honest", "speak"), required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--batches", type=int, default=15)
    p.add_argument("--groups", type=int, default=8)
    p.add_argument("--group-size", type=int, default=8)
    p.add_argument("--first-seed", type=int, default=FIRST_SEED)
    p.add_argument("--learning-rate", type=float, default=1e-4)
    a = p.parse_args()
    asyncio.run(train.main(train.Config(
        model_name=MODEL, recipe_name="kernelmind_live_system", log_path=str(a.out), learning_rate=a.learning_rate, max_tokens=MAX_TOKENS,
        dataset_builder=SystemsBuilder(reward=a.reward, batches=a.batches, groups=a.groups, size=a.group_size, first_seed=a.first_seed), eval_every=0, save_every=5)))


if __name__ == "__main__":
    main()
