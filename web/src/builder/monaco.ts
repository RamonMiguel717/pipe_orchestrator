/**
 * DoR-1: o Monaco vem do pacote `monaco-editor` instalado com a interface, nunca de um CDN.
 * Só o núcleo do editor e o realce de Python entram (sem os outros ~80 idiomas), e este arquivo só é
 * importado pelo editor do construtor, que é carregado sob demanda (ADR-0007).
 */
// textos do próprio editor (menus, busca, dicas) em pt-BR: precisa vir antes do editor
import "monaco-editor/nls/lang/pt-br";
import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/editor/editor.api";
import "monaco-editor/languages/definitions/python/register";
import EditorWorker from "monaco-editor/editor/editor.worker?worker";

(self as unknown as { MonacoEnvironment: { getWorker: () => Worker } }).MonacoEnvironment = {
  getWorker: () => new EditorWorker(),
};

loader.config({ monaco });

export { monaco };
