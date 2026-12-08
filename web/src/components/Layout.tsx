import { Link, NavLink, Outlet } from "react-router-dom";
import { useActionTypes, useInfo } from "../api/queries";
import { clearToken } from "../auth/token";
import { executorStatusLabel, t } from "../i18n";

function Logo() {
  return (
    <svg className="logo" viewBox="0 0 32 32" width="26" height="26" aria-hidden="true">
      <rect width="32" height="32" rx="7" fill="#1f2937" />
      <circle cx="9" cy="16" r="3.2" fill="#60a5fa" />
      <circle cx="23" cy="9" r="3.2" fill="#a78bfa" />
      <circle cx="23" cy="23" r="3.2" fill="#34d399" />
      <path d="M12 15.2 20 10.2M12 16.8 20 21.8" stroke="#e5e7eb" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

function executorName(kind: string): string {
  if (kind === "local") return t("executor.local");
  if (kind === "docker") return t("executor.docker");
  return kind;
}

function ExecutorIndicator() {
  const info = useInfo();
  if (info.isPending) {
    return <span className="executors muted">{t("executor.loading")}</span>;
  }
  if (info.isError || !info.data) return null;
  return (
    <ul className="executors" aria-label="executores" data-testid="executors">
      {info.data.executors.map((ex) =>
        ex.status === "ready" ? (
          <li
            key={ex.kind}
            className={`executor executor-${ex.status}`}
            title={ex.message}
            data-testid={`executor-${ex.kind}`}
          >
            <span className="dot" aria-hidden="true" />
            <span className="executor-kind">{executorName(ex.kind)}</span>
            <span className="executor-status">{executorStatusLabel(ex.status)}</span>
          </li>
        ) : (
          // indisponível: o motivo (mensagem do doctor) abre com um clique, sem depender de passar o mouse
          <li key={ex.kind} className={`executor executor-${ex.status}`} data-testid={`executor-${ex.kind}`}>
            <details className="executor-details">
              <summary
                title={t("executor.reasonTitle", {
                  name: executorName(ex.kind),
                  status: executorStatusLabel(ex.status),
                })}
              >
                <span className="dot" aria-hidden="true" />
                <span className="executor-kind">{executorName(ex.kind)}</span>
                <span className="executor-status">{executorStatusLabel(ex.status)}</span>
              </summary>
              <div className="executor-reason" role="note" data-testid={`executor-reason-${ex.kind}`}>
                {ex.message}
              </div>
            </details>
          </li>
        ),
      )}
    </ul>
  );
}

function Footer() {
  const info = useInfo();
  return (
    <footer className="app-footer">
      <div className="container footer-inner">
        <span>
          {t("app.name")} · {t("app.tagline")}
        </span>
        <span className="muted" data-testid="footer-version">
          {info.data ? (
            <>
              {t("footer.version", { version: info.data.version })} · {t("footer.dataDir", { dir: info.data.data_dir })}
            </>
          ) : (
            t("footer.loading")
          )}
        </span>
      </div>
    </footer>
  );
}

export function Layout() {
  useActionTypes(); // rótulos, cores e ícones dos tipos de plugin em toda a interface
  return (
    <div className="app">
      <header className="app-header" data-testid="app-header">
        <div className="container header-inner">
          <Link to="/overview" className="brand">
            <Logo />
            <span className="brand-name">{t("app.name")}</span>
          </Link>
          <nav className="nav" aria-label="principal">
            <NavLink
              to="/overview"
              className={({ isActive }) => (isActive ? "active" : undefined)}
              data-testid="nav-overview"
            >
              {t("nav.overview")}
            </NavLink>
            <NavLink to="/pipelines" className={({ isActive }) => (isActive ? "active" : undefined)}>
              {t("nav.pipelines")}
            </NavLink>
            <NavLink to="/runs" className={({ isActive }) => (isActive ? "active" : undefined)}>
              {t("nav.runs")}
            </NavLink>
            <NavLink
              to="/system"
              className={({ isActive }) => (isActive ? "active" : undefined)}
              data-testid="nav-system"
            >
              {t("nav.system")}
            </NavLink>
          </nav>
          <div className="header-right">
            <ExecutorIndicator />
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => clearToken()}
              title={t("connect.disconnect")}
            >
              {t("connect.disconnect")}
            </button>
          </div>
        </div>
      </header>
      <main className="container app-main">
        <Outlet />
      </main>
      <Footer />
    </div>
  );
}
