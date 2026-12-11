export type {
  components,
  operations,
  paths,
  webhooks,
  $defs,
} from "./generated/openapi";

import type { components } from "./generated/openapi";

export type ApiSchemas = components["schemas"];
export type ErrorEnvelope = ApiSchemas["ErrorEnvelope"];
