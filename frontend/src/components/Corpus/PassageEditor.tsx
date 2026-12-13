import { useMutation, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"

import { type CorpusPassagePublic, CorpusService } from "@/client"
import { Button } from "@/components/ui/button"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"

export function PassageEditor({
  versionId,
  passage,
  onClose,
  onSaved,
  direct,
}: {
  versionId: string
  passage: CorpusPassagePublic
  onClose: () => void
  onSaved: (id: string, sequence: number) => void
  direct: boolean
}) {
  const queryClient = useQueryClient()
  const { showSuccessToast } = useCustomToast()
  const [baseText] = useState(passage.text)
  const [text, setText] = useState(baseText)
  const [reason, setReason] = useState("")
  const [error, setError] = useState<string>()
  const mutation = useMutation({
    mutationFn: async () =>
      (
        await CorpusService.correctPassage({
          path: { version_id: versionId, sequence: passage.sequence },
          body: {
            text: text.trim(),
            base_text: baseText,
            reason: reason.trim() || "管理员直接校勘",
          },
        })
      ).data,
    onSuccess: async (version) => {
      await queryClient.invalidateQueries({ queryKey: ["corpus"] })
      onSaved(version.id, passage.sequence)
      onClose()
      showSuccessToast(direct ? "校勘已保存" : "已提交段落审核")
    },
    onError: handleError.bind(setError),
  })
  const canSave = Boolean(
    (direct || reason.trim()) && text.trim() && text.trim() !== baseText,
  )

  return (
    <form
      className="grid gap-3 rounded-lg border border-emerald-700/25 bg-muted/30 p-4"
      onSubmit={(event) => {
        event.preventDefault()
        if (canSave && !mutation.isPending) mutation.mutate()
      }}
    >
      <details className="text-sm text-muted-foreground">
        <summary className="cursor-pointer">对照修改前的文字</summary>
        <p className="mt-2 whitespace-pre-wrap leading-relaxed">{baseText}</p>
      </details>
      <label className="grid gap-1 text-sm font-medium">
        {passage.kind === "pei_annotation" ? "校勘注文" : "校勘正文"}
        <textarea
          required
          rows={5}
          autoFocus
          className="rounded-md border bg-background p-2 font-serif leading-relaxed"
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      </label>
      <label className="grid gap-1 text-sm">
        {direct ? "修改原因（选填）" : "修改原因"}
        <input
          required={!direct}
          maxLength={1000}
          className="rounded-md border bg-background p-2"
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        />
      </label>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      <div className="flex gap-2">
        <Button
          type="submit"
          size="sm"
          disabled={!canSave || mutation.isPending}
        >
          {mutation.isPending ? "处理中…" : direct ? "保存修改" : "提交审核"}
        </Button>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          disabled={mutation.isPending}
          onClick={onClose}
        >
          取消
        </Button>
      </div>
    </form>
  )
}
