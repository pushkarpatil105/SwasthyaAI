# Dataset audit

This report is generated from each CSV under `data/raw/`. No source file is modified.

## data\raw\archive_2\dataset.csv

- Shape: 1000 rows × 19 columns
- Target candidate: `Outcome`
- Duplicate rows: 0
- Missing values: `{"Gender": 0, "Age": 0, "NS1": 0, "IgG": 0, "IgM": 0, "Area": 0, "AreaType": 0, "HouseType": 0, "District": 0, "Fever_Duration": 0, "Body_Temperature": 0, "Platelet_Count": 0, "WBC_Count": 0, "Joint_Pain": 491, "Headache": 0, "Retro_Orbital_Pain": 0, "Myalgia": 0, "Rash": 0, "Outcome": 0}`
- Target distribution: `{"1": 533, "0": 467}`

### Columns and dtypes

| Column | dtype |
| --- | --- |
| Gender | str |
| Age | int64 |
| NS1 | int64 |
| IgG | int64 |
| IgM | int64 |
| Area | str |
| AreaType | str |
| HouseType | str |
| District | str |
| Fever_Duration | int64 |
| Body_Temperature | float64 |
| Platelet_Count | int64 |
| WBC_Count | int64 |
| Joint_Pain | str |
| Headache | int64 |
| Retro_Orbital_Pain | int64 |
| Myalgia | int64 |
| Rash | int64 |
| Outcome | int64 |

### Numerical feature ranges

- `Age`: overall 8–65; by target: 0: 8–65; 1: 8–65.
- `NS1`: overall 0–1; by target: 0: 0–0; 1: 0–1.
- `IgG`: overall 0–1; by target: 0: 0–0; 1: 1–1.
- `IgM`: overall 0–1; by target: 0: 0–1; 1: 0–1.
- `Fever_Duration`: overall 0–7; by target: 0: 0–3; 1: 3–7.
- `Body_Temperature`: overall 36.0–40.6; by target: 0: 36.0–37.6; 1: 38.1–40.6.
- `Platelet_Count`: overall 26885–362426; by target: 0: 117931–362426; 1: 26885–119280.
- `WBC_Count`: overall 1740–10229; by target: 0: 3256–10229; 1: 1740–4070.
- `Headache`: overall 0–1; by target: 0: 0–1; 1: 0–1.
- `Retro_Orbital_Pain`: overall 0–1; by target: 0: 0–1; 1: 0–1.
- `Myalgia`: overall 0–1; by target: 0: 0–1; 1: 0–1.
- `Rash`: overall 0–1; by target: 0: 0–1; 1: 0–1.

### Categorical feature values

- `Gender` (2 unique including missing): `['Female', 'Male']`
- `Area` (36 unique including missing): `['Mirpur', 'Chawkbazar', 'Paltan', 'Motijheel', 'Gendaria', 'Dhanmondi', 'New Market', 'Sher-e-Bangla Nagar', 'Kafrul', 'Pallabi', 'Mohammadpur', 'Shahbagh', 'Shyampur', 'Kalabagan', 'Bosila', 'Jatrabari', 'Adabor', 'Kamrangirchar', 'Biman Bandar', 'Ramna', 'Badda', 'Bangshal', 'Sabujbagh', 'Hazaribagh', 'Sutrapur', 'Lalbagh', 'Demra', 'Banasree', 'Cantonment', 'Keraniganj']`
- `AreaType` (2 unique including missing): `['Undeveloped', 'Developed']`
- `HouseType` (3 unique including missing): `['Building', 'Other', 'Tinshed']`
- `District` (1 unique including missing): `['Dhaka']`
- `Joint_Pain` (3 unique including missing): `['Severe', None, 'Moderate']`

### Leakage / artificial-pattern checks

- NS1: absolute Pearson correlation with encoded target is 0.972.
- IgG: absolute Pearson correlation with encoded target is 1.000.
- IgG: class ranges do not overlap (0 0–0, 1 1–1).
- IgG: every observed value maps to one target class (an exact categorical proxy).
- IgG: binary values exactly match the target (possibly reversed): direct target leakage.
- Body_Temperature: absolute Pearson correlation with encoded target is 0.960.
- Body_Temperature: class ranges do not overlap (0 36.0–37.6, 1 38.1–40.6).
- Platelet_Count: absolute Pearson correlation with encoded target is 0.947.
- WBC_Count: absolute Pearson correlation with encoded target is 0.913.

