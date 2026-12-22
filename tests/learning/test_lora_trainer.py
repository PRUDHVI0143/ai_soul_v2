"""Unit tests for LoRATrainer formatting, prompt masking, and scheduler."""

from __future__ import annotations

import pytest

from ultron.learning.training.lora import HAS_TORCH, LoRATrainer, LoRATrainingConfig


def test_lora_config_defaults_and_seed() -> None:
    cfg = LoRATrainingConfig()
    assert cfg.warmup_ratio == 0.1
    assert cfg.seed == 42


def test_format_prompt_and_pair_include_optional_system() -> None:
    if not HAS_TORCH:
        pytest.skip("torch not installed")

    trainer = LoRATrainer.__new__(LoRATrainer)
    trainer.config = LoRATrainingConfig()
    trainer.tokenizer = None

    with_sys = {
        "system": "You are Soul in Pilot mode.",
        "input": "Open Calculator",
        "output": 'open "Calculator"',
    }
    prompt_str = trainer._format_prompt(with_sys)
    pair_str = trainer._format_pair(with_sys)

    assert prompt_str.startswith("<|system|>\nYou are Soul in Pilot mode.\n<|user|>\nOpen Calculator\n<|assistant|>\n")
    assert pair_str.startswith(prompt_str + 'open "Calculator"')

    no_sys = {"input": "hi", "output": "hello"}
    assert trainer._format_prompt(no_sys) == "<|user|>\nhi\n<|assistant|>\n"
    assert trainer._format_pair(no_sys) == "<|user|>\nhi\n<|assistant|>\nhello"


def test_cosine_warmup_scheduler_progression() -> None:
    if not HAS_TORCH:
        pytest.skip("torch not installed")
    import torch

    param = torch.nn.Parameter(torch.ones(2, 2))
    opt = torch.optim.AdamW([param], lr=1e-3)
    sched = LoRATrainer._build_scheduler(opt, total_steps=10, warmup_steps=2)

    lrs = []
    for _ in range(10):
        lrs.append(opt.param_groups[0]["lr"])
        opt.step()
        sched.step()

    assert lrs[0] < lrs[1]
    assert lrs[2] >= lrs[-1]
    assert lrs[-1] >= 1e-3 * 0.05 - 1e-9
