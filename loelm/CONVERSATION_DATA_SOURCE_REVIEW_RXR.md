# Conversation/instruction-data lead: Room-Across-Room (RxR)

**Status: discovery only; not approved or acquired.**

## What the source appears to contain

- Repository: <https://github.com/google-research-datasets/RxR>
- Inspected revision: `d22df5940a0486a42b703cd445937210ce21e9f5` (`main` at time of inspection).
- GitHub repository metadata reports CC BY 4.0; the repository README describes a multilingual vision-and-language navigation dataset with guide annotations, including English (`en-IN`, `en-US`) instructions. The guide annotations include instruction text, annotator IDs, and navigation/path identifiers.
- The guide instructions are human-authored directions grounded in indoor scenes, not general conversation or broad English. They could at most be a small, task-specific instruction slice.
- The README lists a full 161 GB release and guide-annotation files hosted on Google Cloud Storage. Those hosting links were not fetched; no annotation text, files, record hashes, or local review rows were acquired in this discovery step.

## Required review before any queue, acquisition, or use

The repository's CC BY 4.0 metadata is a lead, not clearance for the annotation records. A later review must verify the exact release's terms and attribution, annotation and contributor provenance, treatment of annotator identifiers, whether rights cover training and any checkpoint distribution, and any third-party or source-material restrictions. It must identify a pinned release/file and hash exact candidate records. Inspect language distribution, quality, duplication, safety/privacy, and suitability; keep evaluation splits out of training. Do not download or export records until these checks and human approval are complete.

## Fit and limits

Potentially offers human-authored imperative directions and spatial language, but narrow navigation prose does not directly address greetings or programming help. It is not a replacement for general English, conversational dialogue, or instructional QA. No training was started and `loelm-en-v2.pt` remains the baseline.
