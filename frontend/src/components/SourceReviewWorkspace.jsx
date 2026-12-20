import { useEffect, useMemo, useState } from "react";

const STORAGE_KEY = "loechat-openstax-review-v1:shared-device";
const PERMITTED_USES = ["commercial", "permission-granted", "public-domain"];
const REVIEW_STATUSES = ["approved", "excluded"];
const SOURCE_REVISION = "eb76b0c595fc7b94bd2dda67eef04f81e4abdcdb";
const DECLARED_LICENSE = "CC BY 4.0 (collection metadata; pending human verification)";
const LICENSE_SOURCE_URL = `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/LICENSE`;
const LICENSE_SHA256 = "97d24386ff776d7160b87031b259a942bd03c9939796cab6724ad5d17d2cf785";

const CHAPTER_EVIDENCE = {
  m49334: { thirdParty: "Figure credit names Horia Varlan and memory-card image work.", unresolved: "Intro/splash only; completeness and training-use eligibility are unresolved." },
  m49335: { thirdParty: "Figures/media are present; v10 did not surface an explicit third-party credit. Absence of a surfaced credit is not proof of no separate rights.", unresolved: "Four external links; embedded-media and intended-use review remain open." },
  m49337: { thirdParty: "Figure captions credit Matthew Colvin de Valle (Flickr) and modification of Dan Meyer work.", unresolved: "Four external links; clear or exclude separately credited material and verify training use." },
  m49346: { thirdParty: "Figure caption credits Jason Bay (Flickr). Table_03_03_04 remains excluded because its subtree contains image/media.", unresolved: "Four external links; chapter-level third-party scope and training use remain open." },
  m49347: { thirdParty: "Figures/media are present; v10 did not surface an explicit third-party credit. Absence of a surfaced credit is not proof of no separate rights.", unresolved: "Submitted review flags incomplete XML; completeness and intended use remain open." },
  m49348: { thirdParty: "Figure caption credits Ron Cogswell (Flickr) for the Lincoln Memorial image.", unresolved: "Four external links and one footnote; separate-image rights and training use remain open." },
  m49349: { thirdParty: "Figures/media are present; v10 did not surface an explicit third-party credit. Absence of a surfaced credit is not proof of no separate rights.", unresolved: "Submitted review flags incomplete XML; five external links; intended use remains open." },
  m49351: { thirdParty: "Figures/media are present; v10 did not surface an explicit third-party credit. Absence of a surfaced credit is not proof of no separate rights.", unresolved: "Submitted review flags incomplete XML; four external links; intended use remains open." },
  m49352: { thirdParty: "Figures/media are present; v10 did not surface an explicit third-party credit. Absence of a surfaced credit is not proof of no separate rights.", unresolved: "Submitted review flags incomplete XML; five external links; intended use remains open." },
  m49353: { thirdParty: "Figures/media are present; v10 did not surface an explicit third-party credit. Absence of a surfaced credit is not proof of no separate rights.", unresolved: "Review-note mapping mismatch is flagged; three external links; intended use remains open." },
  m49369: { thirdParty: "Figure caption credits Andrea Schaffer (Flickr).", unresolved: "Intro/splash only; photo rights, completeness, and intended use remain open." },
  m49402: { thirdParty: "Figure caption credits Mike Baird (Flickr) for the General Sherman image.", unresolved: "Intro/splash only; one footnote and a review-note figure-count mismatch remain flagged." }
};

