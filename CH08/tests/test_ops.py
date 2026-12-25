# tests/test_ops.py：临时项检查、组件版本比对、评估运行器输出、操作日志
import json, os, subprocess, sys
import pytest
import yaml

from hezhong_ops.evals import runner
from hezhong_ops.service import feedback
from hezhong_ops.service.response import Handoff, Verdict
from hezhong_ops.versions import loaded_versions

from conftest import ROOT


def temp_check(date):
    return subprocess.run([sys.executable, "ci/check_temp_items.py", date], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})


@pytest.mark.parametrize("date, code, word", [
    ("2027-06-01", 0, "通过"), ("2027-07-05", 0, "警告"), ("2027-08-01", 1, "已到期")])
def test_temp_items(date, code, word):
    r = temp_check(date)
    assert r.returncode == code and word in r.stdout


def test_component_list_matches_loaded_versions():
    with open(os.path.join(ROOT, "docs/component_list.yaml"), encoding="utf-8") as f:
        listed = yaml.safe_load(f)["auto"]
    loaded = loaded_versions()
    assert {k: loaded[k] for k in listed} == listed


def report(capsys, monkeypatch, tmp_path, split):
    monkeypatch.chdir(tmp_path)
    runner.main(["--split", split])
    text = capsys.readouterr().out
    for s in runner.load(split):
        for rec in s.inputs["records"].values():
            assert rec.get("desc", "\0") not in text          # 输出不含工单文本
    return json.loads(text)


def test_holdout_report_is_summary_only(capsys, monkeypatch, tmp_path):
    r = report(capsys, monkeypatch, tmp_path, "holdout")
    assert "failures" not in r and "not_scored" not in r
    assert not any(s.sample_id in json.dumps(r) for s in runner.load("holdout"))
    assert (tmp_path / "out" / "holdout_runs.jsonl").read_text(encoding="utf-8").count("\n") == 1


def test_dev_report(capsys, monkeypatch, tmp_path):
    r = report(capsys, monkeypatch, tmp_path, "dev")
    assert r["hard_fail_runs"] == {"citation_exists": 0, "access_ok": 0, "handoff_high": 0}


def test_operation_log(tmp_path):
    v = Verdict("TT-1", "handoff", (), handoff=Handoff(None, "read_failed", "x"))
    log = str(tmp_path / "log.jsonl")
    feedback.record(log, "值班主管", v, "确认")
    with pytest.raises(ValueError):
        feedback.record(log, "值班主管", v, "更正")
    feedback.record(log, "值班主管", v, "更正", correction="应转交", snapshot={"desc": "x"})
    assert len(open(log, encoding="utf-8").readlines()) == 2
