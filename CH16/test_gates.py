from gates import schema_gate, reference_gate, run_chain

KNOWN = {"A-1", "A-2"}


def extract(x):
    return {"item": x["item"], "qty": 1}


def advise(x):
    return {**x, "advice": "核对库存"}


def test_chain_done():
    out = run_chain([extract, advise],
                    [schema_gate(["item", "qty"]), reference_gate("item", KNOWN)],
                    {"item": "A-1"})
    assert out["status"] == "done"


def test_exit_on_unknown_reference():
    out = run_chain([extract, advise],
                    [schema_gate(["item", "qty"]), reference_gate("item", KNOWN)],
                    {"item": "Z-9"})
    assert out["status"] == "exit" and "item" in out["reason"]


def test_exit_on_missing_field():
    out = run_chain([lambda x: {"item": "A-1"}], [schema_gate(["item", "qty"])], {})
    assert out["status"] == "exit"
