# EU Power Fundamentals – Streamlit Demo

This demo downloads **public Open Power System Data (OPSD)** at runtime and visualizes:
- Load / Wind / Solar actuals (where available)
- Day-ahead price (if available for the chosen country)
- A simple z-score strategy on day-ahead price (educational)

## Quickstart
```bash
# (1) Create & activate a virtual environment (optional but recommended)
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# (2) Install deps
pip install -r requirements.txt

# (3) Run Streamlit
streamlit run streamlit_app.py
```

Use the sidebar to switch countries (DE/FR/GB/NL/BE/ES/IT/PL/SE/NO/DK) and adjust lookback and strategy params.
If a series isn't available for an area in the OPSD dataset, try another country.