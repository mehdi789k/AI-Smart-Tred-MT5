import { EmptyState } from "../components/ui";

export default function Placeholder({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="text-sm text-slate-400">{description}</p>
      <EmptyState title="به زودی" detail="این صفحه در فاز بعدی پیاده میشود." />
    </div>
  );
}