# TS Edu-Analytics

**A data platform that shows Telangana's education officials, and the public, which schools need teachers, facilities or data corrections first, and whether things improve year after year.**

Built on the government's school census (DISE/UDISE+): real data for all 42,834 schools in 2017-18, plus a yearly pipeline that is ready for each new year's upload.

---

## Screenshots

| Overview | Trends |
|---|---|
| ![Overview](docs/screenshots/overview.jpg) | ![Trends](docs/screenshots/trends.jpg) |
| **At-risk schools** | **Data verification** |
| ![At-risk schools](docs/screenshots/at_risk.jpg) | ![Data verification](docs/screenshots/data_verification.jpg) |
| **School profile** | **Ask AI** |
| ![School profile](docs/screenshots/school_profile.jpg) | ![Ask AI](docs/screenshots/ask_ai.jpg) |

---

## The problem

Every school in India reports its students, teachers and facilities to the government once a year. This data could tell a district officer exactly where a second teacher or a girls' washroom is needed. In practice it is hard to use:

- **Scattered and messy.** The data comes as 11 separate files with coded columns, and the records contain many contradictions (44% of schools have at least one).
- **Not used for follow-up.** There is no simple way to see whether last year's problems were fixed, or which districts are falling behind.
- **Not open.** School-level data has not been published openly since 2017-18. Later years are released only as state and district totals, or to researchers on request.

## The proposed system

TS Edu-Analytics is designed as a platform run **with the School Education Department and open to the public**, for transparency and accountability:

```mermaid
flowchart LR
    A[Schools submit<br/>yearly UDISE+ data] --> B[Pipeline<br/>clean · check · compare<br/>with last year]
    B --> C[Officials<br/>at-risk lists, district<br/>and mandal reports]
    B --> D[Public<br/>school report cards,<br/>trends, open data]
    B --> E[Data verification<br/>queue for mandal<br/>officers]
    E -- corrected records --> A
```

1. Each year's upload is cleaned and checked **the same way, automatically**.
2. Every school is compared with **its own record from last year**, which catches errors a single year cannot reveal.
3. Officials get ranked, explainable lists of schools that need help. The public gets the same numbers, so progress (or the lack of it) is visible.
4. Records that look wrong go back to mandal officers to correct, so the data improves every year.

**What this needs from the government:** yearly school-level UDISE+ data with stable school codes, and a correction step where headmasters fix flagged records and mandal officers confirm them.

## What is built

| Part | Status |
|---|---|
| Cleaning, checks and indicators for the real 2017-18 data (42,834 schools) | Done |
| Explainable risk index for 28,878 government schools, with robustness test | Done |
| School typology (K-Means) and unusual-record detection (Isolation Forest) | Done |
| Yearly pipeline with year-on-year checks | Done, **tested on simulated years** (see below) |
| Interactive app (Streamlit): 7 pages plus an AI assistant | Done |
| "Ask AI": plain-English questions answered by checked, visible data queries | Done (needs a free Gemini key) |
| Write-up notebook | [`notebooks/analysis.ipynb`](notebooks/analysis.ipynb) |

> **About the later years.** School-level open data stops at 2017-18, so 2018-19 and 2019-20 in this repository are **simulated** from the real records, school by school (`src/simulate/make_years.py`). They show how yearly updates, trends and year-on-year checks work. They do not describe what actually happened in Telangana. The app labels every simulated year clearly. When real yearly data is available, it goes into the same folders and the simulator is simply not used.

## Key results

**From the real 2017-18 data (government schools):**
- **Teachers are posted unevenly, not too few.** 89% of government schools meet the pupil-teacher norm, yet **3,992 have a single teacher** and 3,153 are short by **8,628 teachers** in total.
- **The gap is concentrated.** 36% of schools in Kumuram Bheem Asifabad and 28% in Adilabad have one teacher, against 11% statewide. An ST child is about 3.4 times as likely as other children to be in a single-teacher school.
- **1,488 schools** have girls enrolled but no working girls' washroom (40,587 girls). Only 41% of government schools have a ramp and 37% a pucca boundary wall.
- **5,781 government schools** have 20 or fewer students.

**From the models and the pipeline:**
- **The risk ranking is robust.** With every weight randomly changed by up to ±50%, the rank correlation with the default ranking stays at 0.98 and 84% of high-risk schools stay high-risk.
- **The checks catch planted errors.** About 1% of simulated records got a known error, without the pipeline seeing the answer key. **98% were caught, and 38% were caught *only* by comparing with last year**, such as a changed founding year, a government school recorded as private, or last year's enrolment copied unchanged. Full table: [`reports/pipeline_check.md`](reports/pipeline_check.md).
- The unusual-record model and the rule checks mostly catch **different** problems (51% overlap against a 43% base rate), so both are kept.

## How it works

