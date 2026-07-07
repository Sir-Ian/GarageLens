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
