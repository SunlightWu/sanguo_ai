import { createFileRoute } from "@tanstack/react-router"

import { AskPage } from "@/components/Ask/AskPage"

export const Route = createFileRoute("/_layout/ask")({
  component: AskPage,
  head: () => ({ meta: [{ title: "AI 问史 - 三国·史域" }] }),
})
