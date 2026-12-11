export type DirectoryEntityKey = "account" | "contact" | "lead";

export interface EntityFieldSpec {
  key: string;
  label: string;
  type?: "text" | "email" | "tel" | "url" | "select";
  required?: boolean;
  placeholder?: string;
  options?: string[];
  showInTable?: boolean;
}

export interface DirectoryEntityConfig {
  key: DirectoryEntityKey;
  pluralLabel: string;
  singularLabel: string;
  apiSegment: "accounts" | "contacts" | "leads";
  routeSegment: "accounts" | "contacts" | "leads";
  primaryField: string;
  secondaryField?: string;
  fields: EntityFieldSpec[];
}

export const CRM_ENTITY_CONFIGS: Record<DirectoryEntityKey, DirectoryEntityConfig> = {
  account: {
    key: "account",
    pluralLabel: "Accounts",
    singularLabel: "Account",
    apiSegment: "accounts",
    routeSegment: "accounts",
    primaryField: "name",
    secondaryField: "industry",
    fields: [
      { key: "name", label: "Account Name", required: true, placeholder: "Acme Logistics Pvt Ltd", showInTable: true },
      { key: "industry", label: "Industry", placeholder: "Logistics", showInTable: true },
      { key: "email", label: "Primary Email", type: "email", placeholder: "ops@acme.in", showInTable: true },
      { key: "phone", label: "Phone", type: "tel", placeholder: "+91 98765 43210", showInTable: true },
      { key: "website", label: "Website", type: "url", placeholder: "https://acme.in" },
    ],
  },
  contact: {
    key: "contact",
    pluralLabel: "Contacts",
    singularLabel: "Contact",
    apiSegment: "contacts",
    routeSegment: "contacts",
    primaryField: "full_name",
    secondaryField: "title",
    fields: [
      { key: "full_name", label: "Full Name", required: true, placeholder: "Priya Nair", showInTable: true },
      { key: "title", label: "Role / Title", placeholder: "VP Operations", showInTable: true },
      { key: "email", label: "Email", type: "email", placeholder: "priya@acme.in", showInTable: true },
      { key: "phone", label: "Phone", type: "tel", placeholder: "+91 98200 12345", showInTable: true },
      { key: "account_id", label: "Linked Account UUID", placeholder: "Optional Account UUID" },
    ],
  },
  lead: {
    key: "lead",
    pluralLabel: "Leads",
    singularLabel: "Lead",
    apiSegment: "leads",
    routeSegment: "leads",
    primaryField: "full_name",
    secondaryField: "company_name",
    fields: [
      { key: "full_name", label: "Lead Name", required: true, placeholder: "Rohan Mehta", showInTable: true },
      { key: "company_name", label: "Company", placeholder: "Mehta Retail", showInTable: true },
      {
        key: "status",
        label: "Status",
        type: "select",
        options: ["new", "contacted", "qualified", "disqualified"],
        showInTable: true,
      },
      { key: "source", label: "Source", placeholder: "inbound_web", showInTable: true },
      { key: "email", label: "Email", type: "email", placeholder: "rohan@mehtaretail.in" },
      { key: "phone", label: "Phone", type: "tel", placeholder: "+91 99111 22334" },
    ],
  },
};
