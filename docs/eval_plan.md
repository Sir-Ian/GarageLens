# Evaluation Plan

GarageLens evaluation should cover retrieval quality, grounding, and answer usefulness.
The goal is to make behavior observable and repeatable before adding a user interface.

## Eval Case Shape

Each eval case should include:

- User question
- Target vehicle or comparison vehicles
- Expected evidence types
- Important concepts or components
- Notes about what a good answer should mention
- Optional known relevant source IDs after data is ingested

## Seed Eval Themes

- Used-car risk summary for a specific model year
- Component-specific complaint retrieval
- Recall lookup for a model year
- Comparison between two vehicles
- Questions where evidence should be separated by source type
- Questions where no official recall exists but complaints or communications do

## Retrieval Metrics

Start with metrics that are easy to inspect locally:

- Recall hit rate for recall-focused questions
- Presence of expected source type in top-k
- Component match rate
- Vehicle metadata match rate
- Manual relevance labels for top-k results

## Answer Metrics

Answer evaluation should focus on:

- Citation coverage
- Faithfulness to retrieved context
- Clear distinction between complaints, recalls, and manufacturer communications
- Refusal to overstate weak evidence
- Practical usefulness for a vehicle shopper or researcher

## Run Logging

Persist eval settings and outputs so retrieval changes can be compared over time. The
planned `eval_runs` and `eval_results` tables should capture code version, model settings,
retrieval settings, metrics, and reviewer notes.
