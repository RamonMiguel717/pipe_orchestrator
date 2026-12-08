import Editor, { type OnMount } from "@monaco-editor/react";
import { useEffect, useRef, useState } from "react";
import { t } from "../i18n";
import { monaco } from "./monaco";

export interface CodeMarker {
  line: number;
  message: string;
}

interface Props {
  /** Um modelo por bloco: cada bloco tem o próprio desfazer dentro do editor. */
  path: string;
  value: string;
  readOnly?: boolean;
  markers?: CodeMarker[];
  onChange?: (value: string) => void;
  height?: number;
  label: string;
  /** Explicação mostrada a quem tenta digitar num editor somente leitura (S3-10). */
  readOnlyMessage?: string;
  /** Chamado quando alguém tenta digitar, apagar ou colar no editor somente leitura. */
  onReadOnlyAttempt?: () => void;
}

type EditorInstance = Parameters<OnMount>[0];

/** Editor Monaco com realce de Python (S3-03), marcando as linhas com erro (S3-11). */
export default function CodeEditor({
  path,
  value,
  readOnly = false,
  markers = [],
  onChange,
  height = 300,
  label,
  readOnlyMessage,
  onReadOnlyAttempt,
}: Props) {
  const attempt = useRef(onReadOnlyAttempt);
  attempt.current = onReadOnlyAttempt;
  const editorRef = useRef<EditorInstance | null>(null);
  const [mounted, setMounted] = useState(false);

  // um modelo guardado para o mesmo caminho (bloco removido e criado de novo, renomeado e desfeito)
  // pode ter texto antigo: ao trocar de bloco, o texto da pipeline é o que vale
  useEffect(() => {
    const model = editorRef.current?.getModel();
    if (model && model.getValue() !== value) model.setValue(value);
    // só ao trocar de bloco; mudanças de texto chegam pelo próprio editor
  }, [path, mounted]);

  useEffect(() => {
    const model = editorRef.current?.getModel();
    if (!model) return;
    monaco.editor.setModelMarkers(
      model,
      "pipeorc",
      markers.map((m) => {
        const line = Math.min(Math.max(1, m.line), model.getLineCount());
        return {
          severity: monaco.MarkerSeverity.Error,
          message: m.message,
          startLineNumber: line,
          startColumn: 1,
          endLineNumber: line,
          endColumn: model.getLineMaxColumn(line),
        };
      }),
    );
  }, [markers, path, value, mounted]);

  return (
    <div className="code-editor" data-testid="code-editor" data-readonly={readOnly ? "true" : "false"}>
      <Editor
        path={path}
        value={value}
        language="python"
        height={height}
        loading={<span className="muted">{t("builder.editorLoading")}</span>}
        onMount={(editor) => {
          editor.onDidAttemptReadOnlyEdit(() => attempt.current?.());
          editorRef.current = editor;
          setMounted(true);
        }}
        onChange={(next) => {
          if (!readOnly && next !== undefined && onChange) onChange(next);
        }}
        options={{
          readOnly,
          ...(readOnlyMessage ? { readOnlyMessage: { value: readOnlyMessage } } : {}),
          minimap: { enabled: false },
          fontSize: 13,
          tabSize: 4,
          insertSpaces: true,
          scrollBeyondLastLine: false,
          automaticLayout: true,
          wordWrap: "on",
          ariaLabel: label,
          renderLineHighlight: "line",
          fixedOverflowWidgets: true,
        }}
      />
    </div>
  );
}
