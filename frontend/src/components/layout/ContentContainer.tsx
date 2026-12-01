import type { HTMLAttributes } from "react";
import { cn } from "@/utils/cn";

/** Consistent page width and gutters for every authenticated page. */
export function ContentContainer({ className, wide = false, ...rest }: HTMLAttributes<HTMLDivElement> & { wide?: boolean }) {
  return (
    <div
      className={cn("mx-auto w-full px-5 py-8 sm:px-8 lg:px-10 lg:py-10", wide ? "max-w-[1440px]" : "max-w-[1180px]", className)}
      {...rest}
    />
  );
}
