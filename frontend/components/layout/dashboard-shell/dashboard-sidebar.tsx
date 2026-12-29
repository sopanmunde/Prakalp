"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { signOut, useSession } from "next-auth/react";
import {
  BarChart3,
  BookOpenCheck,
  Building2,
  CalendarClock,
  CheckSquare,
  ClipboardCheck,
  FileSpreadsheet,
  FolderKanban,
  GraduationCap,
  History,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Megaphone,
  MessageSquare,
  Scale,
  Settings,
  ShieldCheck,
  Upload,
  UserCheck,
  Users,
} from "lucide-react";
import { NavUser } from "@/components/nav-user";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
} from "@/components/ui/sidebar";
import { Spinner } from "@/components/ui/spinner";
import { getRoleHome } from "@/lib/rbac";
import { getMenuConfigForPath } from "@/lib/role-menus";
import { useThemeCustomizer } from "@/components/theme-customizer";
import { cn } from "@/lib/utils";

const VIEW_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  dashboard: LayoutDashboard,
  departments: Building2,
  projects: FolderKanban,
  "groups-projects": FolderKanban,
  analytics: BarChart3,
  reports: BarChart3,
  results: CheckSquare,
  announcements: Megaphone,
  audit: History,
  users: Users,
  "academic-years": CalendarClock,
  "bulk-import": Upload,
  rubrics: Scale,
  approvals: CheckSquare,
  "guide-allocation": UserCheck,
  coordinators: ShieldCheck,
  reviews: CalendarClock,
  marks: BookOpenCheck,
  groups: Users,
  group: Users,
  topics: ListChecks,
  proposals: ListChecks,
  proposal: ListChecks,
  milestones: ClipboardCheck,
  feedback: MessageSquare,
  uploads: Upload,
  settings: Settings,
};

function DashboardSidebarInner({ ...props }: React.ComponentProps<typeof Sidebar>) {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const activeView = searchParams.get("view") ?? "dashboard";
  const { data: session } = useSession();

  const role = session?.user?.role;
  const menuCfg = getMenuConfigForPath(pathname, role);
  const { settings } = useThemeCustomizer();

  return (
    <Sidebar
      variant={settings.sidebarVariant}
      collapsible={settings.sidebarMode === "full" ? "none" : "icon"}
      {...props}
    >
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" asChild>
              <Link href={getRoleHome(role)}>
                <div className="flex aspect-square size-8 shrink-0 items-center justify-center rounded-md bg-sidebar-primary text-sidebar-primary-foreground shadow-xs">
                  <GraduationCap className="size-4" />
                </div>
                <div className="grid flex-1 text-left text-sm leading-tight">
                  <span className="truncate font-semibold">Prakalp</span>
                  <span className="truncate text-xs text-muted-foreground">
                    {menuCfg.roleTitle} Workspace
                  </span>
                </div>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel className="text-xs font-semibold uppercase tracking-wider">
            Menu
          </SidebarGroupLabel>
          <SidebarMenu>
            {menuCfg.items.map((item) => {
              const Icon = VIEW_ICONS[item.view] ?? FileSpreadsheet;
              const isOnBase = pathname === menuCfg.basePath;
              const isActive =
                isOnBase &&
                (item.view === "dashboard"
                  ? !searchParams.get("view") || activeView === "dashboard"
                  : activeView === item.view);
              const href =
                item.view === "dashboard"
                  ? menuCfg.basePath
                  : `${menuCfg.basePath}?view=${item.view}`;
              return (
                <SidebarMenuItem key={item.key}>
                  <SidebarMenuButton
                    asChild
                    isActive={isActive}
                    tooltip={item.label}
                    className={cn(
                      "rounded-md border border-transparent transition-[background-color,border-color,color,box-shadow] duration-150 focus-visible:ring-[3px] focus-visible:ring-sidebar-ring/50",
                      isActive &&
                        "border-border-strong bg-surface-muted font-medium text-sidebar-foreground shadow-xs hover:bg-surface-muted hover:text-sidebar-foreground"
                    )}
                  >
                    <Link href={href} aria-current={isActive ? "page" : undefined}>
                      <Icon className={cn(isActive ? "text-sidebar-foreground" : "text-muted-foreground")} />
                      <span>{item.label}</span>
                    </Link>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              );
            })}
          </SidebarMenu>
        </SidebarGroup>

        <SidebarGroup>
          <SidebarGroupLabel>Account</SidebarGroupLabel>
          <SidebarMenu>
            <SidebarMenuItem>
              <SidebarMenuButton asChild isActive={pathname === "/settings"} tooltip="Settings">
                <Link href="/settings">
                  <Settings />
                  <span>Settings</span>
                </Link>
              </SidebarMenuButton>
            </SidebarMenuItem>
          </SidebarMenu>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        <NavUser user={session?.user} />
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              className="cursor-pointer rounded-md text-destructive transition-colors duration-150 hover:bg-destructive/10 hover:text-destructive focus-visible:ring-[3px] focus-visible:ring-destructive/40"
              tooltip="Logout"
              onClick={() => signOut({ callbackUrl: "/sign-in" })}
            >
              <LogOut className="size-4" />
              <span>Logout</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}

export function DashboardSidebar(props: React.ComponentProps<typeof Sidebar>) {
  return (
    <React.Suspense
      fallback={
        <div className="hidden w-64 shrink-0 items-center justify-center border-r bg-sidebar md:flex">
          <Spinner className="size-5 text-muted-foreground" />
        </div>
      }
    >
      <DashboardSidebarInner {...props} />
    </React.Suspense>
  );
}
