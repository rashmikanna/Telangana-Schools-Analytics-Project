# TS Edu-Analytics

A school-level analytics platform for Telangana, built on real government data (DISE 2017-18, 42,834 schools).

> Work in progress. Sections are filled in as each stage is built.

## Quick start
```bash
pip install -r requirements.txt
python src/pipeline/profile.py          # data-quality report  -> reports/
python -m src.pipeline.clean            # clean school table    -> data/processed/
python -m src.features.build            # indicators + district summary
pytest                                   # validation tests
```

## Pipeline
1. **Profile** the raw files: writes `reports/data_quality_report.md` (21 issue types found)
2. **Clean & merge** (`src/pipeline/clean.py`): 11 files become one table of 42,834 schools x 83 readable columns.
   - Joins on the 11-digit UDISE school code; decodes management, category, medium, etc. using the official 2017-18 DCF codebook
   - Maps 2017-18's 31 districts to today's 33 at mandal level (Mulugu, Narayanpet, Hanumakonda/Warangal)
   - Never silently drops or "fixes" data: contradictory values become missing, and every problem is recorded in
     `flags_<year>.csv` (12 flag types, 19,044 schools flagged). This flag list drives the app's data-verification queue.
   - Year is a parameter (`--year`), so a newer UDISE export with the same schema can be loaded the same way.
3. **Features** (`src/features/build.py`): about 20 explainable indicators per school, plus a 33-district summary.
   - Teacher shortfall against the RTE/RMSA pupil-teacher norms (30:1 primary, 35:1 upper primary, 30:1 secondary)
   - Infrastructure score = share of the 8 basic facilities in the RTE Schedule that a school has
   - Equity: share of girls, SC, ST and children with special needs; girls enrolled with no functional girls' toilet

   **First findings (government schools, 2017-18):**
   - 89% of government schools are *within* the pupil-teacher norm, yet 3,992 have a single teacher and
     3,153 are short of teachers by norm (8,628 teachers in total). The problem is how teachers are **distributed**, not how many there are.
   - Single-teacher schools are concentrated in the tribal districts: 36% of schools in Kumuram Bheem Asifabad and
     28% in Adilabad, against about 11% statewide.
   - 5,781 government schools have 20 or fewer students.
   - Ramps (41%) and pucca boundary walls (38%) are the least common facilities; drinking water (98.5%) is almost universal.
4. **Models**: school typology clusters + anomaly detection + transparent risk index *(in progress)*
5. **App**: Streamlit dashboard *(in progress)*
6. **Assistant**: natural-language questions answered by real pandas queries *(in progress)*

## Repository layout
```
data/raw/          original CSVs, never edited
data/processed/    pipeline outputs (git-ignored, rebuilt by scripts)
src/pipeline/      loading, codebook, profiling, cleaning
src/features/      derived school & district indicators
src/models/        clustering, anomaly detection, risk index
src/assistant/     natural-language query layer
app/               Streamlit app (app/Home.py + app/pages/)
notebooks/         analysis write-up
reports/           generated reports
tests/             data validation tests
```

## Data source
OpenCity.in, Telangana and Hyderabad DISE Data 2017-18 (public domain), originally from the Ministry of Education's DISE.
