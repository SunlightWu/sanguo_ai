import { Link } from "@tanstack/react-router"
import { ChevronDown, LogOut, Settings } from "lucide-react"

import type { UserPublic } from "@/client"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import useAuth from "@/hooks/useAuth"
import { getInitials } from "@/utils"

export function User({ user }: { user: UserPublic | null | undefined }) {
  const { logout } = useAuth()
  if (!user) return null

  const name = user.full_name?.trim() || user.email

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          aria-label="个人中心"
          className="max-w-52 gap-2 px-2"
          data-testid="user-menu"
          variant="ghost"
        >
          <Avatar className="size-7">
            <AvatarFallback className="bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-100">
              {getInitials(name)}
            </AvatarFallback>
          </Avatar>
          <span className="hidden min-w-0 truncate sm:inline">{name}</span>
          <ChevronDown className="size-3.5 text-muted-foreground" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60" sideOffset={8}>
        <DropdownMenuLabel>
          <p className="truncate">{name}</p>
          {name !== user.email && (
            <p className="truncate text-xs font-normal text-muted-foreground">
              {user.email}
            </p>
          )}
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link to="/settings">
            <Settings />
            账号设置
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem onSelect={() => logout()}>
          <LogOut />
          退出登录
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
