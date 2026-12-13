import { useQueryClient } from "@tanstack/react-query"
import { useEffect } from "react"

import { client } from "@/client/client.gen"
import type { RunPublic } from "@/client"

export function useAskEvents(sessionId?: string, runId?: string) {
  const queryClient = useQueryClient()

  useEffect(() => {
    if (!sessionId || !runId) return
    const controller = new AbortController()
    let cursor = "0"

    async function connect() {
      while (!controller.signal.aborted) {
        try {
          const base = (client.getConfig().baseURL ?? "").replace(/\/$/, "")
          const response = await fetch(
            `${base}/api/v1/ask/runs/${runId}/events?after=${cursor}`,
            {
              headers: {
                Authorization: `Bearer ${localStorage.getItem("access_token") ?? ""}`,
              },
              signal: controller.signal,
            },
          )
          if (!response.ok || !response.body) return
          const reader = response.body
            .pipeThrough(new TextDecoderStream())
            .getReader()
          try {
            let buffer = ""
            for (;;) {
              const chunk = await reader.read()
              if (chunk.done) break
              buffer += chunk.value
              const frames = buffer.split("\n\n")
              buffer = frames.pop() ?? ""
              for (const frame of frames) {
                const id = frame.match(/^id: (\d+)$/m)?.[1]
                if (!id) continue
                cursor = id
                const data = frame.match(/^data: (.+)$/m)?.[1]
                if (!data) continue
                const event = JSON.parse(data) as {
                  status: RunPublic["status"]
                  delta?: string | null
                }
                queryClient.setQueryData<RunPublic[]>(
                  ["ask", "runs", sessionId],
                  (runs) => runs?.map((run) =>
                    run.id === runId
                      ? {
                          ...run,
                          status: event.status,
                          answer: event.delta
                            ? (run.answer ?? "") + event.delta
                            : run.answer,
                        }
                      : run,
                  ),
                )
                if (event.status === "completed" || event.status === "failed")
                  void queryClient.invalidateQueries({
                    queryKey: ["ask", "runs", sessionId],
                  })
              }
            }
          } finally {
            reader.releaseLock()
          }
        } catch {
          if (controller.signal.aborted) return
        }
        if (!controller.signal.aborted)
          await new Promise((resolve) => setTimeout(resolve, 2000))
      }
    }

    void connect()
    return () => controller.abort()
  }, [queryClient, runId, sessionId])
}
