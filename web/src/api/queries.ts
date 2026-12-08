import { useInfiniteQuery, useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { registerPluginTypes } from "../graph/pluginTypes";
import { api } from "./client";
import {
  isTerminal,
  type Page,
  type AlertRuleIn,
  type PipelineOut,
  type PipelinePatch,
  type RunOut,
  type ScheduleOut,
  type SchedulePatch,
  type TriggerIn,
} from "./types";

export interface RunFilters {
  pipeline?: string;
  state?: string;
  /** início do período (ISO; inclusivo) */
  since?: string;
  /** fim do período (ISO; exclusivo) */
  until?: string;
}

export const queryKeys = {
  info: ["info"] as const,
  pipelines: ["pipelines"] as const,
  pipeline: (ref: string) => ["pipelines", ref] as const,
  versions: (ref: string) => ["pipelines", ref, "versions"] as const,
  version: (ref: string, number: number) => ["pipelines", ref, "versions", number] as const,
  runsRoot: ["runs"] as const,
  lastRun: (pipeline: string) => ["runs", "last", pipeline] as const,
  recentRuns: (pipeline: string) => ["runs", "recent", pipeline] as const,
  runsList: (filters: RunFilters) =>
    ["runs", "list", filters.pipeline ?? "", filters.state ?? "", filters.since ?? "", filters.until ?? ""] as const,
  run: (id: string) => ["runs", "detail", id] as const,
  schedulesRoot: ["schedules"] as const,
  schedules: (pipelineId: string) => ["schedules", "list", pipelineId] as const,
  schedulePreview: (cron: string, timezone: string) => ["schedules", "preview", cron, timezone] as const,
  actionTypes: ["action-types"] as const,
  metricsRoot: ["metrics"] as const,
  overview: ["metrics", "overview"] as const,
  pipelineMetrics: (ref: string) => ["metrics", "pipeline", ref] as const,
  alertChannels: ["alert-channels"] as const,
  alerts: (ref: string) => ["alerts", ref] as const,
  runAlerts: (runId: string) => ["alerts", "run", runId] as const,
  triggers: (ref: string) => ["triggers", ref] as const,
  system: ["system"] as const,
  maintenance: ["system", "maintenance"] as const,
  doctor: ["system", "doctor"] as const,
};

/**
 * Releitura dos dados de pipeline que mudam com agendamentos (próximo disparo, contagem):
 * a lista e o detalhe, sem tocar nas versões/IR (imutáveis) que ficam sob a mesma raiz.
 */
export function invalidatePipelineSummaries(queryClient: QueryClient, refs: Array<string | null | undefined> = []) {
  void queryClient.invalidateQueries({ queryKey: queryKeys.pipelines, exact: true });
  for (const ref of new Set(refs.filter((r): r is string => !!r))) {
    void queryClient.invalidateQueries({ queryKey: queryKeys.pipeline(ref), exact: true });
  }
}

export function useInfo() {
  return useQuery({ queryKey: queryKeys.info, queryFn: api.info, staleTime: 15_000, refetchInterval: 30_000 });
}

export function usePipelines() {
  return useQuery({ queryKey: queryKeys.pipelines, queryFn: api.listPipelines });
}

export function usePipeline(ref: string) {
  return useQuery({ queryKey: queryKeys.pipeline(ref), queryFn: () => api.getPipeline(ref), enabled: !!ref });
}

export function useVersions(ref: string) {
  return useQuery({ queryKey: queryKeys.versions(ref), queryFn: () => api.listVersions(ref), enabled: !!ref });
}

export function useVersion(ref: string, number: number | null | undefined) {
  return useQuery({
    queryKey: queryKeys.version(ref, number ?? 0),
    queryFn: () => api.getVersion(ref, number as number),
    enabled: !!ref && number != null && number > 0,
    staleTime: Infinity, // uma versão da IR é imutável
  });
}

export function useLastRun(pipeline: string) {
  return useQuery({
    queryKey: queryKeys.lastRun(pipeline),
    queryFn: () => api.listRuns({ pipeline, limit: 1 }),
    select: (page: Page<RunOut>) => page.items[0] ?? null,
    refetchInterval: (query) => {
      const last = query.state.data?.items[0];
      return last && !isTerminal(last.state) ? 3000 : false;
    },
  });
}

export function useRecentRuns(pipeline: string, limit = 5) {
  return useQuery({
    queryKey: queryKeys.recentRuns(pipeline),
    queryFn: () => api.listRuns({ pipeline, limit }),
    enabled: !!pipeline,
  });
}

export function useRunsInfinite(filters: RunFilters, pageSize = 25) {
  return useInfiniteQuery({
    queryKey: queryKeys.runsList(filters),
    queryFn: ({ pageParam }) =>
      api.listRuns({
        pipeline: filters.pipeline,
        state: filters.state,
        since: filters.since,
        until: filters.until,
        limit: pageSize,
        after: pageParam,
      }),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage: Page<RunOut>) => lastPage.next_cursor ?? undefined,
  });
}

