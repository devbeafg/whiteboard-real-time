export interface User {
  id: string;
  username: string;
  email: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Room {
  id: string;
  name: string;
  invite_code: string;
  is_private: boolean;
  owner_id: string;
  active_users: number;
  max_users: number;
}

export interface RoomParticipant {
  user_id: string;
  username: string;
  color: string;
}

export interface StrokePayload {
  type: 'draw';
  user_id?: string;
  x0: number;
  y0: number;
  x1: number;
  y1: number;
  color: string;
  size: number;
}

export interface CursorPosition {
  user_id: string;
  username: string;
  color: string;
  x: number;
  y: number;
}
