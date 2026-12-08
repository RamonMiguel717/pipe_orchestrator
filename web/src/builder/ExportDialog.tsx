import { useQuery } from "@tanstack/react-query";
import { useEffect, useId, useRef, useState } from "react";
import { api, describeError } from "../api/client";
import { t } from "../i18n";

interface Props {
  name: string;
  version: number;
  onClose: () => void;
}

/** "Exportar IR/YAML" (S3-10): o mesmo conteúdo de `pipeorc export`, para ler, copiar ou baixar. */
export function ExportDialog({ name, version, onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const [format, setFormat] = useState<"yaml" | "json">("yaml");
  const [copied, setCopied] = useState(false);
  const exported = useQuery({
    queryKey: ["export", name, version, format],
    queryFn: async () => {
      const body = await api.exportPipeline(name, format, version);
      return typeof body === "string" ? body : `${JSON.stringify(body, null, 2)}\n`;
    },
    staleTime: Infinity,
  });

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (!dialog.open && typeof dialog.showModal === "function") dialog.showModal();
    return () => {
      if (dialog.open) dialog.close();
      opener?.focus();
    };
  }, []);

  const text = exported.data ?? "";
  const download = () => {
    const blob = new Blob([text], { type: format === "yaml" ? "application/yaml" : "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${name}.v${version}.${format === "yaml" ? "yaml" : "json"}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <dialog
      ref={ref}
      className="dialog dialog-wide"
      aria-labelledby={titleId}
      data-testid="export-dialog"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
    >
      <h2 id={titleId}>{t("builder.export.title", { name })}</h2>
      <div className="segmented" role="radiogroup" aria-label={t("builder.toolbar.export")}>
        {(["yaml", "json"] as const).map((f) => (
          <label key={f} className={format === f ? "active" : ""}>
            <input
              type="radio"
              name="export-format"
              checked={format === f}
              data-testid={`export-${f}`}
              onChange={() => {
                setFormat(f);
                setCopied(false);
              }}
            />
            {f === "yaml" ? t("builder.export.yaml") : t("builder.export.ir")}
          </label>
        ))}
      </div>
      {exported.isError ? (
        <p className="field-error" role="alert">
          {describeError(exported.error)}
        </p>
      ) : (
        <pre className="export-text" data-testid="export-text" tabIndex={0}>
          {exported.isPending ? "…" : text}
        </pre>
      )}
      <div className="dialog-actions">
        {copied && (
          <span className="muted" role="status">
            {t("builder.export.copied")}
          </span>
        )}
        <button
          type="button"
          className="btn"
          disabled={!text}
          onClick={() => {
            void navigator.clipboard?.writeText(text).then(() => setCopied(true));
          }}
        >
          {t("builder.export.copy")}
        </button>
        <button type="button" className="btn" disabled={!text} data-testid="export-download" onClick={download}>
          {t("builder.export.download")}
        </button>
        <button type="button" className="btn btn-primary" onClick={onClose}>
          {t("builder.export.close")}
        </button>
      </div>
    </dialog>
  );
}
