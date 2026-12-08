import { useEffect, useId, useState, type Dispatch } from "react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { t, typeLabel } from "../i18n";
import { taskTypeStyle } from "../graph/taskTypes";
import { BlockIcon } from "./BlockIcon";
import { blockPortsFor } from "./builderGraph";
import type { BuilderAction } from "./history";
import {
  BLOCK_NAME_RE,
  directDependents,
  formatParamValue,
  parseParamValue,
  reducedAfter,
  WAIT_DEFAULT_INTERVAL_S,
  WAIT_DEFAULT_MAX_S,
  type Block,
  type PipelineDraft,
} from "./model";
import { wouldCycle } from "./validate";

interface Props {
  draft: PipelineDraft;
  block: Block;
  dispatch: Dispatch<BuilderAction>;
  readOnly: boolean;
}

function envToText(env: Record<string, string> | undefined): string {
  return Object.entries(env ?? {})
    .map(([k, v]) => `${k}=${v}`)
    .join("\n");
}

function textToEnv(text: string): Record<string, string> {
  const env: Record<string, string> = {};
  for (const line of text.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    const eq = trimmed.indexOf("=");
    if (eq <= 0) continue;
    env[trimmed.slice(0, eq).trim()] = trimmed.slice(eq + 1);
  }
  return env;
}

/** Campo de nome: só aplica (e renomeia código e ligações) ao sair do campo ou com Enter. */
function NameField({ draft, block, dispatch, readOnly }: Props) {
  const [value, setValue] = useState(block.id);
  const id = useId();
  useEffect(() => setValue(block.id), [block.id]);
  const taken = value !== block.id && draft.blocks.some((b) => b.id === value);
  const invalid = !BLOCK_NAME_RE.test(value);
  const error = invalid ? t("builder.props.nameInvalid") : taken ? t("builder.props.nameTaken") : null;
  const commit = () => {
    if (error) return;
    if (value !== block.id) dispatch({ type: "rename", id: block.id, to: value });
  };
  return (
    <div className="field">
      <label htmlFor={id}>{t("builder.props.name")}</label>
      <input
        id={id}
        value={value}
        disabled={readOnly}
        spellCheck={false}
        data-testid="prop-name"
        aria-invalid={error ? true : undefined}
        aria-describedby={`${id}-hint`}
        onChange={(e) => setValue(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            commit();
          } else if (e.key === "Escape") setValue(block.id);
        }}
      />
      <small id={`${id}-hint`} className={error ? "field-error" : "muted"} role={error ? "alert" : undefined}>
        {error ?? t("builder.props.nameHint")}
      </small>
    </div>
  );
}

/** Valor literal de um parâmetro: aplicado enquanto se digita (vira um passo só no desfazer). */
function ValueField({
  block,
  param,
  dispatch,
  readOnly,
}: {
  block: Block;
  param: string;
  dispatch: Dispatch<BuilderAction>;
  readOnly: boolean;
}) {
  const current = block.params[param];
  const [text, setText] = useState(current === undefined ? "" : formatParamValue(current));
  const id = useId();
  useEffect(() => {
    if (current === undefined) return;
    if (formatParamValue(parseParamValue(text)) !== formatParamValue(current)) setText(formatParamValue(current));
    // só quando o valor muda por fora (desfazer, refazer)
  }, [current]);
  return (
    <div className="field field-inline">
      <label htmlFor={id} className="sr-only">
        {t("builder.props.valueLabel", { param })}
      </label>
      <input
        id={id}
        value={text}
        disabled={readOnly}
        spellCheck={false}
        data-testid={`prop-value-${param}`}
        onChange={(e) => {
          setText(e.target.value);
          dispatch({ type: "param", id: block.id, name: param, value: parseParamValue(e.target.value) });
        }}
      />
    </div>
  );
}