// Metadata only: chapter text is never bundled, fetched, or retained here.
const CHAPTERS = [
  {
    document_id: "m49334",
    title: "Introduction to Polynomial and Rational Functions",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49334/index.cnxml`,
    record_sha256: "d821433b7053c0fb145fe34ef0ba5c667e4af7ba9bd1d4deeb6aba4da6add3c1",
    source_size_bytes: 1807
  },
  {
    document_id: "m49335",
    title: "Complex Numbers",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49335/index.cnxml`,
    record_sha256: "92218cbbadb2f67c958b3f0b1fe563c17e815f17c3907c7ecfd8896094522e94",
    source_size_bytes: 105698
  },
  {
    document_id: "m49337",
    title: "Quadratic Functions",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49337/index.cnxml`,
    record_sha256: "06ad4deeac004562846a0d8538f28e162f263cefb8d7838cea6146621bcf80fc",
    source_size_bytes: 186124
  },
  {
    document_id: "m49346",
    title: "Power Functions and Polynomial Functions",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49346/index.cnxml`,
    record_sha256: "25004755fc7f4649afc8126939009d0a4043e7f50245d54526bb9dc0f3d93322",
    source_size_bytes: 162837
  },
  {
    document_id: "m49347",
    title: "Graphs of Polynomial Functions",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49347/index.cnxml`,
    record_sha256: "6d76e4646b68282458e7b6334b7e7113069bd0f7ea629497d6da04f676bbfbf5",
    source_size_bytes: 187720
  },
  {
    document_id: "m49348",
    title: "Dividing Polynomials",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49348/index.cnxml`,
    record_sha256: "ebafeedea3d15463a1fb8d96a3fd403aab0c02e93cca9bda0e57e0f6ea6c9e2c",
    source_size_bytes: 107903
  },
  {
    document_id: "m49349",
    title: "Zeros of Polynomial Functions",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49349/index.cnxml`,
    record_sha256: "71de592d8c77aa49bd4d17511a1c50a6a7810c3ccc91ba8fc39fcd61c7cb2bc7",
    source_size_bytes: 176664
  },
  {
    document_id: "m49351",
    title: "Rational Functions",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49351/index.cnxml`,
    record_sha256: "e7d2454001b205158b124499f369e9e2a2df8792367b52db9ad2f5ecd26972746",
    source_size_bytes: 218424
  },
  {
    document_id: "m49352",
    title: "Inverses and Radical Functions",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49352/index.cnxml`,
    record_sha256: "cae1e524223bb7481b60f1f7aa1fda89f80b2335cb3dcd01179e4a47d6cbfdf1",
    source_size_bytes: 140108
  },
  {
    document_id: "m49353",
    title: "Modeling Using Variation",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49353/index.cnxml`,
    record_sha256: "0fe168f3d7b52c8bbc991bb0b9bcd6ca5d90ab8b8932a9997abe8291fd2e2b22",
    source_size_bytes: 141521
  },
  {
    document_id: "m49369",
    title: "Introduction to Trigonometric Functions",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49369/index.cnxml`,
    record_sha256: "55c5154871b1dc5cd79a1f8ff470dfb137db9e3780b54efa52d96d2f9fc3ed92",
    source_size_bytes: 1964
  },
  {
    document_id: "m49402",
    title: "Introduction to Further Applications of Trigonometry",
    source_url: `https://github.com/openstax/minibook/blob/${SOURCE_REVISION}/modules/m49402/index.cnxml`,
    record_sha256: "6a9987cc9d52dbad2f5ecd2697274604a57777b2478f05b41126e0a713856e9c",
    source_size_bytes: 1808
  }
];

const CSV_COLUMNS = [
  "dataset_name",
  "document_id",
  "title",
  "source_category",
  "source_url",
  "source_revision",
  "source_file",
  "record_sha256",
  "language_code",
  "declared_license",
  "reviewed_license",
  "permitted_use",
  "attribution_required",
  "rights_review_status",
  "rights_reviewed_by",
  "rights_reviewed_on",
  "rights_review_notes",
  "acquisition_status",
  "source_size_bytes"
];

function createBlankReview(user) {
  return {
    reviewed_license: "",
    permitted_use: "",
    attribution_required: "",
    rights_review_status: "pending-human-review",
    rights_reviewed_by: user?.name || user?.email || "",
    rights_reviewed_on: "",
    rights_review_notes: ""
  };
}

function loadReviews() {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    const parsed = saved ? JSON.parse(saved) : {};
    return parsed && typeof parsed === "object" && !Array.isArray(parsed)
      ? parsed
      : {};
  } catch {
    return {};
  }
}

