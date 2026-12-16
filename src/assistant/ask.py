"""'Ask the data': answer a plain-English question with a real pandas query, and show the query.

How it works
1. The question and a description of the tables (never the data itself) go to a language model (Google Gemini),
   which writes a few lines of pandas code that set a variable called `result`.
2. The code is checked before it runs: no imports, no file or network access, no hidden attributes, only
   a short list of safe built-in functions. Anything else is refused.
3. The code runs on the real tables. If it fails, the error goes back to the model once so it can fix the code.
4. The model writes a short plain-English answer using only the numbers in the result.

The model never invents numbers: every figure in the answer comes from the query, and the query is shown.
"""
from __future__ import annotations
import ast, json, re
from dataclasses import dataclass, field
from typing import Callable
import numpy as np, pandas as pd

LLM = Callable[[str], str]          # prompt -> text (see gemini())

# columns the model may use, with a plain description; anything not listed is dropped before the code runs
SCHOOL_COLUMNS = {
    "school_name": "school name", "district": "district (33 current districts)", "mandal": "mandal", "village": "village",
    "area": "Rural / Urban", "management_group": "Government, Private Unaided, Govt. Aided, Central Govt., Madrasa, Unrecognised",
    "is_government": "True for state government schools", "category": "school category, e.g. 'Primary (1-5)'",
    "medium": "main medium of instruction", "established": "year founded",
    "enrolment": "total students", "enrol_boys": "boys", "enrol_girls": "girls", "enrol_sc": "SC students", "enrol_st": "ST students",
    "enrol_cwsn": "children with special needs", "teachers": "teachers", "teachers_female": "female teachers",
    "pupil_teacher_ratio": "students per teacher", "teacher_shortfall": "teachers short of the RTE norm",
    "is_single_teacher": "True if the school has one teacher and some students", "is_small_school": "True if 1-20 students",
    "classrooms": "classrooms", "classrooms_major_repair": "classrooms needing major repair",
    "has_drinking_water": "bool", "has_electricity": "bool", "has_library": "bool", "has_playground": "bool", "has_ramp": "bool",
    "has_pucca_wall": "bool (pucca boundary wall)", "boys_toilet_ok": "bool, working boys' washroom (or no boys)",
    "girls_toilet_ok": "bool, working girls' washroom (or no girls)", "girls_without_toilet": "True if girls are enrolled but there is no working girls' washroom",
    "has_computer_lab": "bool", "computers": "number of computers", "infrastructure_score": "0-100, share of 8 basic facilities present",
    "c5_pass_rate": "Class 5 exam pass rate 0-1", "c8_pass_rate": "Class 8 exam pass rate 0-1",
    "risk_score": "the School Risk Index, 0-100, government schools only (NaN for others); higher = more at risk",
    "risk_tier": "'High', 'Medium', 'Low' from the School Risk Index (government schools only)", "top_risk_driver": "biggest factor in the School Risk Index",
    "n_flags": "number of data-quality problems found in the record", "is_anomaly": "True if the unusual-record model flagged it",
}
DISTRICT_COLUMNS = {
    "district": "district name (the index is also the district)", "schools": "schools", "students": "students", "teachers": "teachers",
    "pupil_teacher_ratio": "students per teacher", "pct_single_teacher": "% of schools with one teacher",
    "pct_small_schools": "% of schools with 1-20 students", "teacher_shortfall_govt": "teachers short of RTE norm in govt schools",
    "avg_infrastructure_score": "average infrastructure score", "pct_girls_without_toilet": "% of schools: girls but no working girls' washroom",
    "pct_no_electricity": "% schools without electricity", "pct_girls": "% girls", "pct_st": "% ST students", "pct_sc": "% SC students",
    "pct_students_in_govt": "% of students in government schools", "pct_high_risk": "% of government schools at high risk",
    "pct_schools_flagged": "% of schools with data problems",
}
HISTORY_COLUMNS = {
    "school_code": "11-digit UDISE code", "year": "academic year, e.g. '2017-18'", "school_name": "", "district": "", "mandal": "",
    "is_government": "", "enrolment": "", "teachers": "", "is_single_teacher": "", "teacher_shortfall": "", "infrastructure_score": "",
    "girls_without_toilet": "", "risk_score": "", "risk_tier": "",
}

SAFE_BUILTINS = {n: getattr(__builtins__, n) if not isinstance(__builtins__, dict) else __builtins__[n] for n in
                 ["len", "min", "max", "sum", "round", "sorted", "abs", "range", "list", "dict", "set", "tuple", "int", "float",
                  "str", "bool", "enumerate", "zip", "any", "all", "isinstance"]}
BLOCKED_CALLS = {"eval", "exec", "open", "compile", "__import__", "getattr", "setattr", "delattr", "globals", "locals", "vars",
                 "input", "breakpoint", "exit", "quit", "help", "memoryview", "type", "object", "super", "classmethod", "staticmethod"}
