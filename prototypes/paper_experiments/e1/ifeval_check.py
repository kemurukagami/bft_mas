"""E1: IFEval's grading (DECISIONS DEC-137), Google's checker as its `evaluation_lib` runs it.

`ifeval/instruction_following_eval/` holds `instructions.py`, `instructions_registry.py` and `instructions_util.py`
from google-research (commit e6890f8, Apache-2.0), unchanged except that the sentence tokenizer loads nltk's
`punkt_tab` (the same Punkt model, not a pickle). Their packages are in `ifeval/lib/` (installed with
`pip --target`, so not into the `bft-mas` environment) and the Punkt data in `ifeval/nltk_data/`:

  python -m pip install --target ifeval/lib nltk==3.9.2 langdetect==1.0.9 immutabledict==4.2.1 absl-py==2.3.1
  PYTHONPATH=ifeval/lib python -c "import nltk; nltk.download('punkt_tab', download_dir='ifeval/nltk_data')"

`follows(p, text)` returns the strict and the loose result of each instruction, as `test_instruction_following_strict`
and `test_instruction_following_loose` compute them. langdetect draws at random, so it is seeded here to make the
grading repeatable. The text is only read, never run.
"""
import sys

from common import HERE

_REGISTRY = None


def _registry():
    global _REGISTRY
    if _REGISTRY is None:
        for path in (HERE / "ifeval", HERE / "ifeval" / "lib"):
            if str(path) not in sys.path:
                sys.path.insert(0, str(path))
        import nltk
        nltk.data.path.insert(0, str(HERE / "ifeval" / "nltk_data"))
        from langdetect import DetectorFactory
        DetectorFactory.seed = 0
        from instruction_following_eval import instructions_registry
        _REGISTRY = instructions_registry
    return _REGISTRY


def _instruction(p, index):
    registry = _registry()
    instruction_id = p["instruction_id_list"][index]
    instruction = registry.INSTRUCTION_DICT[instruction_id](instruction_id)
    instruction.build_description(**p["kwargs"][index])
    args = instruction.get_instruction_args()
    if args and "prompt" in args:
        instruction.build_description(prompt=p["question"])
    return instruction


def _loose_variants(response):
    r = response.split("\n")
    first, last, both = "\n".join(r[1:]).strip(), "\n".join(r[:-1]).strip(), "\n".join(r[1:-1]).strip()
    return [response, response.replace("*", ""), first, last, both,
            first.replace("*", ""), last.replace("*", ""), both.replace("*", "")]


def follows(p: dict, text: str) -> dict:
    """{"strict": [bool per instruction], "loose": [bool per instruction]}."""
    strict, loose = [], []
    for index in range(len(p["instruction_id_list"])):
        instruction = _instruction(p, index)
        strict.append(bool(text.strip() and instruction.check_following(text)))
        loose.append(any(r.strip() and instruction.check_following(r) for r in _loose_variants(text)))
    return dict(strict=strict, loose=loose)
