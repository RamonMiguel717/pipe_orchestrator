import { useQuery, useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useCallback, useEffect, useId, useMemo, useReducer, useRef, useState, type Ref } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError, describeError, runEventsPath, validationMessage } from "../api/client";
import { queryKeys, useCreateRun, usePipeline, useRun, useVersion } from "../api/queries";
import type { SseEvent } from "../api/sse";
import { isTerminal, type PipelineOut, type ValidationDetail } from "../api/types";
import { useSse } from "../api/useSse";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { LogViewer } from "../components/LogViewer";
import { EmptyState, ErrorBox, Loading, PageHeader, StateBadge } from "../components/ui";
import { t } from "../i18n";
import { shortId } from "../utils/format";
import { BlockProperties } from "./BlockProperties";
import { BuilderCanvas } from "./BuilderCanvas";
import { BRANCH_SKIPPED } from "./builderGraph";
import type { CodeMarker } from "./CodeEditor";
import { ExportDialog } from "./ExportDialog";
import { builderReducer, initialState, type BuilderAction } from "./history";
import {
  byteSize,
  draftFingerprint,
  draftToIr,
  emptyDraft,
  irToDraft,
  MAX_BLOCK_BYTES,
  type PipelineDraft,
} from "./model";
import { Palette } from "./Palette";
import { validateDraft, type Problem } from "./validate";
import { VersionsCard } from "./VersionsCard";

const CodeEditor = lazy(() => import("./CodeEditor"));

type Mode = "new" | "edit" | "readonly";

type ServerCheck =
  | { status: "idle" }
  | { status: "checking" }
  | { status: "ok"; message: string }
  | { status: "error"; message: string; details: ValidationDetail[] };

const SERVER_CHECK_DELAY_MS = 700;

function errorDetails(error: unknown): ValidationDetail[] {
  if (!(error instanceof ApiError)) return [];
  return error.details.filter(
    (d): d is ValidationDetail => !!d && typeof d === "object" && typeof (d as ValidationDetail).message === "string",
  );
}

/** Rota `/builder` (pipeline nova) e `/builder/:ref` (carregada sob demanda: o Monaco só vem com ela). */
export default function BuilderPage() {
  const { ref } = useParams();
  if (!ref) return <BuilderEditor key="new" initial={emptyDraft()} mode="new" />;
  return <BuilderLoader name={ref} />;
}

function BuilderLoader({ name }: { name: string }) {
  const pipeline = usePipeline(name);
  const ir = useVersion(name, pipeline.data?.latest_version);
  const initial = useMemo(() => (ir.data ? irToDraft(ir.data) : null), [ir.data]);
  if (pipeline.isPending || (pipeline.data?.latest_version && ir.isPending))
    return <Loading label={t("builder.loading")} />;
  if (pipeline.isError) {
    if (pipeline.error instanceof ApiError && pipeline.error.status === 404) {
      return (
        <EmptyState title={t("builder.notFound", { name })}>
          <Link to="/pipelines" className="btn">
            {t("nav.pipelines")}
          </Link>
        </EmptyState>
      );
    }
    return <ErrorBox error={pipeline.error} onRetry={() => void pipeline.refetch()} />;
  }
  if (ir.isError) return <ErrorBox error={ir.error} onRetry={() => void ir.refetch()} />;
  if (!ir.data || !initial) return <EmptyState title={t("pipeline.graph.empty")} />;
  const mode: Mode = pipeline.data.source_kind === "builder" ? "edit" : "readonly";
  return (
    <BuilderEditor
      key={name}
      initial={initial}
      mode={mode}
      pipeline={pipeline.data}
      version={pipeline.data.latest_version ?? 1}
    />
  );
}

function isEditableTarget(target: EventTarget | null): boolean {
  if (!(target instanceof Element)) return false;
  return !!target.closest("input, textarea, select, [contenteditable='true'], .monaco-editor");
}

interface EditorProps {
  initial: PipelineDraft;
  mode: Mode;
  pipeline?: PipelineOut;
  version?: number;
}

