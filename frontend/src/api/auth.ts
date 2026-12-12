import api from './client';
import type {
  AuthTokenResponse,
  CaptchaChallenge,
  ChangePasswordPayload,
  LoginPayload,
  RegisterPayload,
  User,
  UserUpdatePayload,
} from '../types';

/**
 * Request a new image CAPTCHA challenge for login or registration.
 */
export async function getCaptcha(): Promise<CaptchaChallenge> {
  const res = await api.get<CaptchaChallenge>('/auth/captcha');
  return res.data;
}

/**
 * Authenticate an existing user with username/email, password, and CAPTCHA.
 */
export async function login(payload: LoginPayload): Promise<AuthTokenResponse> {
  const res = await api.post<AuthTokenResponse>('/auth/login', payload);
  return res.data;
}

/**
 * Register a new user account with username, email, password, and CAPTCHA.
 */
export async function register(payload: RegisterPayload): Promise<AuthTokenResponse> {
  const res = await api.post<AuthTokenResponse>('/auth/register', payload);
  return res.data;
}

/**
 * Exchange a valid refresh token for a new access token.
 */
export async function refreshAccessToken(
  refreshToken: string
): Promise<{ access_token: string; token_type: string }> {
  const res = await api.post<{ access_token: string; token_type: string }>('/auth/refresh', {
    refresh_token: refreshToken,
  });
  return res.data;
}

/**
 * Fetch the currently authenticated user's profile.
 */
export async function getMe(): Promise<User> {
  const res = await api.get<User>('/auth/me');
  return res.data;
}

/**
 * Update profile details for the authenticated user.
 */
export async function updateProfile(payload: UserUpdatePayload): Promise<User> {
  const res = await api.put<User>('/auth/me', payload);
  return res.data;
}

/**
 * Update password for the authenticated user.
 */
export async function changePassword(
  payload: ChangePasswordPayload
): Promise<{ message: string }> {
  const res = await api.post<{ message: string }>('/auth/change-password', payload);
  return res.data;
}