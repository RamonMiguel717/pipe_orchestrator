import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Loading } from "./components/ui";
import { t } from "./i18n";
import { NotFoundPage } from "./pages/NotFoundPage";
import { PipelineDetailPage } from "./pages/PipelineDetailPage";
import { PipelinesPage } from "./pages/PipelinesPage";
import { RunDetailPage } from "./pages/RunDetailPage";
import { RunsPage } from "./pages/RunsPage";
import { SystemPage } from "./pages/SystemPage";

// ADR-0007 / DoR-1: o construtor (e o Monaco dentro dele) só é baixado quando a rota abre
const BuilderPage = lazy(() => import("./builder/BuilderPage"));

function Builder() {
  return (
    <Suspense fallback={<Loading label={t("builder.loading")} />}>
      <BuilderPage />
    </Suspense>
  );
}

export function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/pipelines" replace />} />
        <Route path="/pipelines" element={<PipelinesPage />} />
        <Route path="/pipelines/:ref" element={<PipelineDetailPage />} />
        <Route path="/builder/new" element={<Builder />} />
        <Route path="/builder/:ref" element={<Builder />} />
        <Route path="/runs" element={<RunsPage />} />
        <Route path="/runs/:id" element={<RunDetailPage />} />
        <Route path="/system" element={<SystemPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
