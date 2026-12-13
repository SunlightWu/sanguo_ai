import { useSuspenseQuery } from "@tanstack/react-query"
import { createFileRoute, redirect } from "@tanstack/react-router"
import { Search, Users } from "lucide-react"
import { Suspense, useState } from "react"

import { type UserPublic, UsersService } from "@/client"
import AddUser from "@/components/Admin/AddUser"
import { columns, roleLabels, userRole } from "@/components/Admin/columns"
import { DataTable } from "@/components/Common/DataTable"
import { PageHeading } from "@/components/Common/PageHeading"
import PendingUsers from "@/components/Pending/PendingUsers"
import { Input } from "@/components/ui/input"
import useAuth from "@/hooks/useAuth"

function getUsersQueryOptions() {
  return {
    queryFn: async ({ signal }: { signal: AbortSignal }) => {
      const list: UserPublic[] = []
      for (let skip = 0; ; skip += 100) {
        const { data } = await UsersService.readUsers({
          query: { skip, limit: 100 },
          signal,
        })
        list.push(...data.data)
        if (skip + data.data.length >= data.count || data.data.length < 100)
          return list
      }
    },
    queryKey: ["users"],
  }
}

export const Route = createFileRoute("/_layout/admin")({
  component: Admin,
  beforeLoad: async () => {
    const { data: user } = await UsersService.readUserMe()
    if (!user.is_superuser) {
      throw redirect({
        to: "/",
      })
    }
  },
  head: () => ({
    meta: [
      {
        title: "用户管理 - 三国·史域",
      },
    ],
  }),
})

function UsersTableContent({ search, role }: { search: string; role: string }) {
  const { user: currentUser } = useAuth()
  const { data: users } = useSuspenseQuery(getUsersQueryOptions())

  const keyword = search.trim().toLowerCase()
  const tableData = users
    .filter(
      (user) =>
        (!role || userRole(user) === role) &&
        (!keyword ||
          [user.full_name, user.email].some((value) =>
            value?.toLowerCase().includes(keyword),
          )),
    )
    .map((user) => ({ ...user, isCurrentUser: currentUser?.id === user.id }))

  return <DataTable columns={columns} data={tableData} />
}

function Admin() {
  const [search, setSearch] = useState("")
  const [role, setRole] = useState("")

  return (
    <div className="flex flex-col gap-5">
      <PageHeading
        title="用户管理"
        description="管理账号状态与史料权限"
        icon={Users}
      />
      <section className="min-w-0 rounded-xl border bg-card">
        <div className="flex flex-wrap items-center gap-2 border-b p-4">
          <div className="relative min-w-0 flex-1 sm:max-w-xs">
            <Search
              aria-hidden="true"
              className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
            />
            <Input
              type="search"
              aria-label="搜索姓名或邮箱"
              placeholder="搜索姓名或邮箱"
              className="pl-9"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
          <select
            aria-label="筛选角色"
            className="h-9 rounded-md border border-input bg-background px-2 text-sm"
            value={role}
            onChange={(event) => setRole(event.target.value)}
          >
            <option value="">全部角色</option>
            {Object.entries(roleLabels).map(([value, label]) => (
              <option value={value} key={value}>
                {label}
              </option>
            ))}
          </select>
          <div className="ml-auto">
            <AddUser />
          </div>
        </div>
        <div className="min-w-0 p-3 sm:p-4">
          <Suspense fallback={<PendingUsers />}>
            <UsersTableContent search={search} role={role} />
          </Suspense>
        </div>
      </section>
    </div>
  )
}
