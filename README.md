# TS Edu-Analytics

A school-level analytics platform for Telangana, built on real government data (DISE 2017-18, 42,834 schools).

> Work in progress. Sections are filled in as each stage is built.

## Quick start
```bash
pip install -r requirements.txt
python src/pipeline/profile.py          # data-quality report  -> reports/
python -m src.pipeline.clean            # clean school table    -> data/processed/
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
3. **Features**: pupil-teacher ratio, infrastructure index, equity measures *(Day 3)*
4. **Models**: school typology clusters + anomaly detection + transparent risk index *(Day 4)*
5. **App**: Streamlit dashboard *(Day 5)*
6. **Assistant**: natural-language questions answered by real pandas queries *(Day 6)*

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
