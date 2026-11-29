export interface User {
  id: number;
  username: string;
  email: string;
  role?: string;
  created_at?: string;
  project_count?: number;
  scan_count?: number;
}

export interface AdminStats {
  total_users: number;
  admin_count: number;
  total_projects: number;
  total_scans: number;
  active_connections: number;
  system_status: string;
}

export interface AdminCreateUserRequest {
  username: string;
  email: string;
  password: string;
  role: string;
}

export interface LoginRequest {
  username_or_email: string;
  password: string;
}

export interface RegisterRequest {
  username: string;
  email: string;
  password: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

