import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  BookOpen,
  CircleAlert,
  History,
  LoaderCircle,
  Plus,
  ScrollText,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"

import {
  type AskCitation,
  AskService,
  type RunPublic,
  type SessionSummary,
} from "@/client"
import { PageHeading } from "@/components/Common/PageHeading"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import useAuth from "@/hooks/useAuth"
import { handleError } from "@/utils"
import { CitationDialog } from "./CitationDialog"
import { useAskEvents } from "./useAskEvents"

const examples = [
  "诸葛亮在隆中对中提出了什么？",
  "《三国志》如何记载赤壁之战？",
  "曹操和刘备在徐州有哪些交集？",
]
type LocatedCitation = AskCitation & { claim?: string }
const statusLabels: Record<RunPublic["status"], string> = {
  queued: "正在排队",
  retrieving: "正在查找相关史料",
  answering: "正在根据史料整理回答",
  completed: "已回答",
  failed: "回答失败",
}

function isActive(run: RunPublic) {
  return run.status !== "completed" && run.status !== "failed"
}

export function AskPage() {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const [selectedId, setSelectedId] = useState<string | null>()
  const [question, setQuestion] = useState("")
  const [error, setError] = useState<string>()
  const [citation, setCitation] = useState<LocatedCitation>()
  const [deleteTarget, setDeleteTarget] = useState<SessionSummary | null>(null)
  const [deleteError, setDeleteError] = useState<string>()
  const [following, setFollowing] = useState(true)
  const transcript = useRef<HTMLDivElement>(null)
  const transcriptContent = useRef<HTMLDivElement>(null)
  const sessionsKey = ["ask", "sessions", user?.id]
  const availability = useQuery({
    queryKey: ["ask", "availability", user?.id],
    queryFn: async () => (await AskService.readAvailability()).data,
    enabled: Boolean(user),
    refetchInterval: 15000,
  })
  const sessions = useQuery({
    queryKey: sessionsKey,
    queryFn: async () => (await AskService.listSessions()).data,
    enabled: Boolean(user),
  })
  const sessionId =
    selectedId === undefined
      ? sessions.data?.[0]?.id
      : (selectedId ?? undefined)
  const runs = useQuery({
    queryKey: ["ask", "runs", sessionId],
    queryFn: async () => {
      if (!sessionId) throw new Error("Missing session")
      return (await AskService.listRuns({ path: { session_id: sessionId } }))
        .data
    },
    enabled: Boolean(sessionId),
    refetchInterval: (query) =>
      query.state.data?.some(isActive) ? 5000 : false,
  })
  const active = runs.data?.find(isActive)
  useAskEvents(sessionId, active?.id)
  useEffect(() => {
    setFollowing(true)
    if (transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight
  }, [sessionId])

  useEffect(() => {
    const viewport = transcript.current
    const content = transcriptContent.current
    if (!viewport || !content || !following) return
    const observer = new ResizeObserver(() => {
      viewport.scrollTop = viewport.scrollHeight
    })
    observer.observe(content)
    viewport.scrollTop = viewport.scrollHeight
    return () => observer.disconnect()
  }, [following, sessionId])

  const submit = useMutation({
    mutationFn: async (message: string) => {
      let id = sessionId
      if (!id) {
        id = (await AskService.createSession()).data.id
        setSelectedId(id)
        void queryClient.invalidateQueries({ queryKey: sessionsKey })
      }
      const response = await AskService.submitQuestion({
        path: { session_id: id },
        body: { question: message },
      })
      return { id, run: response.data }
    },
    onMutate: () => setError(undefined),
    onSuccess: ({ id, run }) => {
      queryClient.setQueryData<RunPublic[]>(["ask", "runs", id], (data) => [
        ...(data ?? []).filter((previous) => previous.id !== run.id),
        run,
      ])
      void queryClient.invalidateQueries({ queryKey: ["ask", "runs", id] })
      void queryClient.invalidateQueries({ queryKey: sessionsKey })
      setQuestion("")
    },
    onError: handleError.bind(setError),
  })

  const deleteSession = useMutation({
    mutationFn: async (id: string) => {
      await AskService.deleteSession({ path: { session_id: id } })
      return id
    },
    onMutate: () => setDeleteError(undefined),
    onSuccess: (id) => {
      queryClient.setQueryData<SessionSummary[]>(sessionsKey, (data) =>
        data?.filter((session) => session.id !== id),
      )
      setSelectedId((current) => (current === id ? undefined : current))
      void queryClient.invalidateQueries({ queryKey: sessionsKey })
      setCitation(undefined)
      setDeleteTarget(null)
      setDeleteError(undefined)
    },
    onError: handleError.bind(setDeleteError),
  })

  const issues = availability.isError
    ? ["问史服务当前无法连接。"]
    : availability.data
      ? [
          ...(!availability.data.published_volumes ? ["暂无已发布史料"] : []),
          ...(!availability.data.model_configured ? ["问史模型尚未配置"] : []),
        ]
      : []
  const ready = Boolean(availability.data && !issues.length)
  const canSend =
    ready &&
    question.trim().length > 0 &&
    !active &&
    !submit.isPending &&
    (!sessionId || runs.isSuccess)

  function selectSession(id: string | null) {
    setSelectedId(id)
    setQuestion("")
    setError(undefined)
  }

  return (
    <section className="mx-auto flex w-full max-w-[88rem] flex-col gap-5 pb-6 lg:h-full lg:min-h-0 lg:pb-0">
      <PageHeading title="AI 问史" icon={ScrollText} />
      <div className="grid min-w-0 gap-4 lg:min-h-0 lg:flex-1 lg:grid-cols-[16rem_minmax(0,1fr)] lg:grid-rows-[minmax(0,1fr)]">
        <aside className="flex max-h-48 min-w-0 flex-col rounded-xl border bg-card shadow-sm lg:max-h-none">
          <div className="flex items-center justify-between gap-2 border-b p-3">
            <h2 className="flex items-center gap-2 text-sm font-semibold">
              <History
                aria-hidden="true"
                className="size-4 text-muted-foreground"
              />
              会话
            </h2>
            <Button
              size="sm"
              variant="outline"
              disabled={submit.isPending}
              onClick={() => selectSession(null)}
            >
              <Plus aria-hidden="true" className="size-4" />
              新会话
            </Button>
          </div>
          <nav
            aria-label="问史会话"
            className="min-h-0 flex-1 space-y-1 overflow-y-auto p-2"
          >
            {sessions.isPending && (
              <p className="px-2 py-3 text-sm text-muted-foreground">
                正在加载会话…
              </p>
            )}
            {sessions.isError && (
              <p role="alert" className="px-2 py-3 text-sm text-destructive">
                无法加载会话
              </p>
            )}
            {sessions.data?.length === 0 && (
              <p className="px-2 py-3 text-sm text-muted-foreground">
                暂无历史会话
              </p>
            )}
            {sessions.data?.map((session) => (
              <div key={session.id} className="group flex items-center gap-1">
                <button
                  type="button"
                  aria-current={sessionId === session.id ? "true" : undefined}
                  disabled={submit.isPending || deleteSession.isPending}
                  onClick={() => selectSession(session.id)}
                  className="block min-w-0 flex-1 truncate rounded-lg px-3 py-2.5 text-left text-sm hover:bg-muted aria-[current=true]:bg-emerald-50 aria-[current=true]:font-medium aria-[current=true]:text-emerald-900 dark:aria-[current=true]:bg-emerald-950/60 dark:aria-[current=true]:text-emerald-100"
                  title={session.title}
                >
                  {session.title}
                </button>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  className="size-8 shrink-0 text-muted-foreground opacity-70 hover:text-destructive sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-within:opacity-100"
                  aria-label={`删除会话：${session.title}`}
                  title="删除会话"
                  disabled={submit.isPending || deleteSession.isPending}
                  onClick={() => {
                    setDeleteError(undefined)
                    setDeleteTarget(session)
                  }}
                >
                  <Trash2 aria-hidden="true" className="size-4" />
                </Button>
              </div>
            ))}
          </nav>
        </aside>
        <div className="flex min-h-[32rem] min-w-0 flex-col overflow-hidden rounded-xl border bg-card shadow-sm lg:min-h-0">
          <div
            ref={transcript}
            role="log"
            aria-label="问史对话"
            className="flex-1 overflow-y-auto overscroll-contain px-4 sm:px-7"
            onScroll={(event) => {
              const element = event.currentTarget
              setFollowing(
                element.scrollHeight - element.scrollTop - element.clientHeight < 80,
              )
            }}
          >
            <div ref={transcriptContent} className="mx-auto max-w-3xl space-y-6 py-6">
              {sessionId && runs.isPending && (
                <p className="text-sm text-muted-foreground">正在加载对话…</p>
              )}
              {runs.isError && sessionId && (
                <p role="alert" className="text-sm text-destructive">
                  无法加载对话。
                </p>
              )}
              {(!sessionId || runs.data?.length === 0) && (
                <div className="mx-auto grid max-w-xl justify-items-center gap-4 py-8 text-center sm:py-12">
                  <div className="grid size-12 place-items-center rounded-xl bg-emerald-50 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300">
                    <BookOpen aria-hidden="true" className="size-6" />
                  </div>
                  <h2 className="font-serif text-2xl font-semibold">
                    想了解哪段三国史？
                  </h2>
                  <div className="flex flex-wrap justify-center gap-2">
                    {examples.map((example) => (
                      <Button
                        key={example}
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => setQuestion(example)}
                      >
                        {example}
                      </Button>
                    ))}
                  </div>
                </div>
              )}
              {runs.data?.map((run) => (
                <Answer key={run.id} run={run} onCitation={setCitation} />
              ))}
            </div>
          </div>
          {!following && (
            <button
              type="button"
              className="mx-auto -mt-12 z-10 rounded-full border bg-card px-4 py-2 text-xs shadow-md hover:bg-muted"
              onClick={() => {
                if (transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight
                setFollowing(true)
              }}
            >
              回到最新回答 ↓
            </button>
          )}
          <div className="shrink-0 border-t bg-background/70 p-4 sm:px-7">
            <div className="mx-auto grid max-w-3xl gap-2">
              {issues.length > 0 && (
                <p className="flex items-center gap-2 text-sm text-amber-800 dark:text-amber-300">
                  <CircleAlert aria-hidden="true" className="size-4 shrink-0" />
                  {issues.join("，")}
                </p>
              )}
              {error && (
                <p role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}
              <form
                className="flex items-end gap-2 rounded-xl border bg-card p-2 focus-within:border-ring"
                onSubmit={(event) => {
                  event.preventDefault()
                  if (canSend) submit.mutate(question.trim())
                }}
              >
                <textarea
                  rows={2}
                  maxLength={2000}
                  aria-label="输入史料问题"
                  placeholder="输入人物、事件或一段想考证的原文…"
                  className="min-h-12 min-w-0 flex-1 resize-y bg-transparent px-2 py-1.5 text-sm outline-none"
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                />
                <Button type="submit" disabled={!canSend}>
                  <Send aria-hidden="true" className="size-4" />
                  发送
                </Button>
              </form>
            </div>
          </div>
        </div>
      </div>
      <Dialog
        open={Boolean(deleteTarget)}
        onOpenChange={(open) => {
          if (!open && !deleteSession.isPending) {
            setDeleteTarget(null)
            setDeleteError(undefined)
          }
        }}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>删除会话</DialogTitle>
            <DialogDescription>
              删除“{deleteTarget?.title}”及其中的全部问答记录？此操作无法撤销。
            </DialogDescription>
          </DialogHeader>
          {deleteError && (
            <p role="alert" className="text-sm text-destructive">
              {deleteError}
            </p>
          )}
          <DialogFooter>
            <DialogClose asChild>
              <Button variant="outline" disabled={deleteSession.isPending}>
                取消
              </Button>
            </DialogClose>
            <Button
              variant="destructive"
              disabled={deleteSession.isPending}
              onClick={() => {
                if (deleteTarget) deleteSession.mutate(deleteTarget.id)
              }}
            >
              {deleteSession.isPending ? "正在删除…" : "删除会话"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <CitationDialog
        citation={citation}
        onClose={() => setCitation(undefined)}
      />
    </section>
  )
}

function Answer({
  run,
  onCitation,
}: {
  run: RunPublic
  onCitation: (citation: LocatedCitation) => void
}) {
  const displayedAnswer = useTypewriterText(run.answer ?? "", isActive(run))

  return (
    <article className="grid gap-4">
      <p className="ml-auto max-w-[88%] whitespace-pre-wrap break-words rounded-2xl rounded-tr-md bg-emerald-50 px-4 py-3 text-sm leading-6 dark:bg-emerald-950/50">
        {run.question}
      </p>
      <div className="flex items-start gap-3">
        <div className="grid size-8 shrink-0 place-items-center rounded-lg bg-muted text-emerald-700 dark:text-emerald-300">
          <Sparkles aria-hidden="true" className="size-4" />
        </div>
        <div className="min-w-0 flex-1 space-y-3 pt-1">
          {isActive(run) && (
            <p
              role="status"
              className="flex items-center gap-2 text-sm text-muted-foreground"
            >
              <LoaderCircle
                aria-hidden="true"
                className="size-4 animate-spin"
              />
              {statusLabels[run.status]}
            </p>
          )}
          {run.error && (
            <p role="alert" className="text-sm text-destructive">
              {run.error}
            </p>
          )}
          {displayedAnswer && (
            <div className="space-y-3 break-words text-[0.9375rem] leading-8">
              {displayedAnswer.split(/\n\s*\n/).map((paragraph, paragraphIndex) => (
                <p key={paragraphIndex} className="whitespace-pre-wrap first:font-medium">
                  {paragraph.split(/(\[\d+\])/).map((part, index) => {
                    const source = run.citations.find(
                      (item) => `[${item.number}]` === part,
                    )
                    return source ? (
                      <button
                        type="button"
                        key={index}
                        onClick={() => {
                          const clauses = paragraph
                            .slice(0, paragraph.indexOf(part))
                            .split(/[。！？；]/)
                          onCitation({
                            ...source,
                            claim: clauses[clauses.length - 1] ?? "",
                          })
                        }}
                        aria-label={`查看原文 ${source.number}`}
                        className="mx-0.5 inline-flex rounded border bg-muted px-1.5 align-baseline text-xs font-medium hover:bg-accent"
                      >
                        {source.number}
                      </button>
                    ) : (
                      <span key={index}>{part}</span>
                    )
                  })}
                </p>
              ))}
            </div>
          )}
          {run.citations.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {run.citations.map((item) => (
                <Button
                  key={item.number}
                  type="button"
                  size="sm"
                  variant="outline"
                  className="h-auto min-h-8 max-w-full whitespace-normal text-left text-xs"
                  onClick={() => onCitation(item)}
                >
                  <span className="text-muted-foreground">{item.number}.</span>{" "}
                  卷 {item.source.volume} · {item.source.chapter}
                  {item.source.kind === "pei_annotation" && " · 裴注"}
                </Button>
              ))}
            </div>
          )}
        </div>
      </div>
    </article>
  )
}

function useTypewriterText(target: string, active: boolean) {
  const initiallyActive = useRef(active)
  const [displayed, setDisplayed] = useState(() =>
    active ? "" : target,
  )
  const targetRef = useRef(target)

  useEffect(() => {
    targetRef.current = target
    const reduceMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches
    if (reduceMotion || (!initiallyActive.current && !active)) {
      setDisplayed(target)
    }
  }, [active, target])

  useEffect(() => {
    if (!initiallyActive.current) return
    const timer = window.setInterval(() => {
      setDisplayed((current) => {
        const latest = targetRef.current
        if (!latest.startsWith(current)) return latest
        if (current.length >= latest.length) return current
        return latest.slice(0, current.length + 2)
      })
    }, 24)
    return () => window.clearInterval(timer)
  }, [])

  return displayed
}