function PortsSection({ draft, block, dispatch, readOnly }: Props) {
  const { ports, unread } = blockPortsFor(block);
  const portNames = new Set(ports.filter((p) => !p.orphan).map((p) => p.name));
  const orphanParams = Object.keys(block.params).filter((p) => !portNames.has(p));
  const others = draft.blocks.filter((b) => b.id !== block.id);
  return (
    <fieldset className="props-group" data-testid="prop-ports">
      <legend>{t("builder.props.ports")}</legend>
      {unread && <p className="muted small">{t("builder.props.portsUnread")}</p>}
      {!unread && ports.length === 0 && <p className="muted small">{t("builder.props.portsNone")}</p>}
      {ports.map((port) => {
        if (port.orphan) {
          return (
            <div key={port.name} className="prop-port orphan" data-testid={`prop-port-${port.name}`}>
              <span>{t("builder.props.orphan", { param: port.name })}</span>
              <button
                type="button"
                className="btn btn-sm"
                disabled={readOnly}
                onClick={() => dispatch({ type: "disconnect", target: block.id, param: port.name })}
              >
                {t("builder.props.orphanRemove")}
              </button>
            </div>
          );
        }
        const linked = block.inputs[port.name];
        const choice = linked ? `block:${linked}` : port.name in block.params ? "value" : "";
        const selectId = `port-${block.id}-${port.name}`;
        return (
          <div key={port.name} className="prop-port" data-testid={`prop-port-${port.name}`}>
            <label htmlFor={selectId} className="prop-port-name">
              <code>{port.name}</code>
            </label>
            <select
              id={selectId}
              value={choice}
              disabled={readOnly}
              aria-label={t("builder.props.portSource", { param: port.name })}
              data-testid={`prop-source-${port.name}`}
              onChange={(e) => {
                const next = e.target.value;
                if (next.startsWith("block:")) {
                  dispatch({ type: "connect", source: next.slice(6), target: block.id, param: port.name });
                } else if (next === "value") {
                  dispatch({ type: "param", id: block.id, name: port.name, value: "" });
                } else {
                  if (linked) dispatch({ type: "disconnect", target: block.id, param: port.name });
                  if (port.name in block.params) dispatch({ type: "unparam", id: block.id, name: port.name });
                }
              }}
            >
              <option value="">{port.hasDefault ? t("builder.props.portDefault") : t("builder.props.portNone")}</option>
              <option value="value">{t("builder.props.portValue")}</option>
              {others.map((other) => {
                const blocked = other.id !== linked && wouldCycle(draft.blocks, other.id, block.id);
                return (
                  <option key={other.id} value={`block:${other.id}`} disabled={blocked}>
                    {t("builder.props.portFromBlock", { block: other.id })}
                  </option>
                );
              })}
            </select>
            {choice === "value" && (
              <ValueField block={block} param={port.name} dispatch={dispatch} readOnly={readOnly} />
            )}
          </div>
        );
      })}
      {orphanParams.map((param) => (
        <div key={`p-${param}`} className="prop-port orphan" data-testid={`prop-port-${param}`}>
          <span>{t("builder.props.orphan", { param })}</span>
          <button
            type="button"
            className="btn btn-sm"
            disabled={readOnly}
            onClick={() => dispatch({ type: "unparam", id: block.id, name: param })}
          >
            {t("builder.props.orphanRemove")}
          </button>
        </div>
      ))}
      {ports.some((p) => !p.orphan) && <small className="muted">{t("builder.props.valueHint")}</small>}
    </fieldset>
  );
}

