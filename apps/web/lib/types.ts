export interface Tokens {
  access_token: string;
  refresh_token?: string | null;
  token_type: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthResponse {
  user: User;
  tokens: Tokens;
}

export interface Workspace {
  id: string;
  name: string;
  owner_id: string;
  created_at: string;
}

export interface DatasetSummary {
  id: string;
  name: string;
  row_count: number;
  column_count: number;
  data_quality_score: number;
  created_at: string;
}

export interface ColumnProfile {
  dtype: string;
  semantic_type: string;
  null_count: number;
  null_pct: number;
  unique_count: number;
  [k: string]: unknown;
}

export interface DatasetDetail extends DatasetSummary {
  workspace_id: string;
  schema_: Record<string, string>;
  columns: Record<string, ColumnProfile>;
  duplicate_rows: number;
  preview: Array<Record<string, unknown>>;
}

export interface Session {
  id: string;
  workspace_id: string;
  title: string;
  dataset_id: string | null;
  created_at: string;
}

export interface ValidationInfo {
  grounded: boolean;
  checked: number;
  ungrounded: number[];
  detail: string;
}

export interface ChatResponse {
  run_id: string;
  status: string;
  answer: string;
  intent: string | null;
  needs_clarification: boolean;
  sql: string | null;
  sql_explanation: string | null;
  columns: string[];
  rows: unknown[][];
  row_count: number;
  validation: ValidationInfo | null;
  citations: Array<Record<string, unknown>>;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
}

export interface Message {
  id: string;
  role: string;
  content: string;
  run_id: string | null;
  extra: Record<string, unknown>;
  created_at: string;
}
