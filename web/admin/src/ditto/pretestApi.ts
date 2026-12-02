import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { api } from "../api";
import { adminSessionVersion } from "../auth";
import type { components } from "../api-types";
import { getLaunchId } from "./data-wire";

export type Launch = components["schemas"]["LaunchTest"];
export type Survey = components["schemas"]["LaunchSurvey"];
type Decision = components["schemas"]["LaunchDecisionRequest"];

export function usePretest() {
  const [params] = useSearchParams();
  const id = params.get("id") || getLaunchId();
  const path = `/admin/launch-tests/${encodeURIComponent(id ?? "")}`;
  const key = ["launch-test", id];
  const cache = useQueryClient();
  const query = useQuery({
    queryKey: key,
    queryFn: ({ signal }) => api.request<Launch>(path, { signal }),
    enabled: Boolean(id),
    retry: false,
  });
  const decision = useMutation({
    onMutate: adminSessionVersion,
    mutationFn: (body: Decision) => api.request<Launch>(`${path}/decision`, { body }),
    onSuccess: (launch, _body, session) => {
      if (session !== adminSessionVersion()) return;
      cache.setQueryData(["launch-test", launch.id], launch);
      void cache.invalidateQueries({ queryKey: ["launch-tests"] });
      void cache.invalidateQueries({ queryKey: ["dashboard"] });
    },
    // A timeout may occur after the server saved the decision. Read its current stage before retrying.
    onError: (_error, _body, session) => {
      if (session === adminSessionVersion()) return cache.invalidateQueries({ queryKey: key });
    },
    retry: false,
  });
  return { id, query, decision };
}
