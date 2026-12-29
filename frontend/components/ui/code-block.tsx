"use client"

import * as React from "react"
import { Check, Copy, Terminal } from "lucide-react"
import { cn } from "@/lib/utils"

type CodeBlockProps = React.ComponentProps<"pre"> & {
  code: string
  language?: string
  title?: string
  showCopy?: boolean
}

function CodeBlock({
  code,
  language,
  title,
  showCopy = true,
  className,
  ...props
}: CodeBlockProps) {
  const [copied, setCopied] = React.useState(false)
  const [copyError, setCopyError] = React.useState(false)
  const isEmpty = !code || code.trim().length === 0

  async function handleCopy() {
    if (isEmpty) return
    setCopyError(false)
    try {
      await navigator.clipboard.writeText(code)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 2000)
    } catch {
      setCopyError(true)
    }
  }

  return (
    <div
      data-slot="code-block-shell"
      className="overflow-hidden rounded-xl border border-border bg-card shadow-xs"
    >
      <div className="flex items-center justify-between gap-2 border-b border-border bg-surface-muted px-3 py-2">
        <div className="flex min-w-0 items-center gap-2">
          <Terminal aria-hidden="true" className="size-3.5 shrink-0 text-muted-foreground" />
          <span className="truncate text-xs font-medium text-muted-foreground">
            {title ?? (language ? language.toUpperCase() : "Output")}
          </span>
        </div>
        {showCopy && (
          <button
            type="button"
            disabled={isEmpty}
            onClick={() => void handleCopy()}
            aria-label={copied ? "Copied to clipboard" : copyError ? "Copy failed" : "Copy output"}
            className={cn(
              "inline-flex h-6 shrink-0 items-center gap-1 rounded-xs border border-border bg-card px-2 text-[11px] font-medium text-muted-foreground transition-[background-color,border-color,color] duration-150 outline-none hover:border-border-strong hover:bg-muted hover:text-foreground focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50",
              copyError && "border-destructive text-destructive"
            )}
          >
            {copied ? (
              <>
                <Check className="size-3" />
                <span>Copied</span>
              </>
            ) : copyError ? (
              <span>Copy failed</span>
            ) : (
              <>
                <Copy className="size-3" />
                <span>Copy</span>
              </>
            )}
          </button>
        )}
      </div>
      <pre
        data-slot="code-block"
        tabIndex={0}
        className={cn(
          "overflow-x-auto bg-card p-4 text-sm text-foreground outline-none focus-visible:ring-[3px] focus-visible:ring-inset focus-visible:ring-ring/50",
          className
        )}
        {...props}
      >
        <code data-language={language} className="font-mono whitespace-pre tabular-nums">
          {isEmpty ? "No output available." : code}
        </code>
      </pre>
    </div>
  )
}

export { CodeBlock }