function escapeCsv(value) {
  const text = String(value ?? "");
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

function validateReviews(reviews) {
  const problems = [];

  for (const chapter of CHAPTERS) {
    const review = reviews[chapter.document_id] || {};
    const id = chapter.document_id;

    if (!REVIEW_STATUSES.includes(review.rights_review_status)) {
      problems.push(`${id}: choose approve or exclude`);
    }
    if (!review.reviewed_license?.trim()) {
      problems.push(`${id}: enter the exact licence verified`);
    }
    if (!review.attribution_required) {
      problems.push(`${id}: choose whether attribution is required`);
    }
    if (!review.rights_reviewed_by?.trim()) {
      problems.push(`${id}: enter the reviewer`);
    }
    if (!/^\d{4}-\d{2}-\d{2}$/.test(review.rights_reviewed_on || "")) {
      problems.push(`${id}: enter the review date`);
    }
    if (!review.rights_review_notes?.trim()) {
      problems.push(`${id}: add review notes`);
    }
    if (
      review.rights_review_status === "approved" &&
      !PERMITTED_USES.includes(review.permitted_use)
    ) {
      problems.push(`${id}: choose a verified permitted use`);
    }
  }

  return problems;
}

function makeExportRow(chapter, review) {
  return {
    dataset_name: "OpenStax Precalculus 2e (minibook snapshot)",
    document_id: chapter.document_id,
    title: chapter.title,
    source_category: "education",
    source_url: chapter.source_url,
    source_revision: SOURCE_REVISION,
    source_file: chapter.source_url,
    record_sha256: chapter.record_sha256,
    language_code: "en",
    declared_license: DECLARED_LICENSE,
    reviewed_license: review.reviewed_license || "",
    permitted_use: review.permitted_use || "",
    attribution_required: review.attribution_required || "",
    rights_review_status: review.rights_review_status || "pending-human-review",
    rights_reviewed_by: review.rights_reviewed_by || "",
    rights_reviewed_on: review.rights_reviewed_on || "",
    rights_review_notes: review.rights_review_notes || "",
    acquisition_status: "metadata and text hash only; source text not retained",
    source_size_bytes: chapter.source_size_bytes
  };
}

export default function SourceReviewWorkspace({ user, onBack }) {
  const [reviews, setReviews] = useState(loadReviews);
  const [filter, setFilter] = useState("all");
  const [saveError, setSaveError] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(reviews));
      setSaveError("");
    } catch {
      setSaveError("Could not save on this device. Download a CSV backup before leaving.");
    }
  }, [reviews]);

  const counts = useMemo(() => {
    return CHAPTERS.reduce(
      (total, chapter) => {
        const status = reviews[chapter.document_id]?.rights_review_status;
        if (status === "approved") total.approved += 1;
        else if (status === "excluded") total.excluded += 1;
        else total.pending += 1;
        return total;
      },
      { pending: 0, approved: 0, excluded: 0 }
    );
  }, [reviews]);

  const visibleChapters = useMemo(
    () => CHAPTERS.filter(chapter => {
      const status = reviews[chapter.document_id]?.rights_review_status || "pending-human-review";
      if (filter === "all") return true;
      if (filter === "pending") return status === "pending-human-review";
      return status === filter;
    }),
    [filter, reviews]
  );

  function updateReview(documentId, field, value) {
    setReviews(previous => ({
      ...previous,
      [documentId]: {
        ...createBlankReview(user),
        ...(previous[documentId] || {}),
        [field]: value
      }
    }));
    setMessage("");
  }

  function downloadReviewedQueue() {
    const problems = validateReviews(reviews);
    if (problems.length > 0) {
      setMessage(`Complete the required review fields first (${problems.length} remaining).`);
      return;
    }

    const rows = CHAPTERS.map(chapter =>
      makeExportRow(chapter, reviews[chapter.document_id] || {})
    );
    const csv = [
      CSV_COLUMNS.map(escapeCsv).join(","),
      ...rows.map(row => CSV_COLUMNS.map(column => escapeCsv(row[column])).join(","))
    ].join("\r\n");
    const blob = new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "openstax_precalculus_reviewed.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    setMessage("Review CSV downloaded. No chapter text has been fetched.");
  }

  return (
    <section className="review-workspace">
      <header className="review-page-header">
        <div>
          <button className="review-back-button" type="button" onClick={onBack}>
            ← Back to chat
          </button>
          <p className="review-eyebrow">LOELM · DATA RIGHTS REVIEW</p>
          <h1>OpenStax chapter review</h1>
          <p className="review-intro">
            Review each pinned chapter yourself. No account is needed. Decisions
            are saved only in this browser until you download the completed review
            file.
          </p>
        </div>

        <div className="review-progress-card" aria-live="polite">
          <strong>{counts.approved + counts.excluded} / {CHAPTERS.length}</strong>
          <span>chapters decided</span>
          <div className="review-progress-track">
            <span style={{ width: `${((counts.approved + counts.excluded) / CHAPTERS.length) * 100}%` }} />
          </div>
          <small>{counts.pending} pending · {counts.approved} approve · {counts.excluded} exclude</small>
        </div>
      </header>

      <div className="review-notice">
        <strong>Nothing is approved by default.</strong> The pinned collection metadata declares CC BY 4.0. The recovered license text grants broad reproduction/adaptation rights subject to attribution and other terms, but does not identify which embedded assets are covered or make a chapter-specific training-use decision. Review the evidence below; this screen does not fetch chapter text or update the candidate manifest.
        <a href={LICENSE_SOURCE_URL} target="_blank" rel="noreferrer">Open root LICENSE at pinned revision ↗</a>
        <small>SHA-256: <code>{LICENSE_SHA256}</code> · commit {SOURCE_REVISION}</small>
      </div>

      <div className="review-toolbar">
        <label className="review-filter-label">
          Show
          <select value={filter} onChange={event => setFilter(event.target.value)}>
            <option value="all">All chapters</option>
            <option value="pending">Pending</option>
            <option value="approved">Approved</option>
            <option value="excluded">Excluded</option>
          </select>
        </label>
        <button className="review-export-button" type="button" onClick={downloadReviewedQueue}>
          Download completed review CSV
        </button>
      </div>

      {(saveError || message) && (
        <p className={saveError ? "review-error" : "review-save-message"} role="status">
          {saveError || message}
        </p>
      )}
      <p className="review-storage-note">
        Autosaved in this browser on this device. Use the CSV download as a backup
        or to return your decisions to the research workspace.
      </p>

      <div className="review-card-list">
        {visibleChapters.map(chapter => {
          const review = {
            ...createBlankReview(user),
            ...(reviews[chapter.document_id] || {})
          };
          const approved = review.rights_review_status === "approved";
          const statusClass =
            review.rights_review_status === "approved"
              ? "approved"
              : review.rights_review_status === "excluded"
                ? "excluded"
                : "pending";
          const statusLabel =
            review.rights_review_status === "approved"
              ? "Approved"
              : review.rights_review_status === "excluded"
                ? "Excluded"
                : "Pending review";

          return (
            <article className="review-card" key={chapter.document_id}>
              <div className="review-card-heading">
                <div>
                  <span className="review-document-id">{chapter.document_id}</span>
                  <h2>{chapter.title}</h2>
                  <p>{chapter.source_size_bytes.toLocaleString()} bytes · English · Education</p>
                </div>
                <span className={`review-status-pill ${statusClass}`}>{statusLabel}</span>
              </div>

              <div className="review-source-details">
                <span>Declared collection licence: {DECLARED_LICENSE}</span>
                <span>Source SHA-256: <code>{chapter.record_sha256}</code></span>
                <a href={chapter.source_url} target="_blank" rel="noreferrer">
                  Open pinned chapter on GitHub ↗
                </a>
              </div>

              <details className="review-evidence-panel" open>
                <summary>Evidence classification</summary>
                <div className="review-evidence-grid">
                  <section>
                    <h3>OpenStax-declared scope</h3>
                    <p>The collection lists this module under CC BY 4.0. Treat authored instructional content as collection-declared, not independently adjudicated. Attribution and license terms apply.</p>
                  </section>
                  <section className="third-party-evidence">
                    <h3>Separate-rights indicators</h3>
                    <p>{CHAPTER_EVIDENCE[chapter.document_id]?.thirdParty}</p>
                  </section>
                  <section className="unresolved-evidence">
                    <h3>Still unresolved</h3>
                    <p>{CHAPTER_EVIDENCE[chapter.document_id]?.unresolved}</p>
                    <p>The license text is broad but does not name model training; chapter-level scope and intended-use eligibility still require a documented decision.</p>
                  </section>
                </div>
              </details>

              <div className="review-fields">
                <label className="review-field review-field-wide">
                  Your decision
                  <select
                    value={review.rights_review_status}
                    onChange={event => updateReview(chapter.document_id, "rights_review_status", event.target.value)}
                  >
                    <option value="pending-human-review">Still pending</option>
                    <option value="approved">Approve for candidate training review</option>
                    <option value="excluded">Exclude this chapter</option>
                  </select>
                </label>

                <label className="review-field">
                  Exact licence you verified
                  <input
                    value={review.reviewed_license}
                    onChange={event => updateReview(chapter.document_id, "reviewed_license", event.target.value)}
                    placeholder="Exact chapter licence and version"
                  />
                </label>

                <label className="review-field">
                  Permitted use {approved ? "(required)" : "(if known)"}
                  <select
                    value={review.permitted_use}
                    onChange={event => updateReview(chapter.document_id, "permitted_use", event.target.value)}
                  >
                    <option value="">Choose a verified use</option>
                    <option value="commercial">Commercial training use confirmed</option>
                    <option value="permission-granted">Permission granted for intended use</option>
                    <option value="public-domain">Public domain confirmed</option>
                  </select>
                </label>

                <label className="review-field">
                  Attribution required?
                  <select
                    value={review.attribution_required}
                    onChange={event => updateReview(chapter.document_id, "attribution_required", event.target.value)}
                  >
                    <option value="">Choose after review</option>
                    <option value="yes">Yes</option>
                    <option value="no">No</option>
                  </select>
                </label>

                <label className="review-field">
                  Reviewer
                  <input
                    value={review.rights_reviewed_by}
                    onChange={event => updateReview(chapter.document_id, "rights_reviewed_by", event.target.value)}
                    placeholder="Your name or identifier"
                  />
                </label>

                <label className="review-field">
                  Review date
                  <input
                    type="date"
                    value={review.rights_reviewed_on}
                    onChange={event => updateReview(chapter.document_id, "rights_reviewed_on", event.target.value)}
                  />
                </label>

                <label className="review-field review-field-wide">
                  Review notes and reasons
                  <textarea
                    value={review.rights_review_notes}
                    onChange={event => updateReview(chapter.document_id, "rights_review_notes", event.target.value)}
                    placeholder="What did you verify? Include specific links to the licence, completeness, third-party material, and attribution evidence."
                    rows={3}
                  />
                  <small className="review-evidence-hint">
                    To make a source eligible later, document these exact lines with evidence URLs: License verification: verified; scope=chapter; evidence=https://… · Content completeness: complete; evidence=https://… · Third-party rights: none or cleared; evidence=https://… · Attribution verification: verified; evidence=https://… . For commercial use, also document: Commercial training use: permitted; evidence=https://… . A separate permission grant must be linked when permitted use is permission-granted.
                  </small>
                </label>
              </div>
            </article>
          );
        })}
      </div>

      <div className="review-footer-actions">
        <span>
          {counts.pending
            ? `${counts.pending} chapters still need a final decision.`
            : "All chapters have a decision."}
        </span>
        <button className="review-export-button" type="button" onClick={downloadReviewedQueue}>
          Download completed review CSV
        </button>
      </div>
    </section>
  );
}
