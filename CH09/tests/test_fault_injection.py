from hezhong_ops.ingest.fault_injection import run_all


def test_all_fault_scenarios_behave_as_expected():
    results = run_all()
    assert [r["name"] for r in results] == [f"F{i}" for i in range(1, 9)]
    failed = [r for r in results if not r["ok"]]
    assert not failed, failed