### Pipeline (`src/`)
| Step | What it does |
|---|---|
| `pipeline/profile.py` | Profiles the raw files and writes [`reports/data_quality_report.md`](reports/data_quality_report.md) |
| `pipeline/clean.py` | Joins the 11 files on the UDISE code, decodes them with the official form's code lists, and maps the 31 old districts to today's 33. **Contradictory values are never silently fixed:** they become missing and are flagged. |
| `pipeline/yoy.py` | Compares each school with its record from the year before: sudden jumps, changed founding year, management switch, copied records, schools that disappeared or appeared |
| `features/build.py` | Around 20 plain indicators per school, tied to norms where they exist (RTE pupil-teacher limits, the RTE list of basic facilities), plus a district summary |
| `models/risk.py` | Risk index: 8 components, each a percentile rank, with adjustable weights. Every score breaks down into points per factor. Later years are scored against the 2017-18 yardstick, so improvement shows up as fewer high-risk schools. |
| `models/typology.py`, `models/anomaly.py` | K-Means school types (k chosen by silhouette); Isolation Forest review queue |
| `features/panel.py` | Combines all years into trend tables |
| `pipeline/run_all.py` | Runs everything, year by year, in order |
| `simulate/` | Generates the simulated years and measures how many planted errors were caught |

### App (`app/`)
- **Overview:** statewide numbers, risk map, where high-risk schools are, what drives risk, facility coverage
- **Key findings:** the main results in plain language, recalculated for whichever year is selected, with the change since the year before
- **Trends:** compare the state and any districts on 12 measures over the years; district-wise performance comparison
- **District reports:** map and ranking on any indicator; mandal tables
- **School search:** any school by name or UDISE code; pop-up profile with facilities, risk breakdown, data checks and its history over the years
- **At-risk schools:** change the weights and the ranking updates live; downloadable list
- **Data verification:** definite errors and records that need a look, what found them, schools that disappeared or appeared, and a downloadable list for mandal officers
- **Ask AI** (button on every page): see below

A year selector in the sidebar switches every page between years. Colours carry meaning throughout: coral means worse, green means better.

### Ask AI (`src/assistant/ask.py`)
Officials can ask in plain English, for example *"Which mandals in Kumuram Bheem Asifabad have the most high-risk schools?"*
1. Google Gemini receives the question and a **description of the tables, never the data**, and writes a few lines of pandas code.
2. The code is **checked before it runs**: no imports, no file or network access, no hidden attributes, and no functions that can run arbitrary code. Anything else is refused.
3. The code runs on the real tables. If it fails, the error goes back to the model once.
4. The model writes a short answer using **only the numbers the query returned**. The code is shown under every answer.

If Google's servers are busy, the assistant retries and then falls back to lighter models.

## Run it

```bash
pip install -r requirements.txt
python -m src.pipeline.run_all --simulate    # clean, check and score every year (about 1-2 minutes)
streamlit run app/Home.py                    # open the app
pytest                                       # 37 tests: cleaning, features, models, yearly checks, assistant, every app page
```

The app also builds any missing data on its first run.

**To turn on Ask AI:** get a free key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey), then create `.streamlit/secrets.toml` containing:
```toml
GEMINI_API_KEY = "your-key"
```
This file is git-ignored, so the key is never pushed.

**To load a real year:** put that year's 11 UDISE files in `data/uploads/<year>/` (for example `data/uploads/2018-19/`) and run `python -m src.pipeline.run_all`.

## Repository layout
```
data/raw/            real 2017-18 files, never edited
data/uploads/<year>/ later years' uploads (simulated here; git-ignored, rebuilt by --simulate)
data/processed/      pipeline outputs (git-ignored, rebuilt by the pipeline)
src/pipeline/        profiling, cleaning, year-on-year checks, run_all
src/features/        school and district indicators, trend tables
src/models/          risk index, typology, anomaly detection
src/simulate/        simulated years and the detection check
src/assistant/       Ask AI: question -> checked query -> answer
app/                 Streamlit app (Home.py, views/, assistant_ui.py, theme.py)
notebooks/           analysis write-up
reports/             generated reports
tests/               automated tests
```

## Limitations
- **One real year.** Trends, year-on-year checks and detection rates are demonstrated on simulated years. Real errors are messier than planted ones, so real detection rates would be lower.
- **Self-reported data.** Checks catch contradictions and implausible values, but not a wrong value that looks plausible and is consistent.
- **The risk index is a policy choice.** The components follow RTE norms, but the weights are a judgement, which is why they can be changed in the app and were tested for robustness.
- **The school types overlap** (silhouette score about 0.27), so they describe schools rather than sort them into natural classes.
- **Coverage.** Junior colleges are largely outside DISE, so movement after Class 10 is under-counted.

## Data source
Telangana DISE 2017-18 school-level data, published by [OpenCity.in](https://data.opencity.in/dataset/telangana-and-hyderabad-dise-data-2017-18) (public domain), originally from the Ministry of Education's DISE. District boundaries are simplified from [gpavanb1/telangana-visualisation](https://github.com/gpavanb1/telangana-visualisation).
