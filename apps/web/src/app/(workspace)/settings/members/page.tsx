"use client";

import * as React from "react";
import { Plus, Upload, UserCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/empty-state";
import { Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import {
  DataTable,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { useSessionContext } from "@/lib/organization-context/provider";
import { hasPermission } from "@/lib/permissions";
import type {
  CreateInvitationRequest,
  CreateOrgUnitRequest,
  CreateRoleRequest,
  EmployeeImportJobResponse,
  EmployeeImportPreviewRequest,
  InvitationResponse,
  MembershipResponse,
  OrgUnitResponse,
  RoleResponse,
  UpdateMembershipRequest,
} from "@/types/api";

export default function TeamAndRolesPage() {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canManageMembers = hasPermission(user.permissions, "members:manage");
  const canManageRoles = hasPermission(user.permissions, "roles:manage");
  const canUpdateOrg = hasPermission(user.permissions, "org:update");

  const [memberships, setMemberships] = React.useState<MembershipResponse[]>([]);
  const [roles, setRoles] = React.useState<RoleResponse[]>([]);
  const [units, setUnits] = React.useState<OrgUnitResponse[]>([]);
  const [invitations, setInvitations] = React.useState<InvitationResponse[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  // Forms
  const [inviteEmail, setInviteEmail] = React.useState("");
  const [inviteName, setInviteName] = React.useState("");
  const [inviteRoleId, setInviteRoleId] = React.useState("");

  const [unitName, setUnitName] = React.useState("");
  const [unitType, setUnitType] = React.useState("team");

  const [roleName, setRoleName] = React.useState("");
  const [roleScope, setRoleScope] = React.useState("team");
  const [rolePerms, setRolePerms] = React.useState("crm:read,crm:write,recordings:read");

  const [csvContent, setCsvContent] = React.useState(
    "email,full_name,role_name,org_unit_name\nananya@acme.in,Ananya Verma,employee,Sales North"
  );
  const [importPreview, setImportPreview] =
    React.useState<EmployeeImportJobResponse | null>(null);
  const actionAbortRef = React.useRef<AbortController | null>(null);

  const load = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const [mList, rList, uList, invList] = await Promise.all([
          bffFetch<MembershipResponse[]>("organizations/memberships", { signal }),
          bffFetch<RoleResponse[]>("organizations/roles", { signal }),
          bffFetch<OrgUnitResponse[]>("organizations/units", { signal }),
          bffFetch<InvitationResponse[]>("organizations/invitations", { signal }),
        ]);
        if (signal?.aborted) return;
        setMemberships(mList ?? []);
        setRoles(rList ?? []);
        setUnits(uList ?? []);
        setInvitations(invList ?? []);
        if (rList && rList.length > 0) {
          setInviteRoleId((prev) =>
            prev && rList.some((r) => r.id === prev) ? prev : rList[0].id
          );
        } else {
          setInviteRoleId("");
        }
      } catch (err) {
        if (signal?.aborted) return;
        setMemberships([]);
        setRoles([]);
        setUnits([]);
        setInvitations([]);
        setInviteRoleId("");
        setError(
          err instanceof ApiClientError ? err.message : "Failed to load team data."
        );
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    []
  );

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setMemberships([]);
    setRoles([]);
    setUnits([]);
    setInvitations([]);
    setInviteRoleId("");
    setImportPreview(null);
    void load(controller.signal);
    return () => controller.abort();
  }, [load, orgSwitchEpoch, user.active_organization_id]);

  async function handleUpdateMembership(
    membershipId: string,
    patch: { role_id?: string; status?: string }
  ) {
    setError(null);
    setNotice(null);
    try {
      await bffFetch<MembershipResponse, UpdateMembershipRequest>(
        `organizations/memberships/${membershipId}`,
        {
        method: "PATCH",
        body: patch,
      });
      setNotice("Membership updated.");
      await load(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to update member."
      );
    }
  }

  async function handleInvite(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await bffFetch<InvitationResponse, CreateInvitationRequest>(
        "organizations/invitations",
        {
        method: "POST",
        body: {
          email: inviteEmail.trim(),
          full_name: inviteName.trim(),
          role_id: inviteRoleId,
        },
      });
      setInviteEmail("");
      setInviteName("");
      setNotice("Invitation created.");
      await load(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to send invitation."
      );
    }
  }

  async function handleCreateUnit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await bffFetch<OrgUnitResponse, CreateOrgUnitRequest>(
        "organizations/units",
        {
        method: "POST",
        body: { name: unitName.trim(), unit_type: unitType },
      });
      setUnitName("");
      setNotice("Org unit created.");
      await load(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to create unit."
      );
    }
  }

  async function handleCreateRole(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await bffFetch<RoleResponse, CreateRoleRequest>("organizations/roles", {
        method: "POST",
        body: {
          name: roleName.trim(),
          scope: roleScope,
          permissions: rolePerms
            .split(",")
            .map((p) => p.trim())
            .filter(Boolean),
        },
      });
      setRoleName("");
      setNotice("Role created.");
      await load(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to create role."
      );
    }
  }

  async function handleImportPreview(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      const preview = await bffFetch<
        EmployeeImportJobResponse,
        EmployeeImportPreviewRequest
      >("organizations/employee-imports/preview", {
          method: "POST",
          body: { csv_content: csvContent },
        }
      );
      setImportPreview(preview);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "CSV preview failed."
      );
    }
  }

  async function handleCommitImport() {
    if (!importPreview) return;
    setError(null);
    try {
      const done = await bffFetch<EmployeeImportJobResponse>(
        `organizations/employee-imports/${importPreview.id}/commit`,
        { method: "POST" }
      );
      setImportPreview(done);
      setNotice("Employee CSV import committed.");
      await load(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "CSV commit failed."
      );
    }
  }

  if (loading) return <Skeleton className="h-64 w-full" />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Team, Units, Roles &amp; Invitations
        </h1>
        <p className="mt-1 text-xs text-[var(--text-muted)]">
          Enforces organization memberships, RBAC scope visibility, and employee onboarding.
        </p>
      </div>

      {error ? (
        <div
          role="alert"
          className="rounded-[var(--radius-md)] border border-[var(--status-negative-border)] bg-[var(--status-negative-bg)] px-4 py-3 text-xs text-[var(--status-negative-text)]"
        >
          {error}
        </div>
      ) : null}
      {notice ? (
        <div className="rounded-[var(--radius-md)] border border-[var(--status-positive-border)] bg-[var(--status-positive-bg)] px-4 py-3 text-xs text-[var(--status-positive-text)]">
          {notice}
        </div>
      ) : null}

      <Tabs defaultValue="members">
        <TabsList className="flex-wrap">
          <TabsTrigger value="members">Members ({memberships.length})</TabsTrigger>
          <TabsTrigger value="units">Org Units ({units.length})</TabsTrigger>
          <TabsTrigger value="roles">Roles ({roles.length})</TabsTrigger>
          <TabsTrigger value="invitations">
            Invitations ({invitations.length})
          </TabsTrigger>
          <TabsTrigger value="import">CSV Onboarding</TabsTrigger>
        </TabsList>

        <TabsContent value="members" className="mt-4">
          <DataTable>
            <TableHead>
              <tr>
                <TableHeaderCell>Member</TableHeaderCell>
                <TableHeaderCell>Email</TableHeaderCell>
                <TableHeaderCell>Role</TableHeaderCell>
                <TableHeaderCell>Status</TableHeaderCell>
              </tr>
            </TableHead>
            <tbody>
              {memberships.map((m) => (
                <TableRow key={m.id}>
                  <TableCell className="font-medium">{m.full_name}</TableCell>
                  <TableCell className="text-xs text-[var(--text-secondary)]">
                    {m.email}
                  </TableCell>
                  <TableCell>
                    {canManageMembers ? (
                      <NativeSelect
                        aria-label={`Role for ${m.full_name}`}
                        value={m.role_id}
                        onChange={(e) =>
                          void handleUpdateMembership(m.id, {
                            role_id: e.target.value,
                          })
                        }
                        className="h-8 w-44 text-xs"
                      >
                        {roles.map((r) => (
                          <option key={r.id} value={r.id}>
                            {r.name} ({r.scope})
                          </option>
                        ))}
                      </NativeSelect>
                    ) : (
                      <Badge variant="brand">{m.role_name}</Badge>
                    )}
                  </TableCell>
                  <TableCell>
                    {canManageMembers ? (
                      <NativeSelect
                        aria-label={`Status for ${m.full_name}`}
                        value={m.status}
                        onChange={(e) =>
                          void handleUpdateMembership(m.id, {
                            status: e.target.value,
                          })
                        }
                        className="h-8 w-32 text-xs"
                      >
                        <option value="active">active</option>
                        <option value="suspended">suspended</option>
                      </NativeSelect>
                    ) : (
                      <Badge variant="neutral">{m.status}</Badge>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </tbody>
          </DataTable>
        </TabsContent>

        <TabsContent value="units" className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Organization Units</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {units.map((u) => (
                <div
                  key={u.id}
                  className="flex items-center justify-between rounded-[var(--radius-sm)] border border-[var(--border-subtle)] p-2.5"
                >
                  <span className="font-medium">{u.name}</span>
                  <Badge variant="neutral">{u.unit_type}</Badge>
                </div>
              ))}
            </CardContent>
          </Card>

          {canUpdateOrg ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Create Org Unit</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleCreateUnit} className="space-y-3">
                  <div>
                    <Label htmlFor="unit-name">Unit Name *</Label>
                    <Input
                      id="unit-name"
                      required
                      value={unitName}
                      onChange={(e) => setUnitName(e.target.value)}
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <Label htmlFor="unit-type">Unit Type</Label>
                    <NativeSelect
                      id="unit-type"
                      value={unitType}
                      onChange={(e) => setUnitType(e.target.value)}
                      className="mt-1"
                    >
                      <option value="team">team</option>
                      <option value="department">department</option>
                      <option value="region">region</option>
                    </NativeSelect>
                  </div>
                  <Button type="submit" size="sm">
                    <Plus className="h-4 w-4" />
                    Add Unit
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : null}
        </TabsContent>

        <TabsContent value="roles" className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">RBAC Roles &amp; Visibility Scopes</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {roles.map((r) => (
                <div
                  key={r.id}
                  className="rounded-[var(--radius-sm)] border border-[var(--border-subtle)] p-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{r.name}</span>
                    <Badge variant="brand">scope: {r.scope}</Badge>
                  </div>
                  <p className="mt-1.5 font-mono text-xs text-[var(--text-muted)]">
                    {r.permissions.join(", ")}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>

          {canManageRoles ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Create Custom Role</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleCreateRole} className="space-y-3">
                  <div>
                    <Label htmlFor="r-name">Role Name *</Label>
                    <Input
                      id="r-name"
                      required
                      value={roleName}
                      onChange={(e) => setRoleName(e.target.value)}
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <Label htmlFor="r-scope">Visibility Scope</Label>
                    <NativeSelect
                      id="r-scope"
                      value={roleScope}
                      onChange={(e) => setRoleScope(e.target.value)}
                      className="mt-1"
                    >
                      <option value="self">self</option>
                      <option value="assigned">assigned</option>
                      <option value="team">team</option>
                      <option value="hierarchy">hierarchy</option>
                      <option value="organization">organization</option>
                    </NativeSelect>
                  </div>
                  <div>
                    <Label htmlFor="r-perms">Permissions (comma-separated)</Label>
                    <Textarea
                      id="r-perms"
                      value={rolePerms}
                      onChange={(e) => setRolePerms(e.target.value)}
                      className="mt-1 font-mono text-xs"
                    />
                  </div>
                  <Button type="submit" size="sm">
                    Create Role
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : null}
        </TabsContent>

        <TabsContent value="invitations" className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Pending &amp; Historical Invitations</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {invitations.map((inv) => (
                <div
                  key={inv.id}
                  className="flex items-center justify-between rounded-[var(--radius-sm)] border border-[var(--border-subtle)] p-2.5"
                >
                  <div>
                    <p className="font-medium">{inv.full_name}</p>
                    <p className="text-[var(--text-muted)]">{inv.email}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="neutral">{inv.status}</Badge>
                    {canManageMembers && inv.status === "pending" ? (
                      <Button
                        size="sm"
                        variant="danger"
                        onClick={() =>
                          void bffFetch(
                            `organizations/invitations/${inv.id}/revoke`,
                            { method: "POST" }
                          ).then(() => load())
                        }
                      >
                        Revoke
                      </Button>
                    ) : null}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          {canManageMembers ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-sm">Invite Team Member</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleInvite} className="space-y-3">
                  <div>
                    <Label htmlFor="inv-fn">Full Name *</Label>
                    <Input
                      id="inv-fn"
                      required
                      value={inviteName}
                      onChange={(e) => setInviteName(e.target.value)}
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <Label htmlFor="inv-em">Email *</Label>
                    <Input
                      id="inv-em"
                      type="email"
                      required
                      value={inviteEmail}
                      onChange={(e) => setInviteEmail(e.target.value)}
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <Label htmlFor="inv-role">Role *</Label>
                    <NativeSelect
                      id="inv-role"
                      value={inviteRoleId}
                      onChange={(e) => setInviteRoleId(e.target.value)}
                      className="mt-1"
                    >
                      {roles.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.name}
                        </option>
                      ))}
                    </NativeSelect>
                  </div>
                  <Button type="submit" size="sm">
                    <UserCheck className="h-4 w-4" />
                    Create Invitation
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : null}
        </TabsContent>

        <TabsContent value="import" className="mt-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-sm">
                <Upload className="h-4 w-4 text-[var(--brand-primary)]" />
                Bulk Employee CSV Import (Preview &amp; Commit)
              </CardTitle>
              <CardDescription>
                Validates rows server-side before creating invitations/memberships.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {!canManageMembers ? (
                <p className="text-xs text-[var(--text-muted)]">
                  Requires <code className="font-mono">members:manage</code> permission.
                </p>
              ) : (
                <form onSubmit={handleImportPreview} className="space-y-3">
                  <div>
                    <Label htmlFor="csv-text">CSV Content</Label>
                    <Textarea
                      id="csv-text"
                      rows={5}
                      value={csvContent}
                      onChange={(e) => setCsvContent(e.target.value)}
                      className="mt-1 font-mono text-xs"
                    />
                  </div>
                  <div className="flex gap-2">
                    <Button type="submit" variant="secondary" size="sm">
                      Validate CSV Preview
                    </Button>
                    {importPreview && importPreview.status !== "committed" ? (
                      <Button
                        type="button"
                        size="sm"
                        onClick={() => void handleCommitImport()}
                      >
                        Commit Import ({importPreview.valid_rows} valid rows)
                      </Button>
                    ) : null}
                  </div>
                </form>
              )}

              {importPreview ? (
                <div className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] p-3 text-xs">
                  <p className="font-semibold">
                    Import Job Status: {importPreview.status} • Valid:{" "}
                    {importPreview.valid_rows} / {importPreview.total_rows} • Invalid:{" "}
                    {importPreview.invalid_rows}
                  </p>
                </div>
              ) : null}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