export function useRun(id: string) {
  return useQuery({
    queryKey: queryKeys.run(id),
    queryFn: () => api.getRun(id),
    enabled: !!id,
    // rede de segurança além do SSE: enquanto o run não termina, confere a cada 3 s
    refetchInterval: (query) => (isTerminal(query.state.data?.state) ? false : 3000),
  });
}

export function useCreateRun() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.createRun,
    onSuccess: (run) => {
      queryClient.setQueryData(queryKeys.run(run.id), run);
      void queryClient.invalidateQueries({ queryKey: queryKeys.runsRoot });
    },
  });
}

/** Cancela um run (S2-08). Depois do 202 o detalhe continua ao vivo até o estado final chegar. */
export function useCancelRun(runId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.cancelRun(runId),
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.run(runId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.runsRoot });
    },
  });
}

export function usePatchPipeline(ref: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: PipelinePatch) => api.patchPipeline(ref, body),
    onSuccess: (pipeline: PipelineOut) => {
      queryClient.setQueryData(queryKeys.pipeline(ref), pipeline);
      invalidatePipelineSummaries(queryClient);
    },
  });
}

// ------------------------------------------------------------------ operação (o menu do pipeorc-menu.cmd)
export function useSystem() {
  return useQuery({ queryKey: queryKeys.system, queryFn: api.system, refetchInterval: 15_000 });
}

/** Última operação de manutenção (parar, reiniciar, atualizar), com o registro dela. */
export function useMaintenance() {
  return useQuery({ queryKey: queryKeys.maintenance, queryFn: api.maintenance });
}

/** Diagnóstico sob demanda: leva alguns segundos (confere o Docker), então só roda quando pedido. */
export function useDoctor() {
  return useQuery({ queryKey: queryKeys.doctor, queryFn: api.doctor, enabled: false, retry: false, gcTime: Infinity });
}

export function useDoctorClean() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.doctorClean,
    onSuccess: () => void queryClient.refetchQueries({ queryKey: queryKeys.doctor }),
  });
}

export function useRegisterFile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.registerFile,
    // versões novas, agendamentos do código e "próximo disparo" mudam com o registro
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.pipelines });
      void queryClient.invalidateQueries({ queryKey: queryKeys.schedulesRoot });
    },
  });
}

export function useSystemAction() {
  return useMutation({ mutationFn: api.systemAction });
}

// ------------------------------------------------------------------ agendamentos (S2-01, S2-02)
export function useSchedules(pipelineId: string) {
  return useQuery({
    queryKey: queryKeys.schedules(pipelineId),
    queryFn: () => api.listSchedules(pipelineId),
    enabled: !!pipelineId,
    // os "próximos disparos" andam com o relógio: relê de tempos em tempos além dos eventos
    refetchInterval: 60_000,
  });
}

/** Prévia dos próximos disparos de um cron (valida a expressão no servidor, com mensagem em pt-BR). */
export function useSchedulePreview(cron: string, timezone: string) {
  const expr = cron.trim();
  const tz = timezone.trim() || "local";
  return useQuery({
    queryKey: queryKeys.schedulePreview(expr, tz),
    queryFn: ({ signal }) => api.previewSchedule(expr, tz, signal),
    enabled: expr !== "",
    retry: false,
    staleTime: 30_000,
  });
}

function replaceSchedule(list: ScheduleOut[] | undefined, schedule: ScheduleOut): ScheduleOut[] | undefined {
  if (!list) return list;
  return list.map((item) => (item.id === schedule.id ? schedule : item));
}