function AfterSection({ draft, block, dispatch, readOnly }: Props) {
  const id = useId();
  const byId = new Map(draft.blocks.map((b) => [b.id, b]));
  const effective = new Set(reducedAfter(draft.blocks, block));
  const candidates = draft.blocks.filter(
    (b) => b.id !== block.id && !block.after.includes(b.id) && !wouldCycle(draft.blocks, b.id, block.id),
  );
  return (
    <fieldset className="props-group" data-testid="prop-after">
      <legend>{t("builder.props.after")}</legend>
      {block.after.length === 0 ? (
        <p className="muted small">{t("builder.props.afterNone")}</p>
      ) : (
        <ul className="after-list">
          {block.after.map((source) => {
            const gate = byId.get(source)?.type === "test";
            return (
              <li key={source} data-testid={`after-${source}`}>
                <code>{source}</code>
                {gate && (
                  <span className="chip chip-gate" title={t("builder.props.afterGateHint")}>
                    {t("builder.props.afterGate")}
                  </span>
                )}
                {!effective.has(source) && (
                  <span
                    className="chip"
                    title={t("builder.props.afterImpliedHint")}
                    data-testid={`after-implied-${source}`}
                  >
                    {t("builder.props.afterImplied")}
                  </span>
                )}
                <button
                  type="button"
                  className="btn btn-sm"
                  disabled={readOnly}
                  aria-label={t("builder.props.afterRemove", { block: source })}
                  title={t("builder.props.afterRemove", { block: source })}
                  data-testid={`after-remove-${source}`}
                  onClick={() => dispatch({ type: "removeAfter", target: block.id, source })}
                >
                  ×
                </button>
              </li>
            );
          })}
        </ul>
      )}
      {!readOnly && candidates.length > 0 && (
        <div className="field">
          <label htmlFor={id} className="sr-only">
            {t("builder.props.afterAdd")}
          </label>
          <select
            id={id}
            value=""
            data-testid="prop-after-add"
            onChange={(e) => {
              if (e.target.value) dispatch({ type: "addAfter", target: block.id, source: e.target.value });
            }}
          >
            <option value="">{t("builder.props.afterChoose")}</option>
            {candidates.map((b) => (
              <option key={b.id} value={b.id}>
                {b.id}
              </option>
            ))}
          </select>
        </div>
      )}
    </fieldset>
  );
}

/** Número inteiro positivo digitado, ou null se vazio/inválido. */
function positiveInt(text: string): number | null {
  const n = Number.parseInt(text, 10);
  return Number.isFinite(n) && n >= 1 ? n : null;
}

