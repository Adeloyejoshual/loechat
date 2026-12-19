# English literary corpus lead: multilingual-classics-markdown

**Status: discovery only; no text acquired, reviewed, or approved for training.**

## Repository evidence

- Repository: <https://github.com/tideswellgroup/multilingual-classics-markdown>
- Inspected revision: `9b46e42725b2a7409d057eed93498682a3801099`.
- GitHub metadata and README advertise CC0 1.0 for corpus content and describe 144 public-domain literary works. The README says each work has YAML frontmatter with source URL, original publication year, and license posture, but the inspected manifest's English entries show null `sourceUrl` and state “Public domain in the United States.” This is not enough by itself to establish public-domain status in every relevant jurisdiction or to resolve source-edition rights.
- The manifest lists 14 modern-spelling regional-English works (about 693,000 words by its `wordCount` fields) across en-AU, en-CA, en-GB, en-IE, en-IN, en-JM, en-NZ, en-US, and en-ZA, plus historical English, Scots, and Old English. Titles include *Anne of Green Gables*, *Dubliners*, *The Garden Party, and Other Stories*, and *Leaves of Grass*. These are literary works, not modern conversational/instructional text. Word counts are repository metadata, not independently recomputed.
- The README characterizes the selection as regional/historical literature and intentionally excludes much of the modern-spelling en-US/en-GB canon. It notes known defects in `QUALITY.md` and cautions academic use. No full book files were fetched or copied.

## Review required before any acquisition

For each prospective work, inspect the exact edition and upstream source, authorship/death/publication details, applicable public-domain status in intended jurisdictions, source-edition/transcription rights, CC0 scope, and any attribution/provenance obligations. The collection's stated U.S. public-domain posture does not establish global clearance. Check the source record, quality defects, text encoding/formatting, and suitability; these may require excluding titles or treating them as a narrow, capped literature category. Only after human rights review should exact works be queued with pinned file paths and hashes. Keep evaluation data isolated. This is a lead, not a training-data approval.

## Fit

Could add literary prose and regional English variety if individually cleared, but it does not meet the primary need for contemporary general English, greetings, programming help, or natural human conversation. No training was started; preserve `loelm-en-v2.pt` unchanged.
