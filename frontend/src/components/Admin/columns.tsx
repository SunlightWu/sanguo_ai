import type { ColumnDef } from "@tanstack/react-table"

import type { UserPublic } from "@/client"
import type { DataTableFeatures } from "@/components/Common/DataTable"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"
import { UserActionsMenu } from "./UserActionsMenu"
import { UserStatusSwitch } from "./UserStatusSwitch"

export type UserTableData = UserPublic & {
  isCurrentUser: boolean
}

export const roleLabels = {
  viewer: "仅查看",
  editor: "内容编辑",
  reviewer: "内容审核",
  admin: "超级管理员",
}

export function userRole(user: UserPublic): keyof typeof roleLabels {
  return user.is_superuser ? "admin" : (user.corpus_role ?? "viewer")
}

export const columns: ColumnDef<DataTableFeatures, UserTableData>[] = [
  {
    accessorKey: "full_name",
    header: "姓名",
    cell: ({ row }) => {
      const fullName = row.original.full_name
      return (
        <div className="flex items-center gap-2">
          <span
            className={cn("font-medium", !fullName && "text-muted-foreground")}
          >
            {fullName || "未填写"}
          </span>
          {row.original.isCurrentUser && (
            <Badge variant="outline" className="text-xs">
              当前账号
            </Badge>
          )}
        </div>
      )
    },
  },
  {
    accessorKey: "email",
    header: "邮箱",
    cell: ({ row }) => (
      <span className="text-muted-foreground">{row.original.email}</span>
    ),
  },
  {
    accessorKey: "is_superuser",
    header: "角色",
    cell: ({ row }) => (
      <Badge variant={row.original.is_superuser ? "default" : "secondary"}>
        {roleLabels[userRole(row.original)]}
      </Badge>
    ),
  },
  {
    accessorKey: "is_active",
    header: "状态",
    cell: ({ row }) => <UserStatusSwitch user={row.original} />,
  },
  {
    id: "actions",
    header: () => <span className="sr-only">操作</span>,
    cell: ({ row }) => (
      <div className="flex justify-end">
        <UserActionsMenu user={row.original} />
      </div>
    ),
  },
]