/** `wait` (S4-09): intervalo entre verificações e espera máxima; vazios = padrões do servidor. */
function WaitSection({ block, dispatch, readOnly }: Props) {
  const ids = { interval: useId(), max: useId(), hint: useId() };
  const wait = block.wait ?? null;
  function set(field: "interval_s" | "max_wait_s", text: string) {
    const value = positiveInt(text);
    const next = {
      interval_s: wait?.interval_s ?? WAIT_DEFAULT_INTERVAL_S,
      max_wait_s: wait?.max_wait_s ?? WAIT_DEFAULT_MAX_S,
      [field]: value ?? (field === "interval_s" ? WAIT_DEFAULT_INTERVAL_S : WAIT_DEFAULT_MAX_S),
    };
    const isDefault =
      value == null && next.interval_s === WAIT_DEFAULT_INTERVAL_S && next.max_wait_s === WAIT_DEFAULT_MAX_S;
    dispatch({ type: "props", id: block.id, patch: { wait: isDefault ? null : next } });
  }
  return (
    <fieldset className="props-group" data-testid="prop-wait">
      <legend>{t("builder.props.wait")}</legend>
      <div className="field-row">
        <div className="field">
          <label htmlFor={ids.interval}>{t("builder.props.waitInterval")}</label>
          <input
            id={ids.interval}
            type="number"
            min={1}
            step={1}
            value={wait?.interval_s ?? ""}
            placeholder={String(WAIT_DEFAULT_INTERVAL_S)}
            disabled={readOnly}
            aria-describedby={ids.hint}
            data-testid="prop-wait-interval"
            onChange={(e) => set("interval_s", e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor={ids.max}>{t("builder.props.waitMax")}</label>
          <input
            id={ids.max}
            type="number"
            min={1}
            step={1}
            value={wait?.max_wait_s ?? ""}
            placeholder={String(WAIT_DEFAULT_MAX_S)}
            disabled={readOnly}
            aria-describedby={ids.hint}
            data-testid="prop-wait-max"
            onChange={(e) => set("max_wait_s", e.target.value)}
          />
        </div>
      </div>
      <small id={ids.hint} className="muted">
        {t("builder.props.waitHint")}
      </small>
    </fieldset>
  );
}

/** `branch` (S4-08): blocos de cada caso quando a função devolve True/False. */
function BranchSection({ draft, block, dispatch, readOnly }: Props) {
  const deps = directDependents(draft.blocks, block.id);
  const branch = block.branch ?? { on_true: [], on_false: [] };
  function toggle(side: "on_true" | "on_false", id: string, checked: boolean) {
    const other = side === "on_true" ? "on_false" : "on_true";
    const next = {
      ...branch,
      [side]: checked ? [...branch[side].filter((x) => x !== id), id] : branch[side].filter((x) => x !== id),
      // um bloco fica num ramo só
      [other]: checked ? branch[other].filter((x) => x !== id) : branch[other],
    };
    const empty = next.on_true.length === 0 && next.on_false.length === 0;
    dispatch({ type: "props", id: block.id, patch: { branch: empty ? null : next } });
  }
  return (
    <fieldset className="props-group" data-testid="prop-branch">
      <legend>{t("builder.props.branch")}</legend>
      <p className="muted small">{t("builder.props.branchHint")}</p>
      {deps.length === 0 ? (
        <p className="muted small">{t("builder.props.branchNone")}</p>
      ) : (
        <table className="table table-compact branch-table">
          <thead>
            <tr>
              <th />
              <th>{t("builder.props.branchTrue")}</th>
              <th>{t("builder.props.branchFalse")}</th>
            </tr>
          </thead>
          <tbody>
            {deps.map((id) => (
              <tr key={id}>
                <td>
                  <code>{id}</code>
                </td>
                {(["on_true", "on_false"] as const).map((side) => (
                  <td key={side}>
                    <input
                      type="checkbox"
                      checked={branch[side].includes(id)}
                      disabled={readOnly}
                      aria-label={`${side === "on_true" ? t("builder.props.branchTrue") : t("builder.props.branchFalse")}: ${id}`}
                      data-testid={`prop-branch-${side === "on_true" ? "true" : "false"}-${id}`}
                      onChange={(e) => toggle(side, id, e.target.checked)}
                    />
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </fieldset>
  );
}

function RunSection({ block, dispatch, readOnly }: Props) {
  const ids = { retries: useId(), timeout: useId(), image: useId(), env: useId(), command: useId() };
  const container = block.type === "container";
  const docker = block.executor.kind === "docker";
  const env = block.executor.kind === "docker" ? (block.executor.env ?? {}) : {};
  const [envText, setEnvText] = useState(envToText(env));
  const envKey = JSON.stringify(env);
  useEffect(() => {
    if (JSON.stringify(textToEnv(envText)) !== envKey) setEnvText(envToText(JSON.parse(envKey)));
  }, [envKey]);
  const command = typeof block.params.command === "string" ? block.params.command : "";
  return (
    <fieldset className="props-group">
      <legend>{t("builder.props.executor")}</legend>
      {container ? (
        <p className="muted small">{t("builder.props.containerOnlyDocker")}</p>
      ) : block.executor.kind !== "local" && block.executor.kind !== "docker" ? (
        <p className="muted small" data-testid="prop-executor-plugin">
          {t("builder.props.executorPlugin", { kind: block.executor.kind })}
        </p>
      ) : (
        <div className="radio-row" role="radiogroup" aria-label={t("builder.props.executor")}>
          <label>
            <input
              type="radio"
              name={`executor-${block.id}`}
              checked={!docker}
              disabled={readOnly}
              data-testid="prop-executor-local"
              onChange={() => dispatch({ type: "props", id: block.id, patch: { executor: { kind: "local" } } })}
            />
            {t("builder.props.executorLocal")}
          </label>
          <label>
            <input
              type="radio"
              name={`executor-${block.id}`}
              checked={docker}
              disabled={readOnly}
              data-testid="prop-executor-docker"
              onChange={() =>
                dispatch({ type: "props", id: block.id, patch: { executor: { kind: "docker", image: "", env: {} } } })
              }
            />
            {t("builder.props.executorDocker")}
          </label>
        </div>
      )}
      {docker && (
        <>
          <div className="field">
            <label htmlFor={ids.image}>{t("builder.props.image")}</label>
            <input
              id={ids.image}
              value={block.executor.kind === "docker" ? block.executor.image : ""}
              disabled={readOnly}
              spellCheck={false}
              placeholder="python:3.12-slim"
              data-testid="prop-image"
              onChange={(e) =>
                dispatch({
                  type: "props",
                  id: block.id,
                  patch: {
                    executor: {
                      kind: "docker",
                      image: e.target.value,
                      env: block.executor.kind === "docker" ? (block.executor.env ?? {}) : {},
                    },
                  },
                })
              }
            />
          </div>
          <div className="field">
            <label htmlFor={ids.env}>{t("builder.props.env")}</label>
            <textarea
              id={ids.env}
              rows={2}
              value={envText}
              disabled={readOnly}
              spellCheck={false}
              data-testid="prop-env"
              aria-describedby={`${ids.env}-hint`}
              onChange={(e) => setEnvText(e.target.value)}
              onBlur={() => {
                if (block.executor.kind !== "docker") return;
                dispatch({
                  type: "props",
                  id: block.id,
                  patch: { executor: { kind: "docker", image: block.executor.image, env: textToEnv(envText) } },
                });
              }}
            />
            <small id={`${ids.env}-hint`} className="muted">
              {t("builder.props.envHint")}
            </small>
          </div>
        </>
      )}
      {container && (
        <div className="field">
          <label htmlFor={ids.command}>{t("builder.props.command")}</label>
          <input
            id={ids.command}
            value={command}
            disabled={readOnly}
            spellCheck={false}
            data-testid="prop-command"
            onChange={(e) => dispatch({ type: "param", id: block.id, name: "command", value: e.target.value })}
          />
        </div>
      )}
      <div className="field-row">
        <div className="field">
          <label htmlFor={ids.retries}>{t("builder.props.retries")}</label>
          <input
            id={ids.retries}
            type="number"
            min={0}
            step={1}
            value={block.retries}
            disabled={readOnly}
            data-testid="prop-retries"
            onChange={(e) => {
              const n = Number.parseInt(e.target.value, 10);
              dispatch({ type: "props", id: block.id, patch: { retries: Number.isFinite(n) && n >= 0 ? n : 0 } });
            }}
          />
        </div>
        <div className="field">
          <label htmlFor={ids.timeout}>{t("builder.props.timeout")}</label>
          <input
            id={ids.timeout}
            type="number"
            min={1}
            step={1}
            value={block.timeoutS ?? ""}
            placeholder="—"
            disabled={readOnly}
            data-testid="prop-timeout"
            aria-describedby={`${ids.timeout}-hint`}
            onChange={(e) => {
              const n = Number.parseInt(e.target.value, 10);
              dispatch({ type: "props", id: block.id, patch: { timeoutS: Number.isFinite(n) && n >= 1 ? n : null } });
            }}
          />
          <small id={`${ids.timeout}-hint`} className="muted">
            {t("builder.props.timeoutHint")}
          </small>
        </div>
      </div>
    </fieldset>
  );
}

/** Propriedades do bloco selecionado (S3-05). */
export function BlockProperties(props: Props) {
  const { block, dispatch, readOnly } = props;
  const [confirm, setConfirm] = useState(false);
  const style = taskTypeStyle(block.type);
  return (
    <div className="block-props" data-testid="block-props">
      <div className="block-props-type">
        <span className="block-node-icon" style={{ background: style.accent }}>
          <BlockIcon type={block.type} size={14} />
        </span>
        <span>
          {t("builder.props.type")}: <b>{typeLabel(block.type)}</b>
        </span>
      </div>
      {readOnly && <p className="muted small">{t("builder.props.readonly")}</p>}
      <NameField {...props} />
      {block.type !== "container" && <PortsSection {...props} />}
      <AfterSection {...props} />
      {block.type === "wait" && <WaitSection {...props} />}
      {block.type === "branch" && <BranchSection {...props} />}
      <RunSection {...props} />
      {!readOnly && (
        <button
          type="button"
          className="btn btn-danger-outline"
          data-testid="block-remove"
          onClick={() => setConfirm(true)}
        >
          {t("builder.props.remove")}
        </button>
      )}
      {confirm && (
        <ConfirmDialog
          title={t("builder.props.removeTitle", { block: block.id })}
          confirmLabel={t("builder.props.removeConfirm")}
          danger
          testId="block-remove-dialog"
          onDismiss={() => setConfirm(false)}
          onConfirm={() => {
            setConfirm(false);
            dispatch({ type: "remove", id: block.id });
          }}
        >
          <p>{t("builder.props.removeBody")}</p>
        </ConfirmDialog>
      )}
    </div>
  );
}
