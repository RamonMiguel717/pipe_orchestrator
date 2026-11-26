import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import { isTerminal, type Page, type RunOut } from "./types";

export interface RunFilters {
  pipeline?: string;
  state?: string;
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
  runsList: (filters: RunFilters) => ["runs", "list", filters.pipeline ?? "", filters.state ?? ""] as const,
  run: (id: string) => ["runs", "detail", id] as const,
};

export function useInfo() {
  return useQuery({ queryKey: queryKeys.info, queryFn: api.info, staleTime: 30_000, refetchInterval: 60_000 });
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
      api.listRuns({ pipeline: filters.pipeline, state: filters.state, limit: pageSize, after: pageParam }),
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
