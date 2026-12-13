import { useQuery, useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { BookOpen, ChevronDown, LibraryBig, Pencil, Search } from "lucide-react"
import { Suspense, useLayoutEffect, useRef, useState } from "react"

import { type CorpusVersionPublic, CorpusService } from "@/client"
import { PassageEditor } from "@/components/Corpus/PassageEditor"
import { PassageReview } from "@/components/Corpus/PassageReview"
import { PageHeading } from "@/components/Common/PageHeading"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import useAuth from "@/hooks/useAuth"
import sectionIndex from "@/corpus-sections.json"

export const Route = createFileRoute("/_layout/corpus")({
  head: () => ({ meta: [{ title: "史料库 - 三国·史域" }] }),
  component: Corpus,
})

function Corpus() {
  return (
    <section className="mx-auto flex w-full max-w-[88rem] flex-col gap-5 pb-6 lg:h-full lg:min-h-0 lg:pb-0">
      <PageHeading title="史料库" icon={LibraryBig} />
      <Suspense
        fallback={
          <p className="rounded-xl border p-6 text-muted-foreground">
            正在加载史料…
          </p>
        }
      >
        <CorpusVersions />
      </Suspense>
    </section>
  )
}

const sections = [
  { title: "魏书", first: 1, last: 30 },
  { title: "蜀书", first: 31, last: 45 },
  { title: "吴书", first: 46, last: 65 },
]

function passageQuery(versionId: string) {
  return {
    queryKey: ["corpus", versionId, "passages"],
    queryFn: async () =>
      (await CorpusService.listPassages({ path: { version_id: versionId } }))
        .data,
  }
}

type SectionEntry = { sequence: number; title: string; sourceTitle?: string }
const indexedSections: Partial<Record<number, SectionEntry[]>> = sectionIndex

function passageAnchor(versionId: string, sequence: number) {
  return `corpus-${versionId}-${sequence}`
}

function citationAnchor() {
  return typeof window === "undefined"
    ? undefined
    : window.location.hash.match(/^#(corpus-([0-9a-f-]{36})-\d+)$/)?.slice(1)
}

function versionPriority(version: CorpusVersionPublic) {
  if (version.pending_suggestions) return 4
  if (version.quick_edit && !version.next_correction_id) return 3
  if (version.is_current) return 2
  return Number(!version.parent_id && version.scope.endsWith("简体转换"))
}

function CorpusVersions() {
  const { user } = useAuth()
  const [selectedId, setSelectedId] = useState<string | undefined>(() => citationAnchor()?.[1])
  const [activeAnchor, setActiveAnchor] = useState<string | undefined>(() => citationAnchor()?.[0])
  const [expandedVolumes, setExpandedVolumes] = useState<number[]>([])
  const [search, setSearch] = useState("")
  const reader = useRef<HTMLElement>(null)
  const readerHeader = useRef<HTMLElement>(null)
  useLayoutEffect(() => {
    if (reader.current) reader.current.scrollTop = 0
  }, [selectedId])
  const { data: versions } = useSuspenseQuery({
    queryKey: ["corpus", "versions"],
    queryFn: async () => (await CorpusService.listVersions()).data,
    refetchInterval:
      user?.is_superuser || user?.corpus_role === "reviewer" ? 15000 : false,
  })
  const selected =
    versions.find((version) => version.id === selectedId) ??
    versions
      .filter((version) => version.volume === versions[0]?.volume)
      .sort((left, right) => versionPriority(right) - versionPriority(left))[0]
  const hasSelection = Boolean(selected)
  useLayoutEffect(() => {
    const container = reader.current
    const header = readerHeader.current
    if (!hasSelection || !container || !header) return

    const updateHeaderHeight = () => {
      container.style.setProperty(
        "--reader-header-height",
        `${header.offsetHeight}px`,
      )
    }
    updateHeaderHeight()
    const observer = new ResizeObserver(updateHeaderHeight)
    observer.observe(header)
    return () => observer.disconnect()
  }, [hasSelection])
  if (!selected) return <p>暂无已导入的史料。</p>

  const volumeVersions = versions.filter(
    (version) => version.volume === selected.volume,
  )
  const keyword = search.trim().replace(/\s+/g, "")
  const volumes = new Map<number, CorpusVersionPublic>()
  for (const version of versions) {
    const existing = volumes.get(version.volume)
    if (!existing || versionPriority(version) > versionPriority(existing)) {
      volumes.set(version.volume, version)
    }
  }
  const matches = [...volumes.values()].flatMap((version) => {
    const titles = version.scope.endsWith("简体转换")
      ? (indexedSections[version.volume] ?? [])
      : []
    const volumeMatches =
      !keyword ||
      (/^卷?\d+$/.test(keyword)
        ? Number(keyword.replace("卷", "")) === version.volume
        : [version.section, version.chapter].some((label) =>
            label.replace(/\s+/g, "").includes(keyword),
          ))
    const matchingTitles = volumeMatches
      ? titles
      : titles.filter(({ title }) => title.includes(keyword))
    return volumeMatches || matchingTitles.length
      ? [{ version, titles: matchingTitles }]
      : []
  })

  return (
    <div className="grid min-w-0 items-start gap-5 lg:min-h-0 lg:flex-1 lg:items-stretch lg:grid-cols-[17rem_minmax(0,1fr)] lg:grid-rows-[minmax(0,1fr)]">
      <nav
        aria-label="三国志卷目录"
        className="max-h-64 overflow-y-auto overscroll-contain rounded-xl border bg-card shadow-sm lg:min-h-0 lg:max-h-none"
      >
        <div className="sticky top-0 z-10 space-y-2 border-b bg-card px-3 py-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">卷目录</h2>
            <span className="text-xs text-muted-foreground">
              {matches.length} 卷
            </span>
          </div>
          <div className="relative">
            <Search
              aria-hidden="true"
              className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
            />
            <Input
              type="search"
              aria-label="搜索卷次、卷名或篇名"
              placeholder="搜索卷次、卷名或篇名"
              className="h-8 pl-8 text-sm"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
        </div>
        {matches.length === 0 && (
          <p className="p-4 text-sm text-muted-foreground">
            未找到匹配的卷或篇目。
          </p>
        )}
        {sections.map(({ title, first, last }) => {
          const sectionMatches = matches.filter(
            ({ version }) => version.volume >= first && version.volume <= last,
          )
          if (!sectionMatches.length) return null

          return (
            <details
              key={`${title}-${Boolean(keyword)}`}
              open
              className="group border-b px-2 py-2 last:border-b-0"
            >
              <summary className="flex cursor-pointer list-none items-center gap-2 rounded-md px-2 py-2 text-sm font-semibold hover:bg-muted [&::-webkit-details-marker]:hidden">
                <ChevronDown
                  aria-hidden="true"
                  className="size-4 -rotate-90 text-muted-foreground transition-transform group-open:rotate-0"
                />
                {title}
                <span className="ml-auto text-xs font-normal tabular-nums text-muted-foreground">
                  {sectionMatches.length} 卷
                </span>
              </summary>
              <ul>
                {sectionMatches.map(({ version, titles }) => {
                  const expanded =
                    Boolean(keyword) || expandedVolumes.includes(version.volume)
                  return (
                    <li key={version.volume}>
                      <div className="flex items-center gap-1">
                        {titles.length > 0 && !keyword ? (
                          <button
                            type="button"
                            aria-label={`${expanded ? "收起" : "展开"}卷 ${version.volume}`}
                            aria-expanded={expanded}
                            aria-controls={`volume-sections-${version.volume}`}
                            className="grid size-7 shrink-0 place-items-center rounded text-muted-foreground hover:bg-muted hover:text-foreground"
                            onClick={() =>
                              setExpandedVolumes((volumes) =>
                                expanded
                                  ? volumes.filter(
                                      (volume) => volume !== version.volume,
                                    )
                                  : [...volumes, version.volume],
                              )
                            }
                          >
                            <ChevronDown
                              aria-hidden="true"
                              className={
                                expanded ? "size-3.5" : "size-3.5 -rotate-90"
                              }
                            />
                          </button>
                        ) : (
                          <span className="w-7 shrink-0" />
                        )}
                        <button
                          type="button"
                          aria-current={
                            selected.volume === version.volume
                              ? "true"
                              : undefined
                          }
                          className="flex min-w-0 flex-1 items-baseline gap-2 rounded-md px-2 py-2 text-left text-sm hover:bg-muted aria-[current=true]:bg-muted aria-[current=true]:font-semibold"
                          onClick={() => {
                            setSelectedId(version.id)
                            setActiveAnchor(undefined)
                          }}
                        >
                          <span className="shrink-0 text-xs tabular-nums text-muted-foreground">
                            卷 {version.volume}
                          </span>
                          <span className="break-words">{version.chapter}</span>
                        </button>
                      </div>
                      {titles?.length ? (
                        <ul
                          id={`volume-sections-${version.volume}`}
                          hidden={!expanded}
                          className="mb-1 ml-7 border-l pl-2"
                        >
                          {titles.map(({ sequence, title }) => {
                            const anchor = passageAnchor(version.id, sequence)
                            return (
                              <li key={anchor}>
                                <a
                                  href={`#${anchor}`}
                                  aria-current={
                                    activeAnchor === anchor
                                      ? "location"
                                      : undefined
                                  }
                                  className="block rounded-md px-2 py-1.5 text-sm hover:bg-muted aria-[current=location]:bg-emerald-50 aria-[current=location]:font-semibold dark:aria-[current=location]:bg-emerald-950"
                                  onClick={(event) => {
                                    event.preventDefault()
                                    setSelectedId(version.id)
                                    setActiveAnchor(anchor)
                                    document
                                      .getElementById(anchor)
                                      ?.scrollIntoView({ block: "start" })
                                  }}
                                >
                                  {title}
                                </a>
                              </li>
                            )
                          })}
                        </ul>
                      ) : null}
                    </li>
                  )
                })}
              </ul>
            </details>
          )
        })}
      </nav>
      <article
        ref={reader}
        aria-label={selected.chapter}
        tabIndex={0}
        className="min-w-0 rounded-xl border bg-card shadow-sm focus-visible:outline-2 focus-visible:outline-ring lg:min-h-0 lg:overflow-y-auto lg:overscroll-contain lg:[scroll-padding-top:var(--reader-header-height,0px)]"
      >
        <header
          ref={readerHeader}
          className="sticky top-16 z-10 flex flex-col gap-2 rounded-t-xl border-b bg-card/65 bg-linear-to-br from-emerald-50/25 to-transparent px-5 py-4 shadow-sm backdrop-blur-sm sm:px-8 lg:top-0 dark:from-emerald-950/20"
        >
          <div className="flex items-center gap-2 text-sm text-emerald-800 dark:text-emerald-300">
            <BookOpen aria-hidden="true" className="size-4" />
            {selected.work} · 卷 {selected.volume} · {selected.section}
          </div>
          <h2 className="font-serif text-2xl font-semibold tracking-wide sm:text-3xl">
            {selected.chapter}
          </h2>
          <p className="text-sm text-muted-foreground">
            {selected.author} · {selected.scope.replace(/ · 简体转换$/, "")}
          </p>
          {volumeVersions.length > 1 && (
            <label className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
              史料版本
              <select
                className="w-fit max-w-full rounded-md border bg-background px-2 py-1.5 text-foreground"
                value={selected.id}
                onChange={(event) => {
                  setSelectedId(event.target.value)
                  setActiveAnchor(undefined)
                }}
              >
                {volumeVersions.map((version) => (
                  <option key={version.id} value={version.id}>
                    {version.is_current
                      ? "当前发布版"
                      : version.parent_id
                        ? "校勘版本"
                        : "导入版本"}{" "}
                    · {version.scope.replace(/ · 简体转换$/, "")}（
                    {version.id.slice(0, 8)}）
                    {version.pending_suggestions
                      ? ` · ${version.pending_suggestions} 条待审`
                      : ""}
                  </option>
                ))}
              </select>
            </label>
          )}
        </header>
        <Suspense
          key={selected.id}
          fallback={<p className="p-6 text-muted-foreground">正在加载史料…</p>}
        >
          <Passages
            versionId={selected.id}
            onVersionChange={(id, sequence) => {
              setSelectedId(id)
              if (id !== selected.id)
                setActiveAnchor(passageAnchor(id, sequence))
            }}
            activeAnchor={activeAnchor}
            titles={
              selected.scope.endsWith("简体转换")
                ? indexedSections[selected.volume]
                : undefined
            }
          />
        </Suspense>
      </article>
    </div>
  )
}

function Passages({
  versionId,
  activeAnchor,
  titles,
  onVersionChange,
}: {
  versionId: string
  activeAnchor?: string
  titles?: SectionEntry[]
  onVersionChange: (id: string, sequence: number) => void
}) {
  const { data: passages } = useSuspenseQuery(passageQuery(versionId))
  const { user } = useAuth()
  const [editingId, setEditingId] = useState<string>()
  const [reviewingId, setReviewingId] = useState<string>()
  const canEdit = user?.is_superuser || user?.corpus_role === "editor"
  const canReview = user?.is_superuser || user?.corpus_role === "reviewer"
  const { data: suggestions } = useQuery({
    queryKey: ["corpus", versionId, "suggestions"],
    queryFn: async () =>
      (await CorpusService.listSuggestions({ path: { version_id: versionId } }))
        .data,
    enabled: Boolean(canReview),
    refetchInterval: 15000,
  })
  useLayoutEffect(() => {
    if (!activeAnchor) return
    const frame = requestAnimationFrame(() =>
      document.getElementById(activeAnchor)?.scrollIntoView({ block: "start" }),
    )
    return () => cancelAnimationFrame(frame)
  }, [activeAnchor])

  const sectionTitles = new Map(titles?.map((entry) => [entry.sequence, entry]))
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-4 px-5 py-6 sm:px-8 sm:py-8">
      {passages.map((passage) => {
        const section = sectionTitles.get(passage.sequence)
        const isAnnotation = passage.kind === "pei_annotation"
        const isHeading =
          !isAnnotation &&
          section &&
          (section.sourceTitle ?? section.title) === passage.text
        const pending =
          suggestions?.filter((item) => item.sequence === passage.sequence) ??
          []
        return (
          <div
            key={passage.id}
            id={passageAnchor(versionId, passage.sequence)}
            className="group/passage relative scroll-mt-[calc(var(--reader-header-height,9rem)+5rem)] lg:scroll-mt-5"
          >
            {canEdit && editingId === passage.id ? (
              <PassageEditor
                versionId={versionId}
                passage={passage}
                direct={Boolean(user?.is_superuser)}
                onSaved={onVersionChange}
                onClose={() => setEditingId(undefined)}
              />
            ) : (
              <>
                <div
                  onDoubleClick={
                    canEdit && !editingId
                      ? () => setEditingId(passage.id)
                      : undefined
                  }
                >
                  {isHeading ? (
                    <h3 className="border-b border-emerald-700/15 pb-2 font-serif text-xl font-semibold text-emerald-950 dark:text-emerald-100">
                      {section.title}
                    </h3>
                  ) : (
                    <p
                      aria-label={isAnnotation ? "裴松之注" : undefined}
                      className={
                        isAnnotation
                          ? "ml-2 whitespace-pre-wrap break-words border-l-2 border-amber-600/40 pl-3 font-serif text-sm leading-7 text-muted-foreground sm:ml-4 sm:pl-4"
                          : "whitespace-pre-wrap break-words font-serif text-base leading-8 sm:text-lg sm:leading-9"
                      }
                    >
                      {passage.text}
                    </p>
                  )}
                </div>
                {canEdit && !editingId && (
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    aria-label={isAnnotation ? "校勘这条注文" : "校勘这段正文"}
                    className="absolute top-0 -right-3 size-6 bg-card text-muted-foreground opacity-0 focus-visible:opacity-100 group-hover/passage:opacity-100 sm:-right-7 [@media(hover:none)]:opacity-100"
                    onClick={() => setEditingId(passage.id)}
                  >
                    <Pencil aria-hidden="true" className="size-3" />
                  </Button>
                )}
                {pending.length > 0 && (
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    aria-expanded={reviewingId === passage.id}
                    className="mt-1 h-6 px-2 text-xs text-amber-800 dark:text-amber-300"
                    onClick={() =>
                      setReviewingId(
                        reviewingId === passage.id ? undefined : passage.id,
                      )
                    }
                  >
                    待审 · {pending.length}
                  </Button>
                )}
                {reviewingId === passage.id && pending.length > 0 && (
                  <PassageReview
                    versionId={versionId}
                    passage={passage}
                    suggestions={pending}
                    onApplied={onVersionChange}
                    onClose={() => setReviewingId(undefined)}
                  />
                )}
              </>
            )}
          </div>
        )
      })}
    </div>
  )
}
