import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import {
  CorpusService,
  type CorpusPassagePublic,
  type SuggestionPublic,
} from "@/client"
import { Button } from "@/components/ui/button"
import { handleError } from "@/utils"

export function PassageReview({
  versionId,
  passage,
  suggestions,
  onClose,
  onApplied,
}: {
  versionId: string
  passage: CorpusPassagePublic
  suggestions: SuggestionPublic[]
  onClose: () => void
  onApplied: (versionId: string, sequence: number) => void
}) {
  const queryClient = useQueryClient()
  const [error, setError] = useState<string>()
  const mutation = useMutation({
    mutationFn: async ({ id, approve }: { id: string; approve: boolean }) =>
      (
        await CorpusService.decideSuggestion({
          path: { version_id: versionId, suggestion_id: id },
          body: { approve, expected_text: passage.text },
        })
      ).data,
    onMutate: () => setError(undefined),
    onSuccess: async (updated, { id }) => {
      queryClient.setQueryData<SuggestionPublic[]>(
        ["corpus", versionId, "suggestions"],
        (items) => items?.filter((item) => item.id !== id),
      )
      if (suggestions.length === 1) onClose()
      await queryClient.invalidateQueries({ queryKey: ["corpus"] })
      if (updated.id !== versionId) onApplied(updated.id, passage.sequence)
    },
    onError: (cause) => {
      handleError.call(setError, cause)
      void queryClient.invalidateQueries({ queryKey: ["corpus", versionId] })
    },
  })

  return (
    <section
      aria-label="段落校勘审核"
      className="mt-3 space-y-3 rounded-lg border bg-muted/30 p-4"
    >
      <div className="flex items-center justify-between gap-2">
        <h4 className="text-sm font-semibold">待审校勘</h4>
        <Button type="button" size="sm" variant="ghost" onClick={onClose}>
          收起
        </Button>
      </div>
      {suggestions.map((suggestion) => {
        const conflicts = suggestion.base_text !== passage.text
        return (
          <div
            key={suggestion.id}
            className="space-y-2 rounded-md border bg-background p-3 text-sm"
          >
            <p className="font-medium">
              {suggestion.author_name} · {suggestion.reason}
            </p>
            {conflicts && (
              <details className="text-amber-800 dark:text-amber-300">
                <summary className="cursor-pointer">
                  提交后该段已更新，查看提交时的原文
                </summary>
                <p className="mt-1 whitespace-pre-wrap">
                  {suggestion.base_text}
                </p>
              </details>
            )}
            <p className="text-xs font-medium text-muted-foreground">
              建议改为
            </p>
            <p className="whitespace-pre-wrap leading-relaxed">
              {suggestion.text}
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                size="sm"
                disabled={mutation.isPending}
                onClick={() =>
                  mutation.mutate({ id: suggestion.id, approve: true })
                }
              >
                {conflicts ? "采用此稿替换当前文字" : "同意并应用"}
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={mutation.isPending}
                onClick={() =>
                  mutation.mutate({ id: suggestion.id, approve: false })
                }
              >
                不同意
              </Button>
            </div>
          </div>
        )
      })}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </section>
  )
}
