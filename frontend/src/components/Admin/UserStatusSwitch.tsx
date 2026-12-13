import { useMutation, useQueryClient } from "@tanstack/react-query"

import { UsersService } from "@/client"
import useCustomToast from "@/hooks/useCustomToast"
import { handleError } from "@/utils"
import type { UserTableData } from "./columns"

export function UserStatusSwitch({ user }: { user: UserTableData }) {
  const queryClient = useQueryClient()
  const { showSuccessToast, showErrorToast } = useCustomToast()
  const mutation = useMutation({
    mutationFn: (enabled: boolean) =>
      UsersService.updateUser({
        path: { user_id: user.id },
        body: { is_active: enabled },
      }),
    onSuccess: async ({ data }) => {
      await queryClient.invalidateQueries({ queryKey: ["users"] })
      showSuccessToast(data.is_active ? "账号已启用" : "账号已停用")
    },
    onError: handleError.bind(showErrorToast),
  })

  return (
    <label
      className="inline-flex items-center gap-2 whitespace-nowrap text-sm"
      title={user.isCurrentUser ? "不能停用当前登录的管理员账号" : undefined}
    >
      <input
        type="checkbox"
        role="switch"
        aria-label={`启用 ${user.email}`}
        className="peer sr-only"
        checked={Boolean(user.is_active)}
        disabled={user.isCurrentUser || mutation.isPending}
        onChange={(event) => mutation.mutate(event.target.checked)}
      />
      <span
        aria-hidden="true"
        className="relative h-5 w-9 shrink-0 cursor-pointer rounded-full bg-muted-foreground/50 transition-colors before:absolute before:top-0.5 before:left-0.5 before:size-4 before:rounded-full before:bg-white before:shadow-sm before:transition-transform peer-checked:bg-emerald-700 peer-checked:before:translate-x-4 peer-focus-visible:outline-2 peer-focus-visible:outline-ring peer-disabled:cursor-not-allowed peer-disabled:opacity-60"
      />
      {mutation.isPending ? "保存中…" : user.is_active ? "已启用" : "已停用"}
    </label>
  )
}
