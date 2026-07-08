# Data Sources

GarageLens should use official public NHTSA data as its primary source material. Public
HTTP access is acceptable for downloading these files or querying documented public NHTSA
endpoints.

## 1. Complaints

Owner complaints contain messy, user-written narratives about vehicle problems. They are
useful for semantic retrieval because people describe symptoms in varied language:
transmission shudder, electrical failure, battery drain, engine stall, warning lights, and
similar issue patterns.

Planned download files:

- `COMPLAINTS_RECEIVED_2020-2024.zip`
- `COMPLAINTS_RECEIVED_2025-2026.zip`
- `CMPL.txt`

Public API pattern:

```text
https://api.nhtsa.gov/complaints/complaintsByVehicle?make={MAKE}&model={MODEL}&modelYear={MODEL_YR}
```

Expected RAG value:

- Owner narrative retrieval
- Common issue clustering
- Symptom-to-component matching
- Comparison across similar vehicles

## 2. Recalls

Recalls are official safety recall records. They should be treated as high-confidence
evidence and separated clearly from owner complaints.

Planned download files:

- `FLAT_RCL_POST_2010.zip`
- `RCL.txt`

Public API pattern:

```text
https://api.nhtsa.gov/recalls/recallsByVehicle?make={MAKE}&model={MODEL}&modelYear={MODEL_YR}
```

Expected RAG value:

- Official campaign evidence
- Recall consequence and remedy grounding
- High-confidence citations
- Safety-critical answer sections

## 3. Manufacturer Communications / TSBs

Manufacturer communications are service-bulletin-like records that can describe known
conditions, service procedures, or customer satisfaction topics. They are not the same as
recalls and should be labeled separately in answers.

Planned download files:

- `MFR_COMMS_RECEIVED_2020-2024.zip`
- `MFR_COMMS_RECEIVED_2025-2026.zip`
- `TSBS_RECEIVED_2020-2024.zip`
- `TSBS_RECEIVED_2025-2026.zip`
- `TSBS.txt`

Expected RAG value:

- Service communication evidence
- Component-specific context
- Known-condition phrasing
- Issue pattern support when no recall exists

## Source Handling Principles

- Keep raw downloaded files immutable under `data/raw/`.
- Store checksums and source metadata for every downloaded file.
- Keep complaints, recalls, and manufacturer communications as separate evidence types.
- Preserve source IDs so every generated answer can cite back to specific records.
- Record date fields and vehicle metadata in structured columns for filtered retrieval.
- Avoid presenting owner complaints as official defect findings.

## Step 3: Normalize and Load a Local Subset

The Step 3 pipeline streams raw ZIP members and writes normalized artifacts before loading
Postgres. This keeps parsing behavior inspectable and avoids loading all raw records by
default.

Default allowlist:

```text
2021 FORD BRONCO SPORT
2017 FORD FOCUS
2021 TESLA MODEL Y
2018 BMW X3
2018 AUDI Q5
2022 TOYOTA RAV4
2020 HONDA CR-V
2019 JEEP WRANGLER
2020 HYUNDAI PALISADE
2020 CHEVROLET SILVERADO
```

Commands:

```bash
make normalize-data
make load-subset
make db-counts
```

Options:

```bash
PYTHONPATH=src python3 -m garagelens.cli normalize-data --limit-per-source 10000
PYTHONPATH=src python3 -m garagelens.cli normalize-data --make FORD --model "BRONCO SPORT" --model-year 2021
PYTHONPATH=src python3 -m garagelens.cli normalize-data --full
```

Normalized fields:

- complaints: ODI number, manufacturer, vehicle, component, crash/fire/injury/death,
  received date, summary, and raw record JSON
- recalls: record ID, campaign number, vehicle, component, manufacturer, summary,
  consequence, remedy, notes, report received date, and raw record JSON
- manufacturer communications: NHTSA ID, document ID, vehicle, component,
  communication type, date added, summary, and raw record JSON

Known source issues:

- recalls have variable column counts in the current post-2010 flat file
- manufacturer communication CSV and TSV files can overlap
- TSV communication rows repeat across product and component combinations
- CSV communication rows can list multiple model years in one field
- model-name normalization and cross-source deduplication are future work
- embeddings are intentionally not implemented in Step 3
