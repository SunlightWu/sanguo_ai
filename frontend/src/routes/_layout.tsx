import {
  createFileRoute,
  Outlet,
  redirect,
  useMatchRoute,
} from "@tanstack/react-router"

import { Appearance } from "@/components/Common/Appearance"
import { Footer } from "@/components/Common/Footer"
import AppSidebar from "@/components/Sidebar/AppSidebar"
import { User } from "@/components/Sidebar/User"
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"
import useAuth, { isLoggedIn } from "@/hooks/useAuth"

export const Route = createFileRoute("/_layout")({
  component: Layout,
  beforeLoad: async () => {
    if (!isLoggedIn()) {
      throw redirect({
        to: "/login",
      })
    }
  },
})

function Layout() {
  const { user } = useAuth()
  const matchRoute = useMatchRoute()
  const isWorkspace = Boolean(
    matchRoute({ to: "/corpus" }) || matchRoute({ to: "/ask" }),
  )

  return (
    <SidebarProvider>
      <AppSidebar />
      <SidebarInset>
        <header className="sticky top-0 z-20 flex h-16 shrink-0 items-center justify-between gap-3 border-b bg-background/90 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <SidebarTrigger className="-ml-1 shrink-0 text-muted-foreground" />
            <span className="truncate border-l pl-3 text-sm font-medium text-muted-foreground">
              管理后台
            </span>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <Appearance />
            <User user={user} />
          </div>
        </header>
        <main
          className={
            isWorkspace
              ? "min-w-0 px-4 py-5 md:px-6 lg:h-[calc(100dvh-4rem)] lg:min-h-0 lg:overflow-hidden"
              : "min-w-0 flex-1 px-4 py-5 md:px-6"
          }
        >
          <div
            className={
              isWorkspace ? "mx-auto h-full max-w-[88rem]" : "mx-auto max-w-7xl"
            }
          >
            <Outlet />
          </div>
        </main>
        {!isWorkspace && <Footer />}
      </SidebarInset>
    </SidebarProvider>
  )
}