function BuilderEditor({ initial, mode, pipeline, version }: EditorProps) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const readOnly = mode === "readonly";
  const [state, dispatch] = useReducer(builderReducer, initial, initialState);
  const draft = state.present;
  const [selected, setSelected] = useState<string | null>(initial.blocks[0]?.id ?? null);
  const [savedPrint, setSavedPrint] = useState(() => draftFingerprint(initial));
  const [savedName, setSavedName] = useState<string | null>(pipeline?.name ?? null);
  const [notice, setNotice] = useState<{
    kind: "ok" | "error";
    text: string;
  } | null>(null);
  const [saveDetails, setSaveDetails] = useState<ValidationDetail[]>([]);
  const [saving, setSaving] = useState(false);
  const [server, setServer] = useState<ServerCheck>({ status: "idle" });
  const [leaveTo, setLeaveTo] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
  const [readOnlyAttempt, setReadOnlyAttempt] = useState(false);
  const [runId, setRunId] = useState<string | null>(null);
  const [latestVersion, setLatestVersion] = useState<number | null>(version ?? null);
  const bypassGuard = useRef(false);
  const problemsRef = useRef<HTMLDivElement>(null);
  const ids = { name: useId(), description: useId(), schedule: useId() };

  const act = useCallback(
    (action: BuilderAction) => {
      if (readOnly && action.type !== "undo" && action.type !== "redo") return;
      if (action.type === "rename") setSelected((s) => (s === action.id ? action.to : s));
      dispatch(action);
    },
    [readOnly],
  );

  // bloco recém-adicionado fica selecionado já na mesma renderização em que aparece (num efeito,
  // haveria um quadro com o bloco novo no desenho e as propriedades ainda do anterior)
  const [seenAdded, setSeenAdded] = useState(state.added);
  if (state.added !== seenAdded) {
    setSeenAdded(state.added);
    if (state.added) setSelected(state.added);
  }

  const fingerprint = useMemo(() => draftFingerprint(draft), [draft]);
  const dirty = !readOnly && fingerprint !== savedPrint;
  const problems = useMemo(() => (readOnly ? [] : validateDraft(draft)), [draft, readOnly]);
  const selectedBlock = draft.blocks.find((b) => b.id === selected) ?? null;

  // ------------------------------------------------------------ conferência no servidor (S3-07)
  useEffect(() => {
    if (readOnly || problems.length > 0) {
      setServer({ status: "idle" });
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      setServer({ status: "checking" });
      api
        .validateIr(draftToIr(draft), controller.signal)
        .then((result) => setServer({ status: "ok", message: result.message }))
        .catch((error: unknown) => {
          if (controller.signal.aborted) return;
          setServer({
            status: "error",
            message: validationMessage(error),
            details: errorDetails(error),
          });
        });
    }, SERVER_CHECK_DELAY_MS);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
    // a pipeline muda junto com a impressão digital
  }, [fingerprint, readOnly, problems.length]);

  const serverDetails = server.status === "error" ? server.details : saveDetails;
  const problemCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const p of problems) if (p.block) counts.set(p.block, (counts.get(p.block) ?? 0) + 1);
    for (const d of serverDetails) if (d.task) counts.set(d.task, (counts.get(d.task) ?? 0) + 1);
    return counts;
  }, [problems, serverDetails]);

  const markers: CodeMarker[] = useMemo(() => {
    if (!selected) return [];
    const local = problems
      .filter((p) => p.block === selected && p.line)
      .map((p) => ({ line: p.line!, message: p.message }));
    const remote = serverDetails
      .filter((d) => d.task === selected && d.line)
      .map((d) => ({ line: d.line!, message: d.message }));
    return [...local, ...remote];
  }, [problems, serverDetails, selected]);

  // ------------------------------------------------------------ código de pipelines vindas de tags (S3-10)
  const code = useQuery({
    queryKey: ["pipelines", pipeline?.name ?? "", "versions", version ?? 0, "code"],
    queryFn: () => api.getVersionCode(pipeline!.name, version!),
    enabled: readOnly && !!pipeline && !!version,
    staleTime: Infinity,
  });
  const readOnlySource = code.data?.tasks.find((s) => s.task_id === selected) ?? null;
  // as portas dos blocos vindos de código saem da assinatura da função no arquivo
  useEffect(() => {
    if (!readOnly || !code.data) return;
    const sources = new Map(code.data.tasks.map((s) => [s.task_id, s.source ?? ""]));
    dispatch({
      type: "reset",
      draft: {
        ...initial,
        blocks: initial.blocks.map((b) => ({
          ...b,
          source: sources.get(b.id) ?? b.source,
        })),
      },
    });
  }, [code.data, initial, readOnly]);

  // ------------------------------------------------------------ salvar (S3-08)
  const save = useCallback(async () => {
    if (readOnly || saving) return;
    if (problems.length > 0) {
      setNotice({ kind: "error", text: t("builder.problems.blocked") });
      problemsRef.current?.focus();
      return;
    }
    setSaving(true);
    setNotice(null);
    const snapshot = draft;
    try {
      const result = await api.registerIr(draftToIr(snapshot));
      setSaveDetails([]);
      setSavedPrint(draftFingerprint(snapshot));
      setLatestVersion(result.version.number);
      setNotice({
        kind: "ok",
        text: result.created
          ? t("builder.save.created", { number: result.version.number })
          : t("builder.save.unchanged", { number: result.version.number }),
      });
      void queryClient.invalidateQueries({ queryKey: queryKeys.pipelines });
      void queryClient.invalidateQueries({ queryKey: queryKeys.schedulesRoot });
      if (!savedName) {
        // primeira gravação: o endereço passa a ser o da pipeline, sem remontar a tela (o aviso e o
        // desfazer continuam); o estado do roteador vai junto para o "voltar" seguir funcionando
        setSavedName(result.pipeline.name);
        window.history.replaceState(window.history.state, "", `/builder/${encodeURIComponent(result.pipeline.name)}`);
      }
    } catch (error) {
      setSaveDetails(errorDetails(error));
      setNotice({
        kind: "error",
        text: t("builder.save.failed", { message: validationMessage(error) }),
      });
    } finally {
      setSaving(false);
    }
  }, [draft, problems.length, queryClient, readOnly, savedName, saving]);

  // ------------------------------------------------------------ executar e acompanhar (S3-09)
  const createRun = useCreateRun();
  const run = useRun(runId ?? "");
  const runLive = !!runId && !!run.data && !isTerminal(run.data.state);
  const onRunEvent = useCallback(
    (event: SseEvent) => {
      if (!runId) return;
      if (["run.state", "task.state", "attempt.state", "end"].includes(event.event)) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.run(runId) });
      }
    },
    [queryClient, runId],
  );
  useSse(runId && (runLive || run.isPending) ? runEventsPath(runId) : null, onRunEvent);
  const runStates = useMemo(() => {
    const map = new Map<string, string>();
    // pulado por ramo (S4-08) aparece esmaecido no desenho, diferente do pulado por falha
    for (const task of run.data?.tasks ?? []) map.set(task.task_id, task.branch_skipped ? BRANCH_SKIPPED : task.state);
    return map;
  }, [run.data]);
  const selectedRunTask = run.data?.tasks?.find((task) => task.task_id === selected) ?? null;

  const startRun = () => {
    const name = savedName ?? pipeline?.name;
    if (!name) return;
    if (dirty) {
      setNotice({ kind: "error", text: t("builder.run.needsSave") });
      return;
    }
    setNotice(null);
    createRun.mutate(
      { pipeline: name, trigger: "manual" },
      {
        onSuccess: (created) => {
          setRunId(created.id);
          setNotice({ kind: "ok", text: t("builder.run.started") });
        },
        onError: (error) =>
          setNotice({
            kind: "error",
            text: t("builder.run.failed", { message: describeError(error) }),
          }),
      },
    );
  };

  // ------------------------------------------------------------ teclado (DoR-8, S3-14)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const mod = e.ctrlKey || e.metaKey;
      if (!mod) return;
      const key = e.key.toLowerCase();
      if (key === "s") {
        e.preventDefault();
        void save();
        return;
      }
      if (isEditableTarget(e.target)) return; // dentro do editor e dos campos, o desfazer é o deles
      if (key === "z" && !e.shiftKey) {
        e.preventDefault();
        act({ type: "undo" });
      } else if (key === "y" || (key === "z" && e.shiftKey)) {
        e.preventDefault();
        act({ type: "redo" });
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [act, save]);

  // ------------------------------------------------------------ sair com mudanças não salvas (DoR-8)
  useEffect(() => {
    if (!dirty) return;
    const onBeforeUnload = (e: BeforeUnloadEvent) => {
      if (bypassGuard.current) return;
      e.preventDefault();
      e.returnValue = "";
    };
    const onClick = (e: MouseEvent) => {
      if (bypassGuard.current || e.defaultPrevented || e.button !== 0) return;
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const anchor = e.target instanceof Element ? e.target.closest("a[href]") : null;
      if (!(anchor instanceof HTMLAnchorElement) || anchor.target === "_blank" || anchor.hasAttribute("download")) {
        return;
      }
      const url = new URL(anchor.href, window.location.href);
      if (url.origin !== window.location.origin) return;
      e.preventDefault();
      e.stopPropagation();
      setLeaveTo(`${url.pathname}${url.search}${url.hash}`);
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    document.addEventListener("click", onClick, true);
    return () => {
      window.removeEventListener("beforeunload", onBeforeUnload);
      document.removeEventListener("click", onClick, true);
    };
  }, [dirty]);

  const onConnect = useCallback(
    (source: string, target: string, param: string) => act({ type: "connect", source, target, param }),
    [act],
  );
  const onReject = useCallback((message: string) => setNotice({ kind: "error", text: message }), []);
  const onSelect = useCallback((id: string) => setSelected(id), []);

  const name = savedName ?? pipeline?.name ?? null;
  const title =
    mode === "new" && !savedName
      ? t("builder.title.new")
      : readOnly
        ? t("builder.title.readonly", { name: name ?? "" })
        : t("builder.title.edit", { name: name ?? "" });
  const size = selectedBlock ? byteSize(selectedBlock.source) : 0;

  return (
    <div className="builder" data-testid="builder" data-mode={mode} data-dirty={dirty ? "true" : "false"}>
      <PageHeader
        eyebrow={
          <Link to="/pipelines" className="muted">
            {t("nav.pipelines")}
          </Link>
        }
        title={title}
        actions={
          <div className="builder-toolbar" role="toolbar" aria-label={t("builder.toolbar.label")}>
            {!readOnly && (
              <>
                <button
                  type="button"
                  className="btn"
                  disabled={state.past.length === 0}
                  title={t("builder.toolbar.undoHint")}
                  aria-keyshortcuts="Control+Z"
                  data-testid="builder-undo"
                  onClick={() => act({ type: "undo" })}
                >
                  {t("builder.toolbar.undo")}
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={state.future.length === 0}
                  title={t("builder.toolbar.redoHint")}
                  aria-keyshortcuts="Control+Y"
                  data-testid="builder-redo"
                  onClick={() => act({ type: "redo" })}
                >
                  {t("builder.toolbar.redo")}
                </button>
                <span className={`builder-status ${dirty ? "dirty" : ""}`} data-testid="builder-dirty">
                  {dirty ? t("builder.toolbar.unsaved") : t("builder.toolbar.saved")}
                </span>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={saving}
                  aria-keyshortcuts="Control+S"
                  data-testid="builder-save"
                  onClick={() => void save()}
                >
                  {saving ? t("builder.toolbar.saving") : t("builder.toolbar.save")}
                </button>
              </>
            )}
            {name && (
              <button
                type="button"
                className="btn"
                disabled={createRun.isPending || dirty || runLive}
                title={dirty ? t("builder.run.needsSave") : undefined}
                data-testid="builder-run"
                onClick={startRun}
              >
                {createRun.isPending ? t("builder.toolbar.running") : t("builder.toolbar.run")}
              </button>
            )}
            {name && latestVersion && (
              <button type="button" className="btn" data-testid="builder-export" onClick={() => setExporting(true)}>
                {t("builder.toolbar.export")}
              </button>
            )}
            {name && (
              <Link to={`/pipelines/${encodeURIComponent(name)}`} className="btn btn-ghost">
                {t("builder.toolbar.openDetail")}
              </Link>
            )}
          </div>
        }
      />

      {notice && (
        <p
          className={notice.kind === "ok" ? "notice notice-ok" : "notice notice-error"}
          role={notice.kind === "ok" ? "status" : "alert"}
          data-testid="builder-notice"
        >
          {notice.text}
        </p>
      )}

      {readOnly && (
        <p className="notice notice-info" data-testid="readonly-banner">
          {t("builder.readonly.banner", { path: pipeline?.source_path ?? "—" })}
        </p>
      )}

      <fieldset className="card builder-meta" disabled={readOnly}>
        <div className="field">
          <label htmlFor={ids.name}>{t("builder.meta.name")}</label>
          <input
            id={ids.name}
            value={draft.name}
            disabled={!!savedName}
            spellCheck={false}
            data-testid="meta-name"
            aria-describedby={`${ids.name}-hint`}
            onChange={(e) => act({ type: "meta", patch: { name: e.target.value } })}
          />
          <small id={`${ids.name}-hint`} className="muted">
            {t("builder.meta.nameHint")}
          </small>
        </div>
        <div className="field">
          <label htmlFor={ids.description}>{t("builder.meta.description")}</label>
          <input
            id={ids.description}
            value={draft.description}
            data-testid="meta-description"
            onChange={(e) => act({ type: "meta", patch: { description: e.target.value } })}
          />
        </div>
        <div className="field">
          <label htmlFor={ids.schedule}>{t("builder.meta.schedule")}</label>
          <input
            id={ids.schedule}
            value={draft.schedule}
            placeholder="0 6 * * *"
            spellCheck={false}
            data-testid="meta-schedule"
            aria-describedby={`${ids.schedule}-hint`}
            onChange={(e) => act({ type: "meta", patch: { schedule: e.target.value } })}
          />
          <small id={`${ids.schedule}-hint`} className="muted">
            {t("builder.meta.scheduleHint")}
          </small>
        </div>
      </fieldset>

      <div className={`builder-grid${readOnly ? " no-palette" : ""}`}>
        {!readOnly && <Palette onAdd={(type) => act({ type: "add", blockType: type })} disabled={readOnly} />}

        <section className="builder-main">
          <BuilderCanvas
            draft={draft}
            selected={selected}
            onSelect={onSelect}
            onConnect={onConnect}
            onReject={onReject}
            readOnly={readOnly}
            problems={problemCounts}
            runStates={runId ? runStates : undefined}
          />
          {!readOnly && <p className="muted small">{t("builder.canvas.hint")}</p>}
        </section>
      </div>

      <div className="builder-lower">
        <div className="card builder-code" data-testid="builder-code">
          <div className="builder-code-head">
            <h3>{selectedBlock ? t("builder.code.title", { block: selectedBlock.id }) : t("builder.code.none")}</h3>
            {selectedBlock && !readOnly && selectedBlock.type !== "container" && (
              <span className={size > MAX_BLOCK_BYTES ? "field-error small" : "muted small"}>
                {t("builder.code.size", {
                  kb: (size / 1024).toFixed(1).replace(".", ","),
                  limit: MAX_BLOCK_BYTES / 1024,
                })}
              </span>
            )}
          </div>
          {selectedBlock?.type === "container" ? (
            <p className="muted">{t("builder.code.container")}</p>
          ) : selectedBlock && readOnly ? (
            readOnlySource?.source != null ? (
              <>
                {readOnlyAttempt && (
                  <p className="notice notice-error" role="alert" data-testid="readonly-attempt">
                    {t("builder.readonly.attempt")}
                  </p>
                )}
                {readOnlySource.path && (
                  <p className="muted small">
                    {t("builder.code.readonlyHint", {
                      path: readOnlySource.path,
                    })}
                  </p>
                )}
                <Suspense fallback={<Loading label={t("builder.editorLoading")} />}>
                  <CodeEditor
                    path={`leitura/${pipeline?.name ?? ""}/${selectedBlock.id}.py`}
                    value={readOnlySource.source}
                    readOnly
                    readOnlyMessage={t("builder.readonly.attempt")}
                    onReadOnlyAttempt={() => setReadOnlyAttempt(true)}
                    label={t("builder.code.title", { block: selectedBlock.id })}
                  />
                </Suspense>
              </>
            ) : code.isPending ? (
              <Loading />
            ) : (
              <p className="field-error">
                {t("builder.code.unavailable", {
                  message: readOnlySource?.error ?? (code.error ? describeError(code.error) : "—"),
                })}
              </p>
            )
          ) : selectedBlock ? (
            <Suspense fallback={<Loading label={t("builder.editorLoading")} />}>
              <CodeEditor
                path={`bloco/${selectedBlock.id}.py`}
                value={selectedBlock.source}
                markers={markers}
                label={t("builder.code.title", { block: selectedBlock.id })}
                onChange={(source) => act({ type: "code", id: selectedBlock.id, source })}
              />
            </Suspense>
          ) : (
            <p className="muted">{t("builder.code.none")}</p>
          )}
        </div>

        <aside className="builder-props card" aria-label={t("builder.props.title")}>
          <h3>{t("builder.props.title")}</h3>
          {draft.blocks.length > 0 && (
            <div className="field">
              <label htmlFor="builder-block-select">{t("builder.props.selectBlock")}</label>
              <select
                id="builder-block-select"
                value={selected ?? ""}
                data-testid="block-select"
                onChange={(e) => setSelected(e.target.value || null)}
              >
                <option value="">—</option>
                {draft.blocks.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.id}
                  </option>
                ))}
              </select>
            </div>
          )}
          {selectedBlock ? (
            <BlockProperties
              key={selectedBlock.id}
              draft={draft}
              block={selectedBlock}
              dispatch={act}
              readOnly={readOnly}
            />
          ) : (
            <p className="muted">{t("builder.props.none")}</p>
          )}
        </aside>
      </div>

      {!readOnly && (
        <ProblemsPanel
          panelRef={problemsRef}
          problems={problems}
          server={server}
          saveDetails={saveDetails}
          onSelect={setSelected}
        />
      )}

      {runId && (
        <div className="card builder-run" data-testid="builder-run-panel">
          <div className="builder-code-head">
            <h3>{t("builder.run.title", { id: shortId(runId) })}</h3>
            {run.data && <StateBadge state={run.data.state} testId="builder-run-state" />}
            <Link to={`/runs/${encodeURIComponent(runId)}`} className="btn btn-ghost btn-sm">
              {t("builder.run.open")}
            </Link>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => setRunId(null)}>
              {t("builder.run.close")}
            </button>
          </div>
          {run.data?.error && <p className="field-error">{run.data.error}</p>}
          {selectedRunTask && selectedRunTask.current_attempt > 0 && (
            <LogViewer
              key={`${runId}:${selectedRunTask.task_id}:${selectedRunTask.current_attempt}`}
              runId={runId}
              task={selectedRunTask}
              attempt={selectedRunTask.current_attempt}
              live={runLive}
            />
          )}
        </div>
      )}

      {name && latestVersion && <VersionsCard key={latestVersion} name={name} />}

      {exporting && name && latestVersion && (
        <ExportDialog name={name} version={latestVersion} onClose={() => setExporting(false)} />
      )}

      {leaveTo && (
        <ConfirmDialog
          title={t("builder.leave.title")}
          confirmLabel={t("builder.leave.confirm")}
          dismissLabel={t("builder.leave.dismiss")}
          danger
          testId="leave-dialog"
          onDismiss={() => setLeaveTo(null)}
          onConfirm={() => {
            bypassGuard.current = true;
            const to = leaveTo;
            setLeaveTo(null);
            navigate(to);
          }}
        >
          <p>{t("builder.leave.body")}</p>
        </ConfirmDialog>
      )}
    </div>
  );
}

