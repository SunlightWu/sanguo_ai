import { useQuery } from "@tanstack/react-query"
import { BookOpen } from "lucide-react"

import { type AskCitation, CorpusService } from "@/client"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"

export function CitationDialog({
  citation,
  onClose,
}: {
  citation: (AskCitation & { claim?: string }) | undefined
  onClose: () => void
}) {
  const { data, isError, isPending } = useQuery({
    queryKey: [
      "ask",
      "citation",
      citation?.source.version_id,
      citation?.source.passage_id,
    ],
    queryFn: async () => {
      if (!citation) throw new Error("Missing citation")
      return (
        await CorpusService.readCitation({
          path: {
            version_id: citation.source.version_id,
            passage_id: citation.source.passage_id,
          },
        })
      ).data
    },
    enabled: Boolean(citation),
  })
  const source = citation?.source
  const sourceText = data?.text ?? source?.text ?? ""
  const match = locateSentence(sourceText, citation?.claim ?? "")
  return (
    <Dialog
      open={Boolean(citation)}
      onOpenChange={(open) => {
        if (!open) onClose()
      }}
    >
      <DialogContent className="max-h-[80dvh] overflow-y-auto sm:max-w-2xl">
        {source && (
          <>
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <BookOpen
                  aria-hidden="true"
                  className="size-4 text-emerald-700 dark:text-emerald-400"
                />
                {source.chapter}
              </DialogTitle>
              <DialogDescription>
                {source.work} · 卷 {source.volume} ·{" "}
                {source.kind === "main_text" ? "陈寿正文" : "裴松之注"}
              </DialogDescription>
            </DialogHeader>
            {isPending && (
              <p role="status" className="text-sm text-muted-foreground">
                正在核对引用版本…
              </p>
            )}
            {isError && (
              <p role="status" className="text-sm text-muted-foreground">
                原文接口暂不可用，以下为回答生成时保留的引文。
              </p>
            )}
            {match && <p className="text-xs text-muted-foreground">黄色标记为按回答文字匹配定位的相关原句，请结合上下文核对。</p>}
            <p className="whitespace-pre-wrap break-words rounded-lg border bg-muted/30 p-4 font-serif leading-8">
              {match ? <>{sourceText.slice(0, match.start)}<mark className="rounded bg-amber-200/80 px-0.5 text-foreground dark:bg-amber-800/60">{sourceText.slice(match.start, match.end)}</mark>{sourceText.slice(match.end)}</> : sourceText}
            </p>
            <a
              href={`/corpus#corpus-${source.version_id}-${source.sequence}`}
              className="inline-flex w-fit text-sm font-medium text-emerald-700 underline underline-offset-4 hover:text-emerald-900 dark:text-emerald-300"
            >
              在史料库中查看这一段
            </a>
            <p className="break-all text-xs text-muted-foreground">
              史料版本 {source.version_id}
            </p>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}

function locateSentence(text: string, claim: string) {
  const tokens = [...new Set((claim.match(/[\u3400-\u9fff]{2,}/g) ?? []).flatMap((word) =>
    Array.from({ length: Math.max(0, word.length - 1) }, (_, index) => word.slice(index, index + 2)),
  ))]
  if (tokens.length < 2) return null
  const sentences = [...text.matchAll(/[^。！？；\n]+[。！？；]?/g)]
  let best: { start: number; end: number; score: number } | null = null
  for (const sentence of sentences) {
    const score = tokens.filter((token) => sentence[0].includes(token)).length
    if (score > (best?.score ?? 0)) best = { start: sentence.index, end: sentence.index + sentence[0].length, score }
  }
  return best && best.score >= Math.max(2, Math.ceil(tokens.length * 0.18)) ? best : null
}
