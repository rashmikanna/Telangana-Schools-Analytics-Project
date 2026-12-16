# TS Edu-Analytics

TS Edu-Analytics is a proposed website that helps Telangana's school education officials see which schools need attention and assistance first, whether that means more teachers, basic facilities, etc. It is meant to be run with the government and kept open to the public to promote better quality of education, accountability, and transparency.

Live app: [ts-edu-analytics.streamlit.app](https://ts-edu-analytics.streamlit.app/)

## Problem

Every school in Telangana is required to report its students, teachers and facilities statistics to the government once a year. In practice, however, the data is spread across many files, scattered, contains a lot of errors, and is rarely used to check whether last year's problems were fixed.

## Proposed System

Each year, schools submit their data through UDISE+, the national school census. The website takes each year's data, cleans it, checks every record against the same school's record from the year before, and scores government schools on how at risk they are. Officials can then see where to act first, and the public can see the same numbers.

The data used here is the DISE 2017-18 school census for all 42,834 schools in Telangana, published by [OpenCity.in](https://data.opencity.in/dataset/telangana-and-hyderabad-dise-data-2017-18). This is the most recent year released school by school and has not been published since. Because of this, 2018-19 and 2019-20 in the app are simulated from the 2017-18 records to show how yearly updates would work. For the system to run as intended, the government would need to release school-level data every year.

## Features

- School Risk Index: a 0-100 score for every government school, based on teacher shortages, facilities, crowding and exam results, showing which factors raise each school's score
- Statewide overview with a district risk map
- Key findings in plain language for each year
- Trends across years for the state and each district
- District reports with mandal-level tables
- School search with a profile for every school
- At-risk school list ranked by the risk index, with adjustable weights
- School types: K-Means clustering groups government schools with similar size, staffing and facilities, so similar schools can be compared
- Data verification list for officers to correct errors, including unusual records flagged by an Isolation Forest machine-learning model
- Ask AI: questions in plain English, answered from the data with the calculation shown to simplify understanding and aid decision making

## Run it locally

```bash
pip install -r requirements.txt
python -m src.pipeline.run_all --simulate
streamlit run app/Home.py
```

To use Ask AI, add a free Gemini API key to `.streamlit/secrets.toml`:

```toml
GEMINI_API_KEY = "your-key"
```

A full write-up of the analysis is in [`notebooks/analysis.ipynb`](notebooks/analysis.ipynb).

## Screenshots

![Overview](docs/screenshots/overview.jpg)

![Trends](docs/screenshots/trends.jpg)

![At-risk schools](docs/screenshots/at_risk.jpg)

![School profile](docs/screenshots/school_profile.jpg)

![Data verification](docs/screenshots/data_verification.jpg)

![Ask AI](docs/screenshots/ask_ai.jpg)