interface ProblemsProps {
  problems: Problem[];
  server: ServerCheck;
  saveDetails: ValidationDetail[];
  onSelect: (id: string) => void;
  panelRef: Ref<HTMLDivElement>;
}

/** Lista de problemas (S3-06) e o resultado da conferência no servidor (S3-07). */
function ProblemsPanel({ problems, server, saveDetails, onSelect, panelRef }: ProblemsProps) {
  const remote = server.status === "error" ? server.details : saveDetails;
  const remoteMessage = server.status === "error" && remote.length === 0 ? server.message : null;
  const item = (block: string | null | undefined, message: string, key: string) => (
    <li key={key}>
      {block ? (
        <button
          type="button"
          className="link-button"
          title={t("builder.problems.goTo", { block })}
          onClick={() => onSelect(block)}
        >
          {message}
        </button>
      ) : (
        message
      )}
    </li>
  );
  return (
    <div
      className="card builder-problems"
      ref={panelRef}
      tabIndex={-1}
      data-testid="builder-problems"
      aria-live="polite"
    >
      <h3>{t("builder.problems.title")}</h3>
      {problems.length === 0 && remote.length === 0 && !remoteMessage ? (
        <p className="muted" data-testid="problems-ok">
          {server.status === "checking"
            ? t("builder.problems.checking")
            : server.status === "ok"
              ? t("builder.problems.serverOk")
              : t("builder.problems.ok")}
        </p>
      ) : (
        <ul className="problems-list" data-testid="problems-list">
          {problems.map((p, i) => item(p.block, p.message, `c${i}`))}
          {remote.map((d, i) => item(d.task, d.message, `s${i}`))}
          {remoteMessage && item(null, remoteMessage, "s-msg")}
        </ul>
      )}
    </div>
  );
}
