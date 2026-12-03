"use client";

import { useId, useRef, useState } from "react";

const ACCEPT = [".pdf", ".docx", ".txt"];
const MAX_BYTES = 4 * 1024 * 1024;

export function validateResumeFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (name.endsWith(".doc")) return "Old .doc files aren't supported. Save your résumé as PDF or DOCX.";
  if (!ACCEPT.some((ext) => name.endsWith(ext))) return "Choose a PDF, DOCX or TXT file.";
  if (file.size > MAX_BYTES) return "This file is larger than 4 MB. Try exporting a smaller PDF.";
  if (file.size === 0) return "This file is empty.";
  return null;
}

function formatSize(bytes: number): string {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export function Dropzone({
  file,
  onFile,
  error,
  disabled,
}: {
  file: File | null;
  onFile: (file: File | null, error: string | null) => void;
  error: string | null;
  disabled?: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const id = useId();

  const pick = (f: File | undefined) => {
    if (!f) return;
    onFile(f, validateResumeFile(f));
  };

  return (
    <div>
      <span className="field-label" id={`${id}-label`}>
        Résumé
      </span>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (!disabled) pick(e.dataTransfer.files[0]);
        }}
        className={[
          "mt-2 rounded-md border-2 border-dashed px-5 py-7 text-center transition-colors",
          dragging ? "border-pen bg-pen-wash" : error ? "border-redpen/60 bg-redpen-wash" : "border-rule bg-desk/60",
        ].join(" ")}
      >
        {file ? (
          <div className="flex flex-col items-center gap-1">
            <p className="font-semibold text-ink">{file.name}</p>
            <p className="text-sm text-muted">{formatSize(file.size)}</p>
            <button
              type="button"
              disabled={disabled}
              onClick={() => inputRef.current?.click()}
              className="mt-2 text-sm font-semibold text-pen underline underline-offset-2"
            >
              Choose a different file
            </button>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-2">
            <p className="text-ink-soft">Drag your résumé here, or</p>
            <button type="button" disabled={disabled} onClick={() => inputRef.current?.click()} className="btn-quiet">
              Choose a file
            </button>
            <p className="text-sm text-muted">PDF, DOCX or TXT, up to 4 MB</p>
          </div>
        )}
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPT.join(",")}
          className="sr-only"
          aria-labelledby={`${id}-label`}
          aria-describedby={error ? `${id}-error` : undefined}
          disabled={disabled}
          onChange={(e) => {
            pick(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
      </div>
      {error && (
        <p id={`${id}-error`} role="alert" className="mt-2 text-sm font-medium text-redpen">
          {error}
        </p>
      )}
    </div>
  );
}
