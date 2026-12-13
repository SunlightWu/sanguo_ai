import { BookOpen, Home, ScrollText, Users } from "lucide-react"

import { Logo } from "@/components/Common/Logo"
import { Sidebar, SidebarContent, SidebarHeader } from "@/components/ui/sidebar"
import useAuth from "@/hooks/useAuth"
import { type Item, Main } from "./Main"

const baseItems: Item[] = [
  { icon: Home, title: "工作台", path: "/" },
  { icon: BookOpen, title: "史料库", path: "/corpus" },
  { icon: ScrollText, title: "AI 问史", path: "/ask" },
]

export function AppSidebar() {
  const { user: currentUser } = useAuth()

  const items = [...baseItems]
  if (currentUser?.is_superuser) {
    items.push({ icon: Users, title: "用户管理", path: "/admin" })
  }

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-4 py-6 group-data-[collapsible=icon]:px-0 group-data-[collapsible=icon]:items-center">
        <Logo variant="responsive" />
      </SidebarHeader>
      <SidebarContent>
        <Main items={items} />
      </SidebarContent>
    </Sidebar>
  )
}

export default AppSidebar