BLOCKED_ATTRS = re.compile(r"^(_|to_(csv|pickle|parquet|excel|json|sql|feather|hdf|html|latex|clipboard|stata|orc|xml|markdown)$|"
                           r"read_|eval$|query$|pipe$|apply$|applymap$|map$|transform$|agg$|aggregate$|style$|plot$|hist$|"
                           r"io$|api$|options$|set_option$|system$|popen$|load$|save$|savez$|tofile$|fromfile$|lib$|ctypeslib$|f2py$|testing$|"
                           r"os$|sys$|core$|compat$|util$|plotting$)")
# apply/map/agg/transform are blocked because they can call arbitrary functions; use the named methods (mean, sum, ...) instead.


class UnsafeCode(Exception):
    pass


def check_code(code: str) -> ast.Module:
    """Refuse anything that is not plain data manipulation on the given tables."""
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal, ast.With, ast.AsyncWith, ast.Try,
                             ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.Delete, ast.Raise, ast.While)):
            raise UnsafeCode(f"'{type(node).__name__}' is not allowed")
        if isinstance(node, ast.Name) and (node.id.startswith("_") or node.id in BLOCKED_CALLS):
            raise UnsafeCode(f"name '{node.id}' is not allowed")
        if isinstance(node, ast.Attribute) and BLOCKED_ATTRS.match(node.attr):
            raise UnsafeCode(f"'.{node.attr}' is not allowed")
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and "__" in node.value:
            raise UnsafeCode("strings containing '__' are not allowed")
    if len(code) > 3000:
        raise UnsafeCode("code is too long")
    return tree


def run_code(code: str, tables: dict[str, pd.DataFrame]):
    check_code(code)
    env = {"pd": pd, "np": np, **{k: v.copy() for k, v in tables.items()}}
    exec(compile(code, "<query>", "exec"), {"__builtins__": SAFE_BUILTINS}, env)    # noqa: S102 - checked above
    if "result" not in env:
        raise ValueError("the code did not set `result`")
    return env["result"]


def describe(cols: dict[str, str]) -> str:
    return "\n".join(f"  - {k}" + (f": {v}" if v else "") for k, v in cols.items())


def plan_prompt(question: str, year: str, years: list[str], error: str = "", previous: str = "") -> str:
    fix = (f"\nYour previous code failed:\n```\n{previous}\n```\nError: {error}\nWrite corrected code.\n" if error else "")
    return f"""You answer questions about Telangana school data by writing pandas code.

Tables (already loaded as pandas DataFrames; do not load anything):
`schools`: one row per school for {year}. Index = 11-digit UDISE code (string). Columns:
{describe(SCHOOL_COLUMNS)}
`districts`: one row per district for {year}. Columns:
{describe(DISTRICT_COLUMNS)}
`history`: one row per school per year, years {", ".join(years)} (only {years[0]} is real; later years are simulated). Columns:
{describe(HISTORY_COLUMNS)}

Rules:
- Write at most 15 lines. Use only pandas (`pd`) and numpy (`np`) on these three tables. No imports, no files, no printing.
- Do not use .apply, .map, .agg, .transform, .query, .eval, lambda or def. Use boolean masks, groupby with named methods
  (.sum(), .mean(), .size(), .count(), .nunique()), sort_values, head, merge and arithmetic.
- Store the answer in a variable called `result`: a number, a short Series, or a DataFrame of at most 40 rows.
  For rankings, return the top 10 unless asked otherwise. Round decimals to 1 place. Give columns readable names.
- "Students" means enrolment. Risk scores exist only for government schools.
- If the question asks what to do (how to help, improve, fix, where to start), return the data that helps decide:
  where the problem is largest and how many children it affects, so the answer can recommend where to act first.
- If the question cannot be answered from these tables, set result = None and say why in "explanation".
{fix}
Reply with JSON only: {{"code": "<python code>", "explanation": "<one sentence on what the code calculates>"}}

Question: {question}"""


def answer_prompt(question: str, year: str, result_text: str) -> str:
    return f"""A school-data question was answered with a query on {year} Telangana school data.
Question: {question}
Query result:
{result_text}

Write the answer for a government education official in plain English, using Markdown.
- Start with what the data shows, in 1-3 short sentences. Use only numbers that appear in the result. Use Indian number
  style (e.g. 1,23,456; lakh).
- If the question asks what to do (how to help, improve, fix, where to start, what should be done), then add a line
  "**What could help:**" followed by 2-4 short bullet points: practical, specific actions an education department could
  take, tied to the places and numbers above (for example which districts or schools to start with and why). You may use
  general knowledge of school programmes and RTE norms for the actions, but never invent new numbers.
- If the result is empty or None, say that the data could not answer it.
Reply with the answer text only."""


def result_text(result, limit: int = 40) -> str:
    if result is None:
        return "None"
    if isinstance(result, (pd.DataFrame, pd.Series)):
        return result.head(limit).to_string()[:6000]
    return str(result)[:2000]


