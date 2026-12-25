# hezhong_ops/versions.py（示意）：读取实际加载的各项版本
import hashlib, os

import yaml

from .models import prompts
from .rules import core
from .service.fetch import ACCESS_LIST
from .service.response import RESPONSE_VERSION

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _digest(*paths):
    h = hashlib.sha256()
    for p in paths:
        with open(os.path.join(ROOT, p), "rb") as f:
            h.update(f.read())
    return h.hexdigest()[:12]


def loaded_versions(params=None):
    params = params or core.load_params()
    with open(os.path.join(ROOT, "hezhong_ops/evals/thresholds.yaml"), encoding="utf-8") as f:
        gate = yaml.safe_load(f)
    return {
        "rules": params.rules_version,
        "rule_data": _digest("hezhong_ops/rules/params.yaml", "hezhong_ops/rules/swap_words.yaml",
                             "hezhong_ops/rules/hint_words.yaml"),
        "clock_start": params.clock_start,
        "model": prompts.TEMPLATE.version if params.model_enabled else "无",
        "response": RESPONSE_VERSION,
        "eval_set": gate["eval_set"], "rubric": gate["rubric"], "gate": gate["version"],
        "dependencies": _digest("requirements.lock"),
        "access_list": " ".join(ACCESS_LIST),
    }
