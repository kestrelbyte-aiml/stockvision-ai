export function SkeletonCard({ rows = 3 }: { rows?: number }) {
  return (
    <div className="rounded-xl bg-panel border border-borderSubtle p-4 space-y-2.5 animate-pulse">
      <div className="h-3.5 w-1/3 rounded bg-elevated" />
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className={`h-3 rounded bg-elevated/80 ${i === rows - 1 ? "w-2/3" : "w-full"}`}
        />
      ))}
    </div>
  );
}
