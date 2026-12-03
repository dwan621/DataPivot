export interface Department {
  id: string;
  name: string;
  code: string;
  parent_id: string | null;
  path: string;
  sort_order: number;
  description: string | null;
  status: string;
  created_at: string;
  children: Department[];
}

export interface FunctionResource {
  id: string;
  code: string;
  name: string;
  type: string;
  parent_id: string | null;
  route: string | null;
  icon: string | null;
  sort_order: number;
  status: string;
  created_at: string;
  children: FunctionResource[];
}

export interface ApprovalAction {
  id: string;
  action: string;
  actor_id: string;
  note: string | null;
  created_at: string;
}

export interface ApprovalTicket {
  id: string;
  ticket_type: string;
  business_id: string;
  title: string;
  status: string;
  applicant_id: string;
  department_id: string | null;
  payload: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  actions: ApprovalAction[];
}

export interface TicketList {
  items: ApprovalTicket[];
  total: number;
}

export interface Favorite {
  id: string;
  user_id: string;
  resource_type: string;
  resource_id: string;
  title: string;
  route: string | null;
  created_at: string;
}

export interface SearchResult {
  type: string;
  id: string;
  title: string;
  subtitle: string | null;
  route: string | null;
}

export interface SearchResponse {
  items: SearchResult[];
  total: number;
}

export interface Role {
  id: string;
  code: string;
  name: string;
  description: string | null;
  permissions: string[];
}
