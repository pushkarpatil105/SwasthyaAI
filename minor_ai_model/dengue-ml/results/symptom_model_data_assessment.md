# Symptom-only experimental-model data assessment

Source: `data/raw/archive_2/dataset.csv` (1,000 rows, 0 exact duplicates, target `Outcome`).

## Leakage and exclusion decision

- `IgG` exactly equals `Outcome` in every row: direct target leakage.
- `NS1` has absolute correlation 0.972 with `Outcome`.
- `Body_Temperature` has completely separated class ranges: Outcome 0 is 36.0-37.6 and Outcome 1 is 38.1-40.6.
- `Fever_Duration` is also near-separated: values 0-2 occur only in Outcome 0 and values 4-7 occur only in Outcome 1; value 3 occurs in both. It is excluded.
- `IgM`, blood counts, NS1, IgG, and body temperature are not questionnaire symptoms and are excluded.
- `Joint_Pain` is excluded: it contains `Moderate`, `Severe`, and 491 missing values. The dataset does not document that a missing value means no joint pain, so yes/no questionnaire answers cannot be mapped safely.

## Selected schema

Only `Headache`, `Retro_Orbital_Pain`, `Myalgia`, and `Rash` are used. Each is an actual binary 0/1 column with no missing values, and the questionnaire maps only explicit reported/denied answers to 1/0. Unknown answers prevent a model prediction.

## Target-pattern evidence

### Headache

```text
Outcome     0    1
Headache          
0         338  109
1         129  424
```

### Retro_Orbital_Pain

```text
Outcome               0    1
Retro_Orbital_Pain          
0                   444  164
1                    23  369
```

### Myalgia

```text
Outcome    0    1
Myalgia          
0        394  149
1         73  384
```

### Rash

```text
Outcome    0    1
Rash             
0        434  186
1         33  347
```

## Conclusion

A pipeline is saved only as an educational experimental demonstration. The target provenance is undocumented and the excluded-field patterns strongly suggest artificial data generation or leakage. The measured held-out score must not be treated as meaningful clinical performance.