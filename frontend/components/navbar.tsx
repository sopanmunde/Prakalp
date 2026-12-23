"use client";

import Link from "next/link";
import { signOut, useSession } from "next-auth/react";
import { ArrowRight, LogOut, Menu, ShieldCheck } from "lucide-react";
import { Logo } from "@/components/logo";
import { ModeToggle } from "@/components/mode-toggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  NavigationMenu,
  NavigationMenuItem,
  NavigationMenuLink,
  NavigationMenuList,
  navigationMenuTriggerStyle,
} from "@/components/ui/navigation-menu";
import { Separator } from "@/components/ui/separator";
import {
  Sheet,
  SheetClose,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { getRoleHome, ROLE_LABELS } from "@/lib/rbac";
import { cn } from "@/lib/utils";

const NAV_LINK_CLASS = cn(
  navigationMenuTriggerStyle(),
  "bg-transparent text-white/75 transition-colors duration-150 hover:bg-white/10 hover:text-white focus:bg-white/10 focus:text-white focus-visible:ring-2 focus-visible:ring-white/50 focus-visible:outline-none"
);

export default function Nav() {
  const { data: session, status } = useSession();
  const isAuthenticated = status === "authenticated" && Boolean(session?.user);
  const dashboardHref = getRoleHome(session?.user?.role);

  return (
    <nav className="sticky top-0 z-30 h-16 w-full border-b border-white/10 bg-black/90 text-[#f5f2ec] backdrop-blur-md">
      <div className="mx-auto flex h-full max-w-7xl items-center justify-between px-4 sm:border-x sm:border-white/10 sm:px-6">
        <div className="flex w-full min-w-0 items-center justify-between gap-3 sm:gap-4">
          <Link
            href="/"
            aria-label="Prakalp Home"
            className="flex items-center gap-2 rounded-md focus-visible:ring-2 focus-visible:ring-white/50 focus-visible:outline-none"
          >
            <Logo />
          </Link>

          {/* Desktop Navigation */}
          <div className="hidden items-center gap-4 lg:flex">
            <NavigationMenu viewport={false}>
              <NavigationMenuList>
                <NavigationMenuItem>
                  <NavigationMenuLink asChild className={NAV_LINK_CLASS}>
                    <Link href="/#showcase">Disciplines</Link>
                  </NavigationMenuLink>
                </NavigationMenuItem>
                <NavigationMenuItem>
                  <NavigationMenuLink asChild className={NAV_LINK_CLASS}>
                    <Link href="/#workflow">Departments</Link>
                  </NavigationMenuLink>
                </NavigationMenuItem>
                <NavigationMenuItem>
                  <NavigationMenuLink asChild className={NAV_LINK_CLASS}>
                    <Link href="/#faq">FAQ</Link>
                  </NavigationMenuLink>
                </NavigationMenuItem>

                {isAuthenticated && (
                  <NavigationMenuItem>
                    <NavigationMenuLink
                      asChild
                      className={cn(NAV_LINK_CLASS, "gap-1.5 font-medium text-[#f5f2ec]")}
                    >
                      <Link href={dashboardHref}>
                        <ShieldCheck className="size-4 text-emerald-400" />
                        Dashboard
                      </Link>
                    </NavigationMenuLink>
                  </NavigationMenuItem>
                )}
              </NavigationMenuList>
            </NavigationMenu>

            <Separator orientation="vertical" className="h-5 bg-white/15" />

            <div className="flex items-center gap-2.5">
              {isAuthenticated && session?.user?.role && (
                <Badge
                  variant="secondary"
                  className="border-white/15 bg-white/10 text-[#f5f2ec]"
                >
                  {ROLE_LABELS[session.user.role]}
                </Badge>
              )}
              <ModeToggle className="text-white/80 hover:bg-white/10 hover:text-white focus-visible:ring-2 focus-visible:ring-white/50 [&_svg]:text-current" />
              {isAuthenticated ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => signOut({ callbackUrl: "/" })}
                  className="border-white/15 bg-white/5 text-[#f5f2ec] transition-all duration-150 hover:bg-white/15 hover:text-white focus-visible:ring-2 focus-visible:ring-white/50 active:scale-[0.98]"
                >
                  <LogOut className="mr-1.5 size-4" />
                  Sign Out
                </Button>
              ) : (
                <Button
                  size="sm"
                  asChild
                  className="group bg-[#f5f2ec] text-[#000000] transition-all duration-150 hover:bg-[#d8d3c9] focus-visible:ring-2 focus-visible:ring-white/60 focus-visible:ring-offset-2 focus-visible:ring-offset-black active:scale-[0.98]"
                >
                  <Link href="/sign-in">
                    Sign In
                    <ArrowRight className="ml-1.5 size-4 transition-transform duration-150 group-hover:translate-x-1" />
                  </Link>
                </Button>
              )}
            </div>
          </div>

          {/* Mobile Drawer */}
          <div className="flex shrink-0 items-center gap-2 lg:hidden">
            <ModeToggle className="text-white/80 hover:bg-white/10 hover:text-white focus-visible:ring-2 focus-visible:ring-white/50 [&_svg]:text-current" />
            <Sheet>
              <SheetTrigger asChild>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label="Open navigation menu"
                  className="text-[#f5f2ec] hover:bg-white/10 hover:text-white focus-visible:ring-2 focus-visible:ring-white/50"
                >
                  <Menu className="size-5" />
                </Button>
              </SheetTrigger>
              <SheetContent side="right" className="w-[min(18rem,calc(100vw-2rem))]">
                <SheetHeader>
                  <SheetTitle>
                    <Logo />
                  </SheetTitle>
                </SheetHeader>
                <div className="flex flex-col gap-2 px-4">
                  <SheetClose asChild>
                    <Button variant="ghost" className="justify-start" asChild>
                      <Link href="/#showcase">Disciplines</Link>
                    </Button>
                  </SheetClose>
                  <SheetClose asChild>
                    <Button variant="ghost" className="justify-start" asChild>
                      <Link href="/#workflow">Departments</Link>
                    </Button>
                  </SheetClose>
                  <SheetClose asChild>
                    <Button variant="ghost" className="justify-start" asChild>
                      <Link href="/#faq">FAQ</Link>
                    </Button>
                  </SheetClose>

                  {isAuthenticated ? (
                    <>
                      <SheetClose asChild>
                        <Button variant="ghost" className="justify-start" asChild>
                          <Link href={dashboardHref}>
                            <ShieldCheck className="mr-2 size-4 text-primary" />
                            Dashboard
                          </Link>
                        </Button>
                      </SheetClose>
                      {session?.user?.role && (
                        <Badge variant="secondary" className="mx-3 w-fit">
                          {ROLE_LABELS[session.user.role]}
                        </Badge>
                      )}
                      <Separator className="my-2" />
                      <Button
                        variant="outline"
                        className="justify-start"
                        onClick={() => signOut({ callbackUrl: "/" })}
                      >
                        <LogOut className="mr-2 size-4" />
                        Sign Out
                      </Button>
                    </>
                  ) : (
                    <>
                      <Separator className="my-2" />
                      <SheetClose asChild>
                        <Button asChild>
                          <Link href="/sign-in">
                            Sign In
                            <ArrowRight className="ml-1.5 size-4" />
                          </Link>
                        </Button>
                      </SheetClose>
                    </>
                  )}
                </div>
              </SheetContent>
            </Sheet>
          </div>
        </div>
      </div>
    </nav>
  );
}
