# GarageLens Demo Workflow

This demo is local-first. It uses local Postgres with pgvector, LM Studio embeddings,
and LM Studio/Gemma for answer generation. It does not use paid APIs or hosted services.

## Prerequisites

Start the local database and LM Studio server before running the demo.

```bash
make db-check
make llm-check
make embedding-check
```

Expected readiness output:

```text
Postgres: reachable
pgvector extension: enabled in the configured database
status: reachable (HTTP 200)
returned_dimension: 768
status: ready
```

Embed the full 2021 Ford Bronco Sport demo vehicle if it has not already been embedded:

```bash
make embed-demo-vehicle
```

Expected output after the demo vehicle is covered:

```text
Demo vehicle embedding: 2021 FORD BRONCO SPORT
Document embedding summary
failed_count: 0
```

## Single Command Demo

Run the full Bronco Sport flow:

```bash
make demo
```

The command runs:

- database readiness check
- embedding coverage report
- balanced retrieval for `engine stalling and loss of power`
- balanced Gemma answer
- retrieval source-coverage eval pack
- answer eval checks

Expected output shape:

```text
GarageLens Bronco Sport demo workflow
status: pass

== DB check ==
Postgres: reachable
pgvector extension: enabled in the configured database

== Embedding coverage ==
coverage by make/model/year:
- 2021 FORD BRONCO SPORT: 1512/1512
coverage by make/model/year/source_type:
- 2021 FORD BRONCO SPORT / complaint: 1011/1011
- 2021 FORD BRONCO SPORT / manufacturer_communication: 445/445
- 2021 FORD BRONCO SPORT / recall: 56/56

== Balanced retrieval ==
evidence_mix:
- complaint: 3 retrieved (budget 3)
- recall: 3 retrieved (budget 3)
- manufacturer_communication: 3 retrieved (budget 3)

== Balanced answer ==
citation_audit_ok: true

== Retrieval eval ==
cases: 13
passed: 13
failed: 0

== Answer eval ==
checks: 5
passed: 5
failed: 0
```

## Individual Validation Commands

Run the retrieval eval pack:

```bash
make eval-retrieval
```

Expected result:

```text
Retrieval source coverage eval
cases: 13
passed: 13
failed: 0
```

Run the answer eval:

```bash
make eval-answer
```

Expected result:

```text
Answer eval
checks: 5
passed: 5
failed: 0
check_results:
- citation_audit: pass
- evidence_mix: pass
- unsupported_claim_prevention: pass
- source_separation: pass
- limitations: pass
```

Run the balanced answer directly:

```bash
make balanced-answer
```

Expected answer gate:

```text
evidence_mix:
- complaint: 3 retrieved (budget 3)
- recall: 3 retrieved (budget 3)
- manufacturer_communication: 3 retrieved (budget 3)
citation_audit_ok: true
```

## Key RAG Lesson

The local dataset has many more complaints than recalls. A normal nearest-neighbor pool
can bury smaller official source families even when they are important. In the current
comparison eval, source-aware retrieval returns the intended mix:

```text
retrieved: complaint=3, recall=3, manufacturer_communication=3
```

The normal retrieval comparison for the same question returned:

```text
normal_retrieved: complaint=5, recall=0, manufacturer_communication=4
```

That is the practical reason GarageLens reserves retrieval budget for complaints,
official recalls, and manufacturer communications before asking Gemma to write an
answer.

## Portfolio UI Screenshots

The local React/Vite UI is documented with desktop and mobile captures:

![GarageLens desktop UI](screenshots/garagelens-ui-desktop.png)

![GarageLens mobile UI](screenshots/garagelens-ui-mobile.png)