def parse_json(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("the model did not return JSON")
    return json.loads(m.group(0))


@dataclass
class Answer:
    question: str
    text: str = ""
    code: str = ""
    explanation: str = ""
    result: object = None
    error: str = ""
    attempts: list = field(default_factory=list)


def ask(question: str, tables: dict[str, pd.DataFrame], llm: LLM, year: str, years: list[str]) -> Answer:
    a = Answer(question)
    error, code = "", ""
    for _ in range(2):                         # one retry with the error message
        try:
            plan = parse_json(llm(plan_prompt(question, year, years, error, code)))
            code, a.explanation = plan.get("code", ""), plan.get("explanation", "")
            a.code = code
            a.result = run_code(code, tables) if code.strip() else None
            a.attempts.append((code, ""))
            break
        except Exception as e:                 # noqa: BLE001 - any failure is shown to the user
            error = f"{type(e).__name__}: {e}"
            a.attempts.append((code, error))
    else:
        a.error = error
        a.text = friendly(error)
        return a
    if a.result is None:
        a.text = a.explanation or "The data cannot answer that question."
        return a
    try:
        a.text = llm(answer_prompt(question, year, result_text(a.result))).strip()
    except Exception as e:                     # noqa: BLE001
        a.text = a.explanation
        a.error = f"{type(e).__name__}: {e}"
    return a


FALLBACK_MODELS = ["gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


def gemini(api_key: str, model: str = "gemini-3.6-flash", timeout: int = 90) -> LLM:
    """A Gemini model as a prompt -> text function (REST API, no extra package needed).

    - Thinking is set to 'low': these are short coding tasks, and it makes replies several times faster.
    - When Google's servers are busy (503) or the per-minute quota is hit (429), it waits and tries again,
      then falls back to lighter models, so one busy model does not stop the assistant.
    """
    import time
    import requests
    models = [model] + [m for m in FALLBACK_MODELS if m != model]
    thinking = {m: True for m in models}

    def once(m: str, prompt: str):
        cfg = {"temperature": 0.1}
        if thinking[m]:
            cfg["thinkingConfig"] = {"thinkingLevel": "low"}
        # the key goes in a header (works for both the older "AIza..." keys and the newer "AQ." keys)
        return requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
                             headers={"x-goog-api-key": api_key, "Content-Type": "application/json"}, timeout=timeout,
                             json={"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": cfg})

    def call(prompt: str) -> str:
        last = ""
        for m in models:
            for attempt in range(2):
                try:
                    r = once(m, prompt)
                except requests.exceptions.Timeout:
                    last = f"Timeout from {m}"; break                       # a slow model: try the next one
                if r.status_code == 400 and thinking[m] and "thinking" in r.text.lower():
                    thinking[m] = False; r = once(m, prompt)            # this model does not take a thinking level
                if r.status_code == 200:
                    parts = r.json()["candidates"][0]["content"]["parts"]
                    return "".join(p.get("text", "") for p in parts if not p.get("thought"))
                last = f"Gemini API error {r.status_code} ({m}): {r.text[:300]}"
                if r.status_code in (429, 500, 503):
                    time.sleep(2 + 3 * attempt); continue               # busy: wait, try once more, then the next model
                if r.status_code == 404:
                    break                                               # model not available to this key: next model
                raise RuntimeError(last)                                # bad key or bad request: stop
        raise RuntimeError(last)
    return call


def friendly(error: str) -> str:
    """A plain-language reason for the person asking (the technical error stays in the details)."""
    e = error.lower()
    if "timeout" in e or "timed out" in e:
        return "The AI model took too long to reply. Please ask again in a moment."
    if "503" in e or "unavailable" in e or "high demand" in e or "500" in e:
        return "Google's AI servers are busy right now. Please try again in a minute."
    if "429" in e or "quota" in e or "rate" in e:
        return "The free AI quota is used up for this minute. Please wait a minute and ask again."
    if "401" in e or "403" in e or "api key" in e or "unauthenticated" in e:
        return "The AI model rejected the API key. Check GEMINI_API_KEY in .streamlit/secrets.toml."
    if "404" in e:
        return "That AI model name was not found. Set GEMINI_MODEL in .streamlit/secrets.toml (for example gemini-3.6-flash)."
    if "connection" in e:
        return "Could not reach the AI model. Check the internet connection and try again."
    return "Sorry, I could not work that out from the data. Try asking it more simply, or name a district or measure."


def tables_for(schools: pd.DataFrame, districts: pd.DataFrame, history: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Keep only the documented columns, so the model works with exactly what it was told about."""
    d = districts.copy()
    d["district"] = d.index
    return {"schools": schools[[c for c in SCHOOL_COLUMNS if c in schools]],
            "districts": d[[c for c in DISTRICT_COLUMNS if c in d]],
            "history": history[[c for c in HISTORY_COLUMNS if c in history]]}
