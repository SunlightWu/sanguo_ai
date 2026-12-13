import { createFileRoute } from "@tanstack/react-router"
import { Home } from "lucide-react"

import { PageHeading } from "@/components/Common/PageHeading"
import useAuth from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout/")({
  component: Dashboard,
  head: () => ({
    meta: [
      {
        title: "工作台 - 三国·史域",
      },
    ],
  }),
})

function Dashboard() {
  const { user: currentUser } = useAuth()

  return (
    <PageHeading
      title="工作台"
      description={
        currentUser
          ? `你好，${currentUser.full_name || currentUser.email}`
          : undefined
      }
      icon={Home}
    />
  )
}
