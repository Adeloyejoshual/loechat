# LoeLM Version 1: English and French

## Goal
Build a small bilingual research prototype from randomly initialized weights, for a global audience.

## Language balance
Target 50% English and 50% French in training batches. Keep separate validation and test sets and report each language independently.

## Initial source register
The first candidates are Jane Austen's *Pride and Prejudice* (English) and Denis Diderot's *Le neveu de Rameau* (French), sourced from GITenberg mirrors. The authors died in 1817 and 1784 respectively. Their underlying literary works are very old, but copyright and edition rights can vary by jurisdiction. Verify applicable law before using or redistributing the texts, especially for commercial deployment. Preserve attribution and remove Project Gutenberg trademark/license boilerplate from extracted training text; do not use the Project Gutenberg name to market LoeLM.

Project Gutenberg's own terms advise non-US users to check local copyright law and explain that the site trademark is separately protected. See https://www.gutenberg.org/policy/terms_of_use and https://www.gutenberg.org/policy/license.

## Data requirements
- Expand the English corpus only with individual sources whose text and applicable edition rights have been checked for the intended jurisdictions and uses. Prefer CC0/public-domain material or explicit training and commercial permissions; do not infer permission from a website being publicly accessible.
- Keep source, language, encoding, licence, attribution, date and review notes in data_sources.csv.
- Exclude private messages, credentials, customer data and confidential material.
- Inspect downloaded text for boilerplate, OCR errors, language accuracy and duplicates.
- Keep independent evaluation text outside training.
- Do not assume that a dataset's overall label clears every included document.

## Downloader
download_data.py accepts only reviewed direct HTTPS .txt URLs, English/French language codes, approved use values, known encodings, and bounded downloads. ISO-8859-1 is converted to UTF-8. It rejects redirects, HTML/archives, invalid text, unsafe filenames and unknown/non-commercial licence status.

## Training stages
1. Verify source terms and download a small sample.
2. Inspect and clean each language separately.
3. Prepare independent train/validation/test partitions.
4. Build balanced bilingual batches.
5. Train a small CPU prototype and evaluate both languages independently.
6. Expand data and model only after inspecting quality.

## Limitations
The current model is a small randomly initialized Transformer with a byte-level tokenizer. Unicode encoding does not imply bilingual competence. Meaningful quality requires substantially more diverse data, compute and evaluation.
