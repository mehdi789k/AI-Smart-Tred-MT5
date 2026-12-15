import { useEffect, useState } from "react";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";
import { apiFetch } from "../api/client";

type DataStatus = {
  is_connected?: boolean;
  last_sync?: string | null;
  bars?: number;
};

type Meta = {
  paper_only?: boolean;
  strategies?: number;
};

function useApi<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    apiFetch<T>(path)
      .then((payload) => {
        if (!alive) return;
        setData(payload);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!alive) return;
        setError(err instanceof Error ? err.message : "خطای نامشخص");
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [path, reload]);

  return { data, loading, error, retry: () => setReload((value) => value + 1) };
}

export default function Overview() {
  const status = useApi<DataStatus>("/data/status");
  const meta = useApi<Meta>("/meta");

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">نمای کلی</h1>
        <p className="text-sm text-slate-400">
          وضعیت داده، ریسک و محدودیتهای کاغذی پروژه.
        </p>
      </div>
      {status.loading || meta.loading ? <Loading /> : null}
      {status.error || meta.error ? (
        <ErrorState
          message={status.error ?? meta.error ?? "خطای نامشخص"}
          onRetry={status.retry}
        />
      ) : null}
      {status.data || meta.data ? (
        <div className="grid gap-4 md:grid-cols-2">
          <Card title="داده">
            {status.data ? (
              <ul className="space-y-1 text-sm text-slate-300">
                <li>
                  اتصال:{" "}
                  {status.data.is_connected === false
                    ? "قطع"
                    : status.data.is_connected === true
                      ? "متصل"
                      : "نامشخص"}
                </li>
                <li>آخرین sync: {status.data.last_sync ?? "—"}</li>
                <li>تعداد کندل: {status.data.bars ?? 0}</li>
              </ul>
            ) : (
              <EmptyState title="دادهی موجود نیست" />
            )}
          </Card>
          <Card title="سیستم">
            {meta.data ? (
              <ul className="space-y-1 text-sm text-slate-300">
                <li>حالت اجرا: {meta.data.paper_only ? "فقط کاغذی" : "ناشناخته"}</li>
                <li>استراتژیهای موجود: {meta.data.strategies ?? 0}</li>
              </ul>
            ) : (
              <EmptyState title="میتواند ارائه نشود" />
            )}
          </Card>
        </div>
      ) : null}
    </div>
  );
}