# Customer Churn Analysis with Machine Learning & Power BI

## 📌 Project Overview
Customer churn refers to customers who stop using a company’s services.
This project builds an end-to-end churn analysis pipeline that:
- Cleans and prepares real-world customer data
- Trains and evaluates churn prediction models
- Optimises the model for business objectives
- Delivers actionable insights through a Power BI dashboard

The focus is on **early identification of at-risk customers** to support
targeted retention strategies.

---

## 📊 Dataset
- Source: Telco-style customer churn dataset
- Records: ~7,000 customers
- Target variable: `Churn` (Yes / No)

---

## 🧹 Phase 1 & 2: Data Cleaning and Preparation
Notebook: `01_data_cleaning.ipynb`

Key steps:
- Data quality checks and missing value handling
- Feature engineering (tenure groups, pricing buckets)
- Churn-rate analysis to assess feature relevance
- Cardinality checks for categorical variables
- One-hot encoding for modeling
- Separation of modeling data and BI-ready data

Exports:
- `final_churn_dataset.csv` (model-ready)
- `final_churn_dataset_powerbi.csv` (includes customerID for reporting)

---

## 🤖 Phase 3: Churn Modeling
Notebook: `02_churn_model.ipynb`

Models evaluated:
- Logistic Regression (balanced)
- Random Forest

### Model Selection
Logistic Regression was selected as the final model because:
- It achieved higher churn recall and similar ROC-AUC
- It was easier to calibrate using decision thresholds
- It offers better interpretability
- Following **Occam’s Razor**, the simpler model was preferred when performance was comparable

### Final Model Configuration
- Model: Logistic Regression
- Class weighting: Balanced
- Regularisation: C = 0.05
- Decision threshold: 0.45 (recall–precision trade-off)

### Final Performance (Test Set)
- Recall (Churn = Yes): ~85%
- Precision (Churn = Yes): ~49%
- ROC-AUC: ~0.84

---

## 📈 Power BI Dashboard
File: `powerbi/churn_dashboard.pbix`

The dashboard consists of three pages:

### 1. Executive Overview
- Overall churn risk
- Predicted at-risk customers
- Key service and contract drivers

### 2. Churn Drivers
- Contract type
- Internet service
- Tech support
- Payment method
- Customer tenure and pricing segments

### 3. At-Risk Customers
- Customer-level churn probabilities
- Risk bands (Low / Medium / High)
- Drill-through for targeted retention actions

---

## 🚀 Key Outcomes
- Built a recall-optimised churn prediction model
- Converted machine learning output into business-ready insights
- Delivered a dashboard suitable for decision-makers and operations teams

---

## 🛠️ Tech Stack
- Python (pandas, numpy, scikit-learn)
- Jupyter Notebook
- Power BI
- Git & GitHub

---

## How to Run

To view the existing dashboard, download [churn_dashboard.pbix](powerbi/churn_dashboard.pbix) and open it in Power BI Desktop. Python is only needed to rerun the analysis.

### Run the notebooks

With Python 3 and Git installed, start in a terminal:

```bash
git clone https://github.com/NK05/churn-analysis-powerbi.git
cd churn-analysis-powerbi
python -m venv .venv
```

Activate the environment with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` on macOS or Linux. If your system uses `python3`, use that command to create the environment.

From the repository root, run:

```bash
python -m pip install -r requirements.txt
cd notebooks
jupyter notebook
```

Run all cells in each notebook in order. The notebooks use paths relative to `notebooks/` and overwrite the generated CSVs in `data/processed/`.

1. [01_data_cleaning.ipynb](notebooks/01_data_cleaning.ipynb) reads the included raw data and writes separate datasets for modelling and reporting.
2. [02_churn_model.ipynb](notebooks/02_churn_model.ipynb) trains the models and writes `churn_with_risk_scores.csv`.

To use newly generated data in Power BI Desktop, check the report’s data source paths before refreshing.

## Author
Nakai Mashamba
