import { useEffect, useMemo, useState } from "react";
import queueCsv from "../../../loelm/source_review_queues/openstax_precalculus_review.csv?raw";

const STORAGE_PREFIX = "loechat-openstax-review-v1";
const USE_OPTIONS = ["commercial", "permission-granted", "public-domain"];

function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = "";
  let quoted = false;

  for (let index = 0; index < text.length; index += 1) {
    const character = text[index];

    if (quoted) {
      if (character === '"' && text[index + 1] === '"') {
        field += '"';
        index += 1;
      } else if (character === '"') {
        quoted = false;
      } else {
        field += character;
      }
    } else if (character === '"') {
      quoted = true;
    } else if (character === ",") {
      row.push(field);
      field = "";
    } else if (character === "\n") {
      row.push(field.replace(/\r$/, ""));
      rows.push(row);
      row = [];
      field = "";
    } else {
      field += character;
    }
  }

  if (field.length || row.length) {
    row.push(field.replace(/\r$/, ""));
    rows.push(row);
  }

  const [headers, ...records] = rows;
  return records
    .filter(record => record.some(value => value.trim()))
    .map(record =>
      Object.fromEntries(
        headers.map((header, position) => [
          header,
          record[position] || ""
        ])
      )
    );
}

function blankDecision(user) {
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

function readSavedReviews(storageKey) {
  try {
    const value = localStorage.getItem(storageKey);
    return value ? JSON.parse(value) : {};
  } catch {
    return {};
  }
}

function csvCell(value) {
  const text = String(value ?? "");
  return /[",\r\n]/.test(text)
    ? `"${text.replaceAll('"', '""')}"`
    : text;
}

function validateReviews(queue, reviews) {
  const pending = [];

  for (const item of queue) {
    const decision = reviews[item.document_id] || {};
    const id = item.document_id;

    if (!["approved", "excluded"].includes(decision.rights_review_status)) {
      pending.push(`${id}: choose approve or exclude`);
    }

    for (const field of [
      "reviewed_license",
      "attribution_required",
      "rights_reviewed_by",
      "rights_reviewed_on",
      "rights_review_notes"
    ]) {
      if (!decision[field]?.trim()) {
        pending.push(`${id}: fill ${field}`);
      }
    }

    if (
      decision.rights_review_status === "approved" &&
      !USE_OPTIONS.includes(decision.permitted_use)
    ) {
      pending.push(`${id}: choose a permitted use`);
    }

    if (
      decision.rights_review_status === "excluded" &&
      !decision.rights_review_notes?.trim()
    ) {
      pending.push(`${id}: explain why it is excluded`);
    }

    if (
      decision.attribution_required &&
      !["yes", "no"].includes(decision.attribution_required)
    ) {
      pending.push(`${id}: attribution must be yes or no`);
    }

    if (
      decision.rights_reviewed_on &&
      !/^\d{4}-\d{2}-\d{2}$/.test(decision.rights_reviewed_on)
    ) {
      pending.push(`${id}: enter the review date as YYYY-MM-DD`);
    }
  }

  return pending;
}

export default function SourceReviewWorkspace({ user, onBack }) {
  const queue = useMemo(() => parseCsv(queueCsv), []);
  const storageKey = `${STORAGE_PREFIX}:shared-device`;

  const [reviews, setReviews] = useState(() =>
    readSavedReviews(storageKey)
  );
  const [filter, setFilter] = useState("all");
  const [saveError, setSaveError] = useState("");
  const [exportMessage, setExportMessage] = useState("");

  useEffect(() => {
    setReviews(readSavedReviews(storageKey));
  }, [storageKey]);

  useEffect(() => {
    try {
      localStorage.setItem(storageKey, JSON.stringify(reviews));
      setSaveError("");
    } catch {
      setSaveError(
        "Could not save on this device. Export a CSV backup before leaving this page."
      );
    }
  }, [reviews, storageKey]);

  const counts = useMemo(() => {
    const result = { pending: 0, approved: 0, excluded: 0 };

    for (const item of queue) {
      const status =
        reviews[item.document_id]?.rights_review_status ||
        "pending-human-review";

      if (status === "approved") result.approved += 1;
      else if (status === "excluded") result.excluded += 1;
      else result.pending += 1;
    }

    return result;
  }, [queue, reviews]);

  const visibleRows = queue.filter(item => {
    const status =
      reviews[item.document_id]?.rights_review_status ||
      "pending-human-review";

    return (
      filter === "all" ||
      (filter === "pending"
        ? status === "pending-human-review"
        : status === filter)
    );
  });

  function updateDecision(documentId, field, value) {
    setReviews(previous => ({
      ...previous,
      [documentId]: {
        ...blankDecision(user),
        ...(previous[documentId] || {}),
        [field]: value
      }
    }));
    setExportMessage("");
  }

  function exportReviewedQueue() {
    const problems = validateReviews(queue, reviews);

    if (problems.length) {
      setExportMessage(
        `Finish the required fields first (${problems.length} items remain).`
      );
      return;
    }

    const headers = Object.keys(queue[0]);
    const lines = [headers.map(csvCell).join(",")];

    for (const item of queue) {
      const decision = reviews[item.document_id] || {};
      const row = {
        ...item,
        ...decision,
        acquisition_status:
          "metadata and text hash only; source text not retained"
      };

      lines.push(headers.map(header => csvCell(row[header])).join(","));
    }

    const blob = new Blob(["\ufeff", lines.join("\r\n")], {
      type: "text/csv;charset=utf-8"
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "openstax_precalculus_reviewed.csv";
    link.click();
    URL.revokeObjectURL(url);

    setExportMessage(
      "Review CSV downloaded. No chapter text has been fetched."
    );
  }

  return (
    <section className="review-workspace">
      <header className="review-page-header">
        <div>
          <button
            className="review-back-button"
            type="button"
            onClick={onBack}
          >
            ← Back to chat
          </button>
          <p className="review-eyebrow">LOELM · DATA RIGHTS REVIEW</p>
          <h1>OpenStax chapter review</h1>
          <p className="review-intro">
            Review each pinned chapter yourself. No account is needed.
            Decisions are saved only in this browser until you download the
            completed review file.
          </p>
        </div>

        <div className="review-progress-card" aria-live="polite">
          <strong>
            {counts.approved + counts.excluded} / {queue.length}
          </strong>
          <span>chapters decided</span>
          <div className="review-progress-track">
            <span
              style={{
                width: `${
                  ((counts.approved + counts.excluded) / queue.length) * 100
                }%`
              }}
            />
          </div>
          <small>
            {counts.pending} pending · {counts.approved} approve ·{" "}
            {counts.excluded} exclude
          </small>
        </div>
      </header>

      <div className="review-notice">
        <strong>Nothing is approved by default.</strong> The collection
        metadata declares CC BY 4.0, but verify the exact chapter, embedded
        third-party material, attribution, and whether your intended training
        and checkpoint use are allowed. This review screen does not fetch
        chapter text.
      </div>

      <div className="review-toolbar">
        <label className="review-filter-label">
          Show
          <select
            value={filter}
            onChange={event => setFilter(event.target.value)}
          >
            <option value="all">All chapters</option>
            <option value="pending">Pending</option>
            <option value="approved">Approved</option>
            <option value="excluded">Excluded</option>
          </select>
        </label>

        <button
          className="review-export-button"
          type="button"
          onClick={exportReviewedQueue}
        >
          Download completed review CSV
        </button>
      </div>

      {(saveError || exportMessage) && (
        <p
          className={saveError ? "review-error" : "review-save-message"}
          role="status"
        >
          {saveError || exportMessage}
        </p>
      )}

      <p className="review-storage-note">
        Autosaved in this browser on this device. Use the CSV download as a
        backup or to return your decisions to the research workspace.
      </p>

      <div className="review-card-list">
        {visibleRows.map(item => {
          const decision = {
            ...blankDecision(user),
            ...(reviews[item.document_id] || {})
          };
          const isApproved =
            decision.rights_review_status === "approved";

          return (
            <article className="review-card" key={item.document_id}>
              <div className="review-card-heading">
                <div>
                  <span className="review-document-id">
                    {item.document_id}
                  </span>
                  <h2>{item.title}</h2>
                  <p>
                    {Number(item.source_size_bytes).toLocaleString()} bytes ·
                    English · Education
                  </p>
                </div>

                <span
                  className={`review-status-pill ${
                    decision.rights_review_status === "approved"
                      ? "approved"
                      : decision.rights_review_status === "excluded"
                        ? "excluded"
                        : "pending"
                  }`}
                >
                  {decision.rights_review_status === "approved"
                    ? "Approved"
                    : decision.rights_review_status === "excluded"
                      ? "Excluded"
                      : "Pending review"}
                </span>
              </div>

              <div className="review-source-details">
                <span>
                  Declared collection licence: {item.declared_license}
                </span>
                <span>
                  Source SHA-256: <code>{item.record_sha256}</code>
                </span>
                <a
                  href={item.source_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  Open pinned chapter on GitHub ↗
                </a>
              </div>

              <div className="review-fields">
                <label className="review-field review-field-wide">
                  Your decision
                  <select
                    value={decision.rights_review_status}
                    onChange={event =>
                      updateDecision(
                        item.document_id,
                        "rights_review_status",
                        event.target.value
                      )
                    }
                  >
                    <option value="pending-human-review">Still pending</option>
                    <option value="approved">
                      Approve for candidate training review
                    </option>
                    <option value="excluded">Exclude this chapter</option>
                  </select>
                </label>

                <label className="review-field">
                  Exact licence you verified
                  <input
                    value={decision.reviewed_license}
                    onChange={event =>
                      updateDecision(
                        item.document_id,
                        "reviewed_license",
                        event.target.value
                      )
                    }
                    placeholder="e.g. exact chapter licence and version"
                  />
                </label>

                <label className="review-field">
                  Permitted use {isApproved ? "(required)" : "(if known)"}
                  <select
                    value={decision.permitted_use}
                    onChange={event =>
                      updateDecision(
                        item.document_id,
                        "permitted_use",
                        event.target.value
                      )
                    }
                  >
                    <option value="">Choose a verified use</option>
                    <option value="commercial">
                      Commercial training use confirmed
                    </option>
                    <option value="permission-granted">
                      Permission granted for intended use
                    </option>
                    <option value="public-domain">
                      Public domain confirmed
                    </option>
                  </select>
                </label>

                <label className="review-field">
                  Attribution required?
                  <select
                    value={decision.attribution_required}
                    onChange={event =>
                      updateDecision(
                        item.document_id,
                        "attribution_required",
                        event.target.value
                      )
                    }
                  >
                    <option value="">Choose after review</option>
                    <option value="yes">Yes</option>
                    <option value="no">No</option>
                  </select>
                </label>

                <label className="review-field">
                  Reviewer
                  <input
                    value={decision.rights_reviewed_by}
                    onChange={event =>
                      updateDecision(
                        item.document_id,
                        "rights_reviewed_by",
                        event.target.value
                      )
                    }
                    placeholder="Your name or identifier"
                  />
                </label>

                <label className="review-field">
                  Review date
                  <input
                    type="date"
                    value={decision.rights_reviewed_on}
                    onChange={event =>
                      updateDecision(
                        item.document_id,
                        "rights_reviewed_on",
                        event.target.value
                      )
                    }
                  />
                </label>

                <label className="review-field review-field-wide">
                  Review notes and reasons
                  <textarea
                    value={decision.rights_review_notes}
                    onChange={event =>
                      updateDecision(
                        item.document_id,
                        "rights_review_notes",
                        event.target.value
                      )
                    }
                    placeholder="What did you verify? Note exceptions, third-party material, attribution, or why excluded."
                    rows={3}
                  />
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
        <button
          className="review-export-button"
          type="button"
          onClick={exportReviewedQueue}
        >
          Download completed review CSV
        </button>
      </div>
    </section>
  );
}