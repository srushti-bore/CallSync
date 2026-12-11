"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bell,
  Building2,
  CheckSquare,
  ChevronRight,
  GitMerge,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  PhoneCall,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Target,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EmptyState, Skeleton } from "@/components/ui/empty-state";
import { Input, Label, NativeSelect } from "@/components/ui/input";
import { useTheme } from "@/components/theme-provider";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { useSessionContext } from "@/lib/organization-context/provider";
import { hasPermission } from "@/lib/permissions";
import { cn } from "@/lib/utils";
import type { ChangePasswordRequest, CrmSearchResults } from "@/types/api";

export const SUPPORTED_SSE_EVENTS = [
  "connected",
  "recording.job_queued",
  "recording.job_completed",
  "recording.job_failed",
] as const;

interface LiveSseEventItem {
  id: string;
  eventType: string;
  receivedAt: string;
  payloadSummary: string;
}

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  requiredPerm?: string | string[];
}

const NAV_GROUPS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "Overview",
    items: [
      { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard, requiredPerm: "analytics:read" },
      { label: "Analytics", href: "/analytics", icon: BarChart3, requiredPerm: "analytics:read" },
    ],
  },
  {
    title: "Universal CRM",
    items: [
      { label: "Accounts", href: "/crm/accounts", icon: Building2, requiredPerm: "crm:read" },
      { label: "Contacts", href: "/crm/contacts", icon: Users, requiredPerm: "crm:read" },
      { label: "Leads", href: "/crm/leads", icon: UserPlus, requiredPerm: "crm:read" },
      { label: "Opportunities", href: "/crm/opportunities", icon: Target, requiredPerm: "crm:read" },
      { label: "Activities", href: "/crm/activities", icon: Activity, requiredPerm: "crm:read" },
      { label: "Tasks", href: "/crm/tasks", icon: CheckSquare, requiredPerm: "crm:read" },
      { label: "Merge Records", href: "/crm/merge", icon: GitMerge, requiredPerm: "crm:merge" },
    ],
  },
  {
    title: "Call Intelligence",
    items: [
      { label: "Recordings", href: "/calls/recordings", icon: PhoneCall, requiredPerm: "recordings:read" },
      { label: "Processing Jobs", href: "/calls/jobs", icon: Sparkles, requiredPerm: "recordings:read" },
    ],
  },
  {
    title: "Organization & Governance",
    items: [
      { label: "Organization", href: "/settings/organization", icon: Settings, requiredPerm: "org:read" },
      { label: "Team & Roles", href: "/settings/members", icon: Users, requiredPerm: "members:read" },
      { label: "Audit & Security", href: "/settings/audit", icon: ShieldCheck, requiredPerm: ["audit:read", "org:read"] },
    ],
  },
];

