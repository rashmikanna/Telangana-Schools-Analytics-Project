"""The 'Ask the data' assistant, tested with a scripted stand-in for the language model (no API key needed)."""
import json
import pandas as pd
import pytest
from src.assistant.ask import ask, check_code, run_code, UnsafeCode

SCHOOLS = pd.DataFrame({"district": ["A", "A", "B"], "enrolment": [10, 20, 30], "is_single_teacher": [True, False, True]},
                       index=["1", "2", "3"])
TABLES = {"schools": SCHOOLS, "districts": pd.DataFrame(), "history": pd.DataFrame()}


def scripted(*replies):
    it = iter(replies)
    return lambda prompt: next(it)


@pytest.mark.parametrize("code", ["import os", "open('x')", "schools.to_csv('x')", "pd.read_csv('x')", "result = ().__class__",
                                  "result = schools.apply(len)", "result = eval('1')", "result = getattr(schools, 'x')"])
def test_unsafe_code_is_refused(code):
    with pytest.raises(UnsafeCode):
        check_code(code)


def test_answer_comes_from_the_query():
    code = "result = schools[schools.is_single_teacher].groupby('district').size()"
    a = ask("single-teacher schools by district?", TABLES,
            scripted(json.dumps({"code": code, "explanation": "counts"}), "A has 1 and B has 1."), "2017-18", ["2017-18"])
    assert a.result.to_dict() == {"A": 1, "B": 1}
    assert a.text == "A has 1 and B has 1." and a.code == code


def test_failed_code_is_retried_once_with_the_error():
    bad = json.dumps({"code": "result = schools.no_such_column.sum()", "explanation": ""})
    good = json.dumps({"code": "result = int(schools.enrolment.sum())", "explanation": "total"})
    a = ask("total students?", TABLES, scripted(bad, good, "60 students."), "2017-18", ["2017-18"])
    assert a.result == 60 and len(a.attempts) == 2


def test_tables_are_not_changed_by_the_query():
    run_code("schools['enrolment'] = 0\nresult = 1", TABLES)
    assert SCHOOLS.enrolment.sum() == 60


def test_busy_model_is_retried_then_falls_back(monkeypatch):
    import src.assistant.ask as A

    class R:
        def __init__(self, code, text=""):
            self.status_code, self.text = code, text
        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}

    calls = []
    def fake_post(url, **kw):
        calls.append(url.split("/models/")[1].split(":")[0])
        return R(503, "high demand") if "3.6" in url else R(200)
    import requests, time
    monkeypatch.setattr(requests, "post", fake_post)
    monkeypatch.setattr(time, "sleep", lambda s: None)
    assert A.gemini("k")("hi") == "ok"
    assert calls == ["gemini-3.6-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]
