import { useEffect, useId, useRef, type ReactNode } from "react";
import { t } from "../i18n";

interface Props {
  title: string;
  children?: ReactNode;
  confirmLabel: string;
  /** Rótulo do botão que fecha sem fazer nada (padrão: "Voltar"). */
  dismissLabel?: string;
  danger?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onDismiss: () => void;
  testId?: string;
}

/**
 * Diálogo modal de confirmação sobre o <dialog> nativo: prende o foco, fecha com Esc e devolve o foco
 * ao elemento de origem. Monte-o só quando for para abrir (`{open && <ConfirmDialog …/>}`).
 */
export function ConfirmDialog({
  title,
  children,
  confirmLabel,
  dismissLabel,
  danger = false,
  busy = false,
  onConfirm,
  onDismiss,
  testId,
}: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const bodyId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (!dialog.open) {
      if (typeof dialog.showModal === "function") dialog.showModal();
      else dialog.setAttribute("open", "");
    }
    return () => {
      if (dialog.open) dialog.close();
      opener?.focus();
    };
  }, []);

  return (
    <dialog
      ref={ref}
      className="dialog"
      aria-labelledby={titleId}
      aria-describedby={children ? bodyId : undefined}
      data-testid={testId}
      onCancel={(event) => {
        // Esc: quem decide fechar é o componente pai (desmontando o diálogo)
        event.preventDefault();
        if (!busy) onDismiss();
      }}
    >
      <h2 className="dialog-title" id={titleId}>
        {title}
      </h2>
      {children && (
        <div className="dialog-body" id={bodyId}>
          {children}
        </div>
      )}
      <div className="dialog-actions">
        <button
          type="button"
          className="btn"
          onClick={onDismiss}
          disabled={busy}
          autoFocus
          data-testid="dialog-dismiss"
        >
          {dismissLabel ?? t("common.back")}
        </button>
        <button
          type="button"
          className={`btn ${danger ? "btn-danger" : "btn-primary"}`}
          onClick={onConfirm}
          disabled={busy}
          data-testid="dialog-confirm"
        >
          {confirmLabel}
        </button>
      </div>
    </dialog>
  );
}