export function useCreateSchedule(pipelineRef: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: api.createSchedule,
    onSuccess: (schedule) => {
      queryClient.setQueryData<ScheduleOut[]>(queryKeys.schedules(schedule.pipeline_id), (list) =>
        list ? [...list.filter((item) => item.id !== schedule.id), schedule] : list,
      );
      void queryClient.invalidateQueries({ queryKey: queryKeys.schedules(schedule.pipeline_id) });
      invalidatePipelineSummaries(queryClient, [pipelineRef, schedule.pipeline_id, schedule.pipeline_name]);
    },
  });
}

export function useUpdateSchedule(pipelineRef: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: SchedulePatch }) => api.updateSchedule(id, patch),
    onSuccess: (schedule) => {
      queryClient.setQueryData<ScheduleOut[]>(queryKeys.schedules(schedule.pipeline_id), (list) =>
        replaceSchedule(list, schedule),
      );
      invalidatePipelineSummaries(queryClient, [pipelineRef, schedule.pipeline_id, schedule.pipeline_name]);
    },
  });
}

/** Exclui a pipeline; a lista, os runs e os agendamentos em cache deixam de valer. */
export function useDeletePipeline(pipelineRef: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.deletePipeline(pipelineRef),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: queryKeys.pipeline(pipelineRef) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.pipelines });
      void queryClient.invalidateQueries({ queryKey: queryKeys.runsRoot });
      void queryClient.invalidateQueries({ queryKey: queryKeys.schedulesRoot });
    },
  });
}

export function useDeleteSchedule(pipelineRef: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (schedule: ScheduleOut) => api.deleteSchedule(schedule.id),
    onSuccess: (_data, schedule) => {
      queryClient.setQueryData<ScheduleOut[]>(queryKeys.schedules(schedule.pipeline_id), (list) =>
        list?.filter((item) => item.id !== schedule.id),
      );
      invalidatePipelineSummaries(queryClient, [pipelineRef, schedule.pipeline_id, schedule.pipeline_name]);
    },
  });
}

export function useActionTypes() {
  return useQuery({
    queryKey: queryKeys.actionTypes,
    // o registro (rótulo, cor, ícone, modelo) é preenchido antes de a resposta chegar aos componentes
    queryFn: async () => {
      const types = await api.actionTypes();
      registerPluginTypes(types);
      return types;
    },
    staleTime: 60_000,
  });
}

export function useOverview() {
  return useQuery({ queryKey: queryKeys.overview, queryFn: () => api.overview(), refetchInterval: 30_000 });
}

export function usePipelineMetrics(ref: string) {
  return useQuery({
    queryKey: queryKeys.pipelineMetrics(ref),
    queryFn: () => api.pipelineMetrics(ref),
    enabled: !!ref,
  });
}

export function useAlertChannels() {
  return useQuery({ queryKey: queryKeys.alertChannels, queryFn: api.alertChannels, staleTime: 60_000 });
}

export function useAlerts(ref: string) {
  return useQuery({ queryKey: queryKeys.alerts(ref), queryFn: () => api.listAlerts(ref), enabled: !!ref });
}

export function useCreateAlert(ref: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: AlertRuleIn) => api.createAlert(ref, body),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: queryKeys.alerts(ref) }),
  });
}

export function useDeleteAlert(ref: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.deleteAlert(ref, id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: queryKeys.alerts(ref) }),
  });
}

export function useTestAlert() {
  return useMutation({ mutationFn: (id: string) => api.testAlert(id) });
}

export function useRunAlerts(runId: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.runAlerts(runId),
    queryFn: () => api.runAlerts(runId),
    enabled: !!runId && enabled,
  });
}

export function useTriggers(ref: string) {
  return useQuery({ queryKey: queryKeys.triggers(ref), queryFn: () => api.listTriggers(ref), enabled: !!ref });
}

export function useCreateTrigger(ref: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: TriggerIn) => api.createTrigger(ref, body),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: queryKeys.triggers(ref) }),
  });
}

export function useDeleteTrigger(ref: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.deleteTrigger(ref, id),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: queryKeys.triggers(ref) }),
  });
}
