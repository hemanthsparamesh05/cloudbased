import { FlaskConical } from "lucide-react";

export function DemoNotice() {
  return (
    <div className="border-b border-amber-200/70 bg-amber-50 text-xs text-amber-950 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-100">
      <p className="mx-auto flex max-w-[1600px] items-center gap-2 px-4 py-2 lg:px-8">
        <FlaskConical className="h-3.5 w-3.5 shrink-0" aria-hidden />
        Prototype for demonstration. All patients, hospitals and claims are sample data.
      </p>
    </div>
  );
}