export function WorkspaceShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { theme, toggleTheme } = useTheme();
  const {
    user,
    requestedOrganizationId,
    isSwitchingOrg,
    switchError,
    clearSwitchError,
    switchOrganization,
    signOut,
    orgSwitchEpoch,
  } = useSessionContext();

  const [mobileNavOpen, setMobileNavOpen] = React.useState(false);

  // CRM-only header search (V-04.C: transcript search explicitly deferred)
  const [searchQuery, setSearchQuery] = React.useState("");
  const [searchOpen, setSearchOpen] = React.useState(false);
  const [searchResults, setSearchResults] = React.useState<CrmSearchResults | null>(null);
  const [searching, setSearching] = React.useState(false);
  const [searchError, setSearchError] = React.useState<string | null>(null);

  // Ephemeral SSE status stream panel (V-04.B: NOT a persisted notification inbox)
  const [sseOpen, setSseOpen] = React.useState(false);
  const [sseState, setSseState] = React.useState<"connecting" | "live" | "offline">("connecting");
  const [sseEvents, setSseEvents] = React.useState<LiveSseEventItem[]>([]);

  // Change password dialog
  const [pwdDialogOpen, setPwdDialogOpen] = React.useState(false);
  const [currentPassword, setCurrentPassword] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");
  const [pwdFeedback, setPwdFeedback] = React.useState<string | null>(null);
  const [pwdSaving, setPwdSaving] = React.useState(false);

  React.useEffect(() => {
    setMobileNavOpen(false);
  }, [pathname]);

  const epochRef = React.useRef(orgSwitchEpoch);
  epochRef.current = orgSwitchEpoch;
  const searchAbortRef = React.useRef<AbortController | null>(null);

  React.useEffect(() => {
    searchAbortRef.current?.abort();
    searchAbortRef.current = null;
    setSearchResults(null);
    setSearchQuery("");
    setSearchError(null);
    setSearchOpen(false);
    setSearching(false);
    setSseEvents([]);
  }, [orgSwitchEpoch, user.active_organization_id]);

  React.useEffect(() => {
    if (isSwitchingOrg) {
      searchAbortRef.current?.abort();
      searchAbortRef.current = null;
      setSearchResults(null);
      setSearchOpen(false);
      setSearching(false);
    }
  }, [isSwitchingOrg]);

  // Connect live SSE processing stream for current active organization
  React.useEffect(() => {
    if (!user.active_organization_id) {
      setSseState("offline");
      return;
    }
    setSseState("connecting");
    const source = new EventSource("/api/events/stream");

    const appendEvent = (eventType: string, rawData: string) => {
      let summary = rawData;
      try {
        const parsed = JSON.parse(rawData) as Record<string, unknown>;
        const recId =
          typeof parsed.recording_id === "string"
            ? parsed.recording_id.slice(0, 8)
            : null;
        const jobId =
          typeof parsed.job_run_id === "string"
            ? parsed.job_run_id.slice(0, 8)
            : null;
        const status =
          typeof parsed.status === "string" ? parsed.status : null;
        const errCode =
          typeof parsed.error_code === "string" ? parsed.error_code : null;
        const parts = [
          recId ? `rec ${recId}` : null,
          jobId ? `job ${jobId}` : null,
          status,
          errCode,
        ].filter(Boolean);
        if (parts.length > 0) {
          summary = parts.join(" • ");
        } else if (typeof parsed.message === "string") {
          summary = parsed.message;
        }
      } catch {
        // Keep raw payload string
      }
      setSseEvents((prev) => [
        {
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          eventType,
          receivedAt: new Date().toLocaleTimeString(),
          payloadSummary: summary,
        },
        ...prev.slice(0, 14),
      ]);
    };

    source.onopen = () => setSseState("live");
    source.onmessage = (evt) => appendEvent("status_update", evt.data);

    const handleConnected = () => {
      setSseState("live");
    };
    const namedListeners = new Map<string, (evt: Event) => void>();

    if (typeof source.addEventListener === "function") {
      source.addEventListener("connected", handleConnected);
      for (const evtName of SUPPORTED_SSE_EVENTS) {
        if (evtName === "connected") continue;
        const listener = (evt: Event) => {
          const msgEvt = evt as MessageEvent<string>;
          appendEvent(evtName, msgEvt.data ?? "");
        };
        namedListeners.set(evtName, listener);
        source.addEventListener(evtName, listener);
      }
    }

    source.onerror = () => {
      setSseState("offline");
    };
    return () => {
      if (typeof source.removeEventListener === "function") {
        source.removeEventListener("connected", handleConnected);
        for (const [evtName, listener] of namedListeners.entries()) {
          source.removeEventListener(evtName, listener);
        }
      }
      source.close();
    };
  }, [user.active_organization_id, orgSwitchEpoch]);

  async function handleCrmSearch(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = searchQuery.trim();
    if (!trimmed) return;
    searchAbortRef.current?.abort();
    const controller = new AbortController();
    searchAbortRef.current = controller;
    const requestEpoch = epochRef.current;

    setSearchOpen(true);
    setSearching(true);
    setSearchError(null);
    try {
      const data = await bffFetch<CrmSearchResults>(
        `crm/search?q=${encodeURIComponent(trimmed)}&limit=10`,
        { signal: controller.signal }
      );
      if (controller.signal.aborted || requestEpoch !== epochRef.current) return;
      setSearchResults(data);
    } catch (err) {
      if (controller.signal.aborted || requestEpoch !== epochRef.current) return;
      setSearchResults(null);
      setSearchError(
        err instanceof ApiClientError ? err.message : "Unable to search CRM records."
      );
    } finally {
      if (!controller.signal.aborted && requestEpoch === epochRef.current) {
        setSearching(false);
      }
    }
  }

  async function handleChangePassword(e: React.FormEvent) {
    e.preventDefault();
    setPwdSaving(true);
    setPwdFeedback(null);
    try {
      await bffFetch<{ message?: string }, ChangePasswordRequest>("change-password", {
        method: "POST",
        body: { current_password: currentPassword, new_password: newPassword },
        isAuthRoute: true,
      });
      setPwdFeedback("Password updated. Redirecting to sign in…");
      setCurrentPassword("");
      setNewPassword("");
      setPwdDialogOpen(false);
      router.replace("/sign-in");
      router.refresh();
    } catch (err) {
      setPwdFeedback(
        err instanceof ApiClientError ? err.message : "Failed to update password."
      );
    } finally {
      setPwdSaving(false);
    }
  }

  const renderNav = () => (
    <nav aria-label="Primary Workspace Navigation" className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
      {NAV_GROUPS.map((group) => {
        const visibleItems = group.items.filter(
          (item) => !item.requiredPerm || hasPermission(user.permissions, item.requiredPerm)
        );
        if (visibleItems.length === 0) return null;
        return (
          <div key={group.title}>
            <p className="px-2.5 pb-1.5 text-xs font-semibold text-[var(--text-muted)]">
              {group.title}
            </p>
            <ul className="space-y-1">
              {visibleItems.map((item) => {
                const active =
                  pathname === item.href ||
                  (item.href !== "/dashboard" && pathname.startsWith(`${item.href}/`));
                const Icon = item.icon;
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className={cn(
                        "flex items-center justify-between rounded-[var(--radius-md)] px-3 py-2 text-sm font-medium transition-colors",
                        active
                          ? "bg-[var(--brand-primary-soft)] text-[var(--claim-stated-text)]"
                          : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface)] hover:text-[var(--text-primary)]"
                      )}
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon className="h-4 w-4 shrink-0" />
                        <span>{item.label}</span>
                      </span>
                      {active ? <ChevronRight className="h-3.5 w-3.5 opacity-70" /> : null}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        );
      })}
    </nav>
  );

  return (
    <div className="flex min-h-screen bg-[var(--bg-app)]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-sidebar)] lg:flex">
        <div className="flex h-16 items-center justify-between border-b border-[var(--border-subtle)] px-4">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-[var(--radius-md)] bg-[var(--brand-primary)] text-sm font-bold text-[var(--text-on-brand)]">
              CS
            </span>
            <div>
              <p className="text-sm font-semibold tracking-tight text-[var(--text-primary)]">
                CallSync
              </p>
              <p className="text-xs text-[var(--text-muted)]">
                CRM &amp; Call Intelligence
              </p>
            </div>
          </Link>
        </div>
        {renderNav()}
        <div className="border-t border-[var(--border-subtle)] p-3 text-xs">
          <div className="rounded-[var(--radius-md)] bg-[var(--bg-surface)] p-2.5 border border-[var(--border-subtle)]">
            <p className="truncate font-medium text-[var(--text-primary)]">{user.full_name}</p>
            <p className="truncate text-xs text-[var(--text-muted)]">{user.email}</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {user.active_role ? <Badge variant="brand">{user.active_role}</Badge> : null}
              {user.active_scope ? <Badge variant="neutral">Scope: {user.active_scope}</Badge> : null}
            </div>
          </div>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/40"
            onClick={() => setMobileNavOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col bg-[var(--bg-sidebar)] border-r border-[var(--border-subtle)]">
            <div className="flex h-14 items-center justify-between border-b border-[var(--border-subtle)] px-4">
              <span className="text-sm font-semibold">CallSync Navigation</span>
              <Button
                variant="ghost"
                size="icon"
                aria-label="Close navigation"
                onClick={() => setMobileNavOpen(false)}
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
            {user.memberships.length > 0 ? (
              <div className="border-b border-[var(--border-subtle)] p-3">
                <Label htmlFor="mobile-org-switcher" className="block mb-1">
                  Active Organization
                </Label>
                <NativeSelect
                  id="mobile-org-switcher"
                  value={requestedOrganizationId ?? user.active_organization_id ?? ""}
                  aria-busy={isSwitchingOrg}
                  onChange={(e) => {
                    setMobileNavOpen(false);
                    void switchOrganization(e.target.value);
                  }}
                  className="h-9 w-full text-xs font-medium"
                >
                  {user.memberships.map((m) => (
                    <option key={m.organization_id} value={m.organization_id}>
                      {m.organization_name} ({m.role_name})
                    </option>
                  ))}
                </NativeSelect>
              </div>
            ) : null}
            {renderNav()}
          </aside>
        </div>
      ) : null}

      {/* Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/95 px-4 backdrop-blur-xs sm:px-6">
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <Button
              variant="ghost"
              size="icon"
              className="lg:hidden"
              aria-label="Open navigation menu"
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </Button>

            {/* CRM Search (Transcript search explicitly excluded per V-04.C) */}
            {hasPermission(user.permissions, "crm:read") ? (
              <form onSubmit={handleCrmSearch} className="relative flex w-full max-w-sm items-center">
                <Search className="pointer-events-none absolute left-3 h-4 w-4 text-[var(--text-muted)]" />
                <Input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search CRM accounts, contacts, leads, deals…"
                  aria-label="Search CRM records"
                  className="pl-9 pr-3"
                />
              </form>
            ) : null}
          </div>

          <div className="flex items-center gap-2">
            {/* Organization Switcher */}
            {user.memberships.length > 0 ? (
              <div className="hidden sm:block">
                <label htmlFor="org-switcher" className="sr-only">
                  Active Organization
                </label>
                <NativeSelect
                  id="org-switcher"
                  value={requestedOrganizationId ?? user.active_organization_id ?? ""}
                  aria-busy={isSwitchingOrg}
                  onChange={(e) => void switchOrganization(e.target.value)}
                  className="h-9 max-w-[200px] text-xs font-medium"
                >
                  {user.memberships.map((m) => (
                    <option key={m.organization_id} value={m.organization_id}>
                      {m.organization_name} ({m.role_name})
                    </option>
                  ))}
                </NativeSelect>
              </div>
            ) : null}

            {/* Live SSE Processing Stream (V-04.B: explicitly NOT a persisted inbox) */}
            <div className="relative">
              <Button
                variant="secondary"
                size="icon"
                aria-label="Live processing status events"
                onClick={() => setSseOpen((v) => !v)}
              >
                <Bell className="h-4 w-4" />
              </Button>
              <span
                aria-hidden
                className={cn(
                  "absolute right-1.5 top-1.5 h-2 w-2 rounded-full",
                  sseState === "live"
                    ? "bg-[var(--status-positive-text)]"
                    : sseState === "connecting"
                      ? "bg-[var(--status-warning-text)]"
                      : "bg-[var(--border-strong)]"
                )}
              />
              {sseOpen ? (
                <div className="absolute right-0 mt-2 w-80 rounded-[var(--radius-lg)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 shadow-[var(--shadow-popover)] z-50">
                  <div className="flex items-center justify-between border-b border-[var(--border-subtle)] pb-2">
                    <div>
                      <p className="text-xs font-semibold text-[var(--text-primary)]">
                        Live Processing Stream
                      </p>
                      <p className="text-xs text-[var(--text-muted)]">
                        Session SSE feed ({sseState}). Persisted notification inbox is deferred.
                      </p>
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      aria-label="Close live stream panel"
                      onClick={() => setSseOpen(false)}
                    >
                      <X className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                  <div className="mt-3 max-h-60 space-y-2 overflow-y-auto">
                    {sseEvents.length === 0 ? (
                      <p className="py-4 text-center text-xs text-[var(--text-muted)]">
                        Listening for live recording and AI status events in this session…
                      </p>
                    ) : (
                      sseEvents.map((ev) => (
                        <div
                          key={ev.id}
                          className="rounded-[var(--radius-sm)] border border-[var(--border-subtle)] bg-[var(--bg-surface-muted)] p-2 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium text-[var(--text-primary)]">
                              {ev.eventType}
                            </span>
                            <span className="tabular-nums text-xs text-[var(--text-muted)]">
                              {ev.receivedAt}
                            </span>
                          </div>
                          <p className="mt-0.5 break-words text-xs text-[var(--text-secondary)]">
                            {ev.payloadSummary}
                          </p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              ) : null}
            </div>

            <Button
              variant="secondary"
              size="icon"
              aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
              onClick={toggleTheme}
            >
              {theme === "light" ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
            </Button>

            <Button
              variant="secondary"
              size="icon"
              aria-label="Change password"
              onClick={() => setPwdDialogOpen(true)}
            >
              <KeyRound className="h-4 w-4" />
            </Button>

            <Button
              variant="ghost"
              size="sm"
              onClick={() => void signOut()}
              className="hidden sm:inline-flex"
            >
              <LogOut className="h-4 w-4" />
              <span>Sign out</span>
            </Button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          {switchError ? (
            <div
              role="alert"
              className="mb-4 flex items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--status-negative-border)] bg-[var(--status-negative-bg)] px-4 py-3 text-xs text-[var(--status-negative-text)]"
            >
              <span>{switchError}</span>
              <Button
                variant="ghost"
                size="sm"
                onClick={clearSwitchError}
                aria-label="Dismiss organization switch error"
              >
                Dismiss
              </Button>
            </div>
          ) : null}

          {isSwitchingOrg ? (
            <div role="status" className="space-y-4">
              <p className="text-xs font-medium text-[var(--text-secondary)]">
                Switching organization context and invalidating prior tenant cache…
              </p>
              <Skeleton className="h-28 w-full" />
              <Skeleton className="h-64 w-full" />
            </div>
          ) : !user.active_organization_id ? (
            <EmptyState
              title="No active organization selected"
              description="Select a workspace from the organization switcher or accept an invitation."
            />
          ) : (
            <React.Fragment
              key={`${user.active_organization_id}-${orgSwitchEpoch}`}
            >
              {children}
            </React.Fragment>
          )}
        </main>
      </div>

      {/* CRM Search Results Dialog */}
      <Dialog open={searchOpen} onOpenChange={setSearchOpen}>
        <DialogContent
          title="CRM Search Results"
          description="Searches Accounts, Contacts, Leads, and Opportunities via GET /crm/search. Full-text transcript search is deferred."
        >
          {searching ? (
            <p className="text-xs text-[var(--text-muted)]">Searching CRM records…</p>
          ) : searchError ? (
            <p className="text-xs text-[var(--status-negative-text)]">{searchError}</p>
          ) : searchResults ? (
            <div className="space-y-4 text-xs">
              {(
                [
                  { key: "accounts", label: "Accounts", path: "/crm/accounts", rows: searchResults.accounts },
                  { key: "contacts", label: "Contacts", path: "/crm/contacts", rows: searchResults.contacts },
                  { key: "leads", label: "Leads", path: "/crm/leads", rows: searchResults.leads },
                  { key: "opportunities", label: "Opportunities", path: "/crm/opportunities", rows: searchResults.opportunities },
                ] as const
              ).map((group) => (
                <div key={group.key}>
                  <p className="mb-1.5 font-semibold text-[var(--text-secondary)]">
                    {group.label} ({group.rows.length})
                  </p>
                  {group.rows.length === 0 ? (
                    <p className="text-[var(--text-muted)]">No matching {group.label.toLowerCase()}.</p>
                  ) : (
                    <ul className="space-y-1">
                      {group.rows.map((r) => (
                        <li key={r.id}>
                          <button
                            type="button"
                            onClick={() => {
                              setSearchOpen(false);
                              router.push(`${group.path}/${r.id}`);
                            }}
                            className="flex w-full items-center justify-between rounded-[var(--radius-sm)] border border-[var(--border-subtle)] px-3 py-2 text-left hover:bg-[var(--brand-primary-tint)] cursor-pointer"
                          >
                            <span className="font-medium text-[var(--text-primary)]">
                              {"name" in r ? r.name : "full_name" in r ? r.full_name : r.title}
                            </span>
                            <ChevronRight className="h-3.5 w-3.5 text-[var(--text-muted)]" />
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          ) : null}
        </DialogContent>
      </Dialog>

      {/* Change Password Dialog */}
      <Dialog open={pwdDialogOpen} onOpenChange={setPwdDialogOpen}>
        <DialogContent
          title="Change Password"
          description="Updates your account password via POST /auth/change-password."
        >
          <form onSubmit={handleChangePassword} className="space-y-3">
            <div>
              <Label htmlFor="cp-current">Current Password</Label>
              <Input
                id="cp-current"
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="mt-1"
              />
            </div>
            <div>
              <Label htmlFor="cp-new">New Password</Label>
              <Input
                id="cp-new"
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="mt-1"
              />
            </div>
            {pwdFeedback ? (
              <p className="text-xs text-[var(--text-secondary)]">{pwdFeedback}</p>
            ) : null}
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setPwdDialogOpen(false)}>
                Close
              </Button>
              <Button type="submit" disabled={pwdSaving}>
                {pwdSaving ? "Updating…" : "Update Password"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
