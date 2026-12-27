# Zippto | Night Owl Analytics

## Business Problem

Zippto launched midnight-to-4 AM grocery delivery
across four cities and randomly waived delivery fees
for half of its assigned customers.

This project evaluates whether night delivery is
financially sustainable and whether free delivery
creates additional customer demand.

## Key Findings

- 316,981 cleaned delivered orders.
- 29,343 night orders since launch.
- Night contribution margin: -₹21.52 per order.
- Day contribution margin: ₹97.17 per order.
- Total night contribution loss: ₹6.32 lakh.
- Night customer repeat rate: 85.72%.
- Free delivery increased night frequency by 14.85%.
- The frequency lift declined to almost zero by week 8.
- No statistically significant daytime spillover.

## Business Recommendation

Discontinue the blanket free-delivery policy and
run a targeted profitability pilot, prioritizing
Bengaluru and Mumbai.

## Technology Stack

- Python and Pandas: Data cleaning
- DuckDB: SQL analytics
- SciPy and Statsmodels: Experiment analysis
- Plotly: Data visualization
- Streamlit: Interactive dashboard
- Git and GitHub: Version control

## Deliverables

- [Business Report](reports/Zippto_Night_Owl_Report.pdf)
- [CFO Memo](reports/Zippto_CFO_Memo.pdf)
- [Business Questions SQL](sql/business_questions.sql)

## Methodology

- Data quality assessment
- Timestamp normalization to IST
- Semantic deduplication
- Contribution margin modelling
- Randomized experiment evaluation
- Confidence intervals and significance testing
- Demand forecasting
- Interactive business dashboard

## Reproduce the Project

Download the original challenge dataset and
extract it into data/raw/.

Install dependencies:

    python -m pip install -r requirements.txt

Execute the notebooks in numerical order.

Run the dashboard:

    python -m streamlit run dashboard/app.py

## Live Dashboard

[Launch the Interactive Streamlit Dashboard](https://zippto-night-owl-view.streamlit.app/)

The dashboard provides:

- Demand and operational performance
- City-level unit economics
- Store-level profitability drill-down
- Experiment performance
- Four-week night demand forecast
- Interactive city, hour band, week and experiment filters