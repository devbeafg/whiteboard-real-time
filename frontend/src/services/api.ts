import { AuthResponse, Room, User } from '../types';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
export const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000';

async function request<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> || {})
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Erro na requisição' }));
    throw new Error(err.detail || 'Erro inesperado');
  }

  return res.json();
}

export const api = {
  register: (username: string, email: string, password: string) =>
    request<AuthResponse>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username, email, password })
    }),

  login: (email: string, password: string) =>
    request<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password })
    }),

  me: (token: string) => request<User>('/auth/me', {}, token),

  listPublicRooms: (token: string) => request<Room[]>('/rooms/public', {}, token),

  createRoom: (name: string, is_private: boolean, token: string) =>
    request<Room>(
      '/rooms',
      {
        method: 'POST',
        body: JSON.stringify({ name, is_private })
      },
      token
    ),

  joinByCode: (invite_code: string, token: string) =>
    request<Room>(`/rooms/join/${invite_code.trim().toUpperCase()}`, {}, token)
};
