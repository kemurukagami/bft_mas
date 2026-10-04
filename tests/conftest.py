from copy import deepcopy
import json
from pathlib import Path

import pytest


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture
def scenario():
    def load(name="bft_f1"):
        return deepcopy(json.loads((EXAMPLES / f"{name}.json").read_text()))
    return load
