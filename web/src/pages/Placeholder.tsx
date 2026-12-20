import { EmptyState } from "../components/ui";
import { useI18n } from "../i18n";

export default function Placeholder({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  const { tx } = useI18n();

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="text-sm text-slate-400">{description}</p>
      <EmptyState
        title={tx("به زودی", "Coming soon")}
        detail={tx(
          "این صفحه در فاز بعدی پیاده میشود.",
          "This page will be implemented in a later phase.",
        )}
      />
    </div>
  );
}