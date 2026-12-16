"use client";

import Link from "next/link";
import { type ReactNode, type Ref, useState } from "react";

export function HeadingLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      className="text-label-sm text-on-surface-variant transition-colors hover:text-on-surface"
    >
      {children}
    </Link>
  );
}

/** List panel whose last row is an inline quick-add form (Stitch Today lists). */
export function ListCard({ children, footer }: { children: ReactNode; footer: ReactNode }) {
  return (
    <div className="overflow-hidden rounded-lg border border-hairline bg-card">
      {children}
      <div className="border-t border-hairline">{footer}</div>
    </div>
  );
}

export function QuickAdd({
  placeholder,
  icon,
  onSubmit,
  inputRef,
}: {
  placeholder: string;
  icon: ReactNode;
  onSubmit: (value: string) => void;
  inputRef?: Ref<HTMLInputElement>;
}) {
  const [value, setValue] = useState("");
  return (
    <form
      className="flex items-center gap-3 bg-surface-container-low/40 px-4 py-2"
      onSubmit={(event) => {
        event.preventDefault();
        const trimmed = value.trim();
        if (!trimmed) return;
        onSubmit(trimmed);
        setValue("");
      }}
    >
      <span className="text-on-surface-variant [&_svg]:size-[18px]" aria-hidden>
        {icon}
      </span>
      <input
        ref={inputRef}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder={placeholder}
        aria-label={placeholder.replace("…", "")}
        maxLength={200}
        className="min-w-0 flex-1 bg-transparent p-1 text-body-md text-on-surface outline-none placeholder:text-on-surface-variant"
      />
      <button
        type="submit"
        disabled={!value.trim()}
        className="shrink-0 rounded px-3 py-1 text-label-sm text-primary transition-colors hover:bg-secondary-container/60 disabled:opacity-50"
      >
        Add
      </button>
    </form>
  );
}
