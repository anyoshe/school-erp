import api from "@/utils/api";

/**
 * Staff / school users must never use public POST /accounts/users/ (that is
 * for SaaS signup only). Always scope invites to a school.
 */

export interface LoginResponse {
  access: string;
  refresh?: string;
}

export const loginUser = async (email: string, password: string) => {
  const response = await api.post("/accounts/token/", {
    email,
    password,
  });
  return response.data;
};

export interface User {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  is_staff: boolean;
  created_at: string;
  updated_at: string;
}

export const getUsers = async (schoolId: string): Promise<User[]> => {
  if (!schoolId) {
    throw new Error("schoolId is required to list school users");
  }
  const res = await api.get<User[]>(`/accounts/schools/${schoolId}/users/`);
  const data = res.data as any;
  return Array.isArray(data) ? data : data?.results || [];
};

export interface CreateUserPayload {
  email: string;
  password?: string;
  role?: string;
  role_codes?: string[];
  is_active?: boolean;
  is_staff?: boolean;
  first_name?: string;
  last_name?: string;
}

export const createUser = async (
  schoolId: string,
  data: CreateUserPayload
): Promise<User> => {
  if (!schoolId) {
    throw new Error("schoolId is required to invite staff — use school users API only");
  }
  const res = await api.post<User>(
    `/accounts/schools/${schoolId}/users/`,
    data
  );
  return res.data;
};
