import type { ComponentProps, ReactNode } from "react";
import { useId } from "react";

import { cn } from "@/lib/utils";

export const inputClass =
  "w-full rounded border border-hairline bg-surface px-3 py-2 text-body-md text-on-surface placeholder:text-on-surface-variant/70 transition-colors outline-none focus:border-primary focus:ring-1 focus:ring-primary aria-invalid:border-error aria-invalid:ring-error disabled:opacity-60";

export const selectClass =
  "w-full appearance-none rounded border border-hairline bg-surface bg-[length:16px] bg-[right_10px_center] bg-no-repeat py-2 pr-9 pl-3 text-body-md text-on-surface outline-none focus:border-primary focus:ring-1 focus:ring-primary bg-[url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23717974' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'><path d='m6 9 6 6 6-6'/></svg>\")]";

/** Label + control + error, as in the Stitch input-field component. */
export function FormField({
  label,
  error,
  hint,
  labelAction,
  icon,
  className,
  ...inputProps
}: ComponentProps<"input"> & {
  label: ReactNode;
  error?: string;
  hint?: ReactNode;
  labelAction?: ReactNode;
  icon?: ReactNode;
}) {
  const id = useId();
  const errorId = `${id}-error`;
  return (
    <div className={cn("flex w-full flex-col gap-1", className)}>
      <div className="flex items-center justify-between">
        <label htmlFor={id} className="text-label-lg text-on-surface">
          {label}
        </label>
        {labelAction}
      </div>
      <div className="relative flex items-center">
        {icon && (
          <span className="pointer-events-none absolute left-3 text-on-surface-variant [&_svg]:size-[18px]">
            {icon}
          </span>
        )}
        <input
          id={id}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          className={cn(inputClass, icon && "pl-10")}
          {...inputProps}
        />
      </div>
      {error ? (
        <p id={errorId} className="text-body-sm text-error">
          {error}
        </p>
      ) : (
        hint && <p className="text-body-sm text-on-surface-variant">{hint}</p>
      )}
    </div>
  );
}

/** Banner for a form-level error (e.g. wrong password, rate limited). */
export function FormError({ children }: { children?: ReactNode }) {
  if (!children) return null;
  return (
    <p
      role="alert"
      className="rounded border border-error/30 bg-error-container/40 px-3 py-2 text-body-sm text-on-error-container dark:text-error"
    >
      {children}
    </p>
  );
}
