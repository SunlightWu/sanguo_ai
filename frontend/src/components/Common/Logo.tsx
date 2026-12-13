import { Link } from "@tanstack/react-router"

import { cn } from "@/lib/utils"

interface LogoProps {
  variant?: "full" | "icon" | "responsive"
  className?: string
  iconClassName?: string
  asLink?: boolean
}

export function Logo({
  variant = "full",
  className,
  iconClassName,
  asLink = true,
}: LogoProps) {
  const content = (
    <span
      className={cn(
        "inline-flex items-center gap-2.5 whitespace-nowrap font-serif text-lg font-semibold tracking-wide",
        className,
      )}
    >
      <img
        src="/assets/images/sanguo-shiyu-mark.png"
        alt={variant === "full" ? "" : "三国·史域"}
        width={32}
        height={32}
        className={cn("size-8 shrink-0", iconClassName)}
      />
      {variant !== "icon" && (
        <span
          className={
            variant === "responsive"
              ? "group-data-[collapsible=icon]:hidden"
              : undefined
          }
        >
          三国·史域
        </span>
      )}
    </span>
  )

  return asLink ? (
    <Link to="/" aria-label="三国·史域工作台">
      {content}
    </Link>
  ) : (
    content
  )
}
