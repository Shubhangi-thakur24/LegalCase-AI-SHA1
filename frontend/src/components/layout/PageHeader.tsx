import type { ElementType, ReactNode } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { cn } from "@/utils/cn";

/**
 * Page header pattern shared by every internal page:
 * eyebrow · serif title · one-line explanation · the relevant primary action.
 */
export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  meta,
  backTo,
  className,
}: {
  eyebrow?: string;
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  meta?: ReactNode;
  backTo?: { to: string; label: string };
  className?: string;
}) {
  return (
    <div className={cn("border-b border-line pb-6", className)}>
      {backTo && (
        <Link to={backTo.to} className="mb-4 inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-muted transition-colors hover:text-ink">
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden />
          {backTo.label}
        </Link>
      )}
      <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0 max-w-2xl">
          {eyebrow && <p className="eyebrow">{eyebrow}</p>}
          <h1 className="display mt-2 text-[1.85rem] sm:text-[2.25rem]">{title}</h1>
          {description && <p className="mt-2.5 max-w-xl text-[14.5px] leading-relaxed text-muted">{description}</p>}
          {meta && <div className="mt-3 flex flex-wrap items-center gap-2">{meta}</div>}
        </div>
        {actions && <div className="flex shrink-0 flex-wrap gap-3">{actions}</div>}
      </div>
    </div>
  );
}

/** Section heading inside a page — typography and a hairline, not a card. */
export function SectionTitle({
  title,
  description,
  action,
  as: Tag = "h2",
  className,
}: {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  as?: ElementType;
  className?: string;
}) {
  return (
    <div className={cn("flex items-end justify-between gap-4 border-b border-line pb-3", className)}>
      <div className="min-w-0">
        <Tag className="font-serif text-[1.3rem] font-medium leading-tight text-ink">{title}</Tag>
        {description && <p className="mt-1 text-[12.5px] leading-relaxed text-muted">{description}</p>}
      </div>
      {action}
    </div>
  );
}

/** Numbered editorial section (numeral · title | content) used for analysis and reports. */
export function NumberedSection({
  numeral,
  title,
  description,
  children,
  id,
}: {
  numeral: string;
  title: string;
  description?: ReactNode;
  children: ReactNode;
  id?: string;
}) {
  return (
    <section id={id} aria-labelledby={id ? `${id}-title` : undefined} className="grid gap-4 border-t border-line py-8 md:grid-cols-12 md:gap-8">
      <div className="md:col-span-3">
        <p className="font-serif text-[13px] italic text-brass">{numeral}</p>
        <h2 id={id ? `${id}-title` : undefined} className="mt-1 font-serif text-[1.35rem] font-medium leading-tight text-ink">
          {title}
        </h2>
        {description && <p className="mt-1.5 text-[12.5px] leading-relaxed text-muted">{description}</p>}
      </div>
      <div className="min-w-0 md:col-span-9">{children}</div>
    </section>
  );
}
