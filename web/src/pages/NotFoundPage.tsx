import { Link } from "react-router-dom";
import { EmptyState } from "../components/ui";
import { t } from "../i18n";

export function NotFoundPage() {
  return (
    <EmptyState title={t("common.notFound")}>
      <Link to="/pipelines" className="btn btn-ghost">
        {t("common.goHome")}
      </Link>
    </EmptyState>
  );
}