## data\raw\hematological_dataset\Dengue Fever Hematological Dataset Clinical Insights for Improved Diagnosis and Patient Management\Dengue Fever Hematological Dataset.csv

- Shape: 1523 rows × 19 columns
- Target candidate: `Result`
- Duplicate rows: 12
- Missing values: `{"Gender": 0, "Age": 0, "Hemoglobin(g/dl)": 0, "Neutrophils(%)": 0, "Lymphocytes(%)": 0, "Monocytes(%)": 0, "Eosinophils(%)": 0, "RBC": 0, "HCT(%)": 0, "MCV(fl)": 0, "MCH(pg)": 0, "MCHC(g/dl)": 0, "RDW-CV(%)": 0, "Total Platelet Count(/cumm)": 0, "MPV(fl)": 0, "PDW(%)": 0, "PCT(%)": 0, "Total WBC count(/cumm)": 0, "Result": 0}`
- Target distribution: `{"positive": 1042, "negative": 481}`

### Columns and dtypes

| Column | dtype |
| --- | --- |
| Gender | str |
| Age | int64 |
| Hemoglobin(g/dl) | float64 |
| Neutrophils(%) | int64 |
| Lymphocytes(%) | int64 |
| Monocytes(%) | int64 |
| Eosinophils(%) | int64 |
| RBC | int64 |
| HCT(%) | float64 |
| MCV(fl) | float64 |
| MCH(pg) | float64 |
| MCHC(g/dl) | float64 |
| RDW-CV(%) | float64 |
| Total Platelet Count(/cumm) | int64 |
| MPV(fl) | float64 |
| PDW(%) | float64 |
| PCT(%) | float64 |
| Total WBC count(/cumm) | int64 |
| Result | str |

### Numerical feature ranges

- `Age`: overall 5–78; by target: positive: 11–76; negative: 5–78.
- `Hemoglobin(g/dl)`: overall 10.4–17.5; by target: positive: 11.202–17.5; negative: 10.4–17.4.
- `Neutrophils(%)`: overall 29–60; by target: positive: 29–60; negative: 29–60.
- `Lymphocytes(%)`: overall 29–56; by target: positive: 29–54; negative: 29–56.
- `Monocytes(%)`: overall 2–9; by target: positive: 2–9; negative: 2–9.
- `Eosinophils(%)`: overall 1–9; by target: positive: 1–9; negative: 2–7.
- `RBC`: overall 4–7; by target: positive: 4–7; negative: 4–7.
- `HCT(%)`: overall 36.3–51.98; by target: positive: 38.0–51.98; negative: 36.3–51.94.
- `MCV(fl)`: overall 80.0–100.0; by target: positive: 80.0–100.0; negative: 80.0–100.0.
- `MCH(pg)`: overall 22.9–34.0; by target: positive: 26.0–34.0; negative: 22.9–34.0.
- `MCHC(g/dl)`: overall 27.08–35.0; by target: positive: 28.09–35.0; negative: 27.08–35.0.
- `RDW-CV(%)`: overall 11.0–21.33; by target: positive: 11.0–21.33; negative: 11.0–16.84.
- `Total Platelet Count(/cumm)`: overall 56000–299803; by target: positive: 56000–299803; negative: 70000–299471.
- `MPV(fl)`: overall 7.5–11.235; by target: positive: 8.0–11.0; negative: 7.5–11.235.
- `PDW(%)`: overall 8.4–17.99; by target: positive: 12.04–17.99; negative: 8.4–17.98.
- `PCT(%)`: overall 2e-05–234.0; by target: positive: 0.001–0.604; negative: 2e-05–234.0.
- `Total WBC count(/cumm)`: overall 3500–14900; by target: positive: 3500–8000; negative: 3500–14900.

### Categorical feature values

- `Gender` (2 unique including missing): `['Male', 'Female']`

### Leakage / artificial-pattern checks

- No rule-based high-risk pattern was found. This is not proof that the data are clinically valid.
