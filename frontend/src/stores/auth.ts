import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import * as authApi from '../api/auth';
import { ACCESS_TOKEN_KEY, REFRESH_TOKEN_KEY } from '../api/client';
import type {
  AuthTokenResponse,
  CaptchaChallenge,
  ChangePasswordPayload,
  LoginPayload,
  RegisterPayload,
  User,
  UserUpdatePayload,
} from '../types';

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null);
  const token = ref<string | null>(localStorage.getItem(ACCESS_TOKEN_KEY));
  const refreshToken = ref<string | null>(localStorage.getItem(REFRESH_TOKEN_KEY));
  const captcha = ref<CaptchaChallenge | null>(null);

  const isAuthenticated = computed(() => !!token.value);

  function setSession(authData: AuthTokenResponse): void {
    token.value = authData.access_token;
    refreshToken.value = authData.refresh_token;
    user.value = authData.user;
    localStorage.setItem(ACCESS_TOKEN_KEY, authData.access_token);
    localStorage.setItem(REFRESH_TOKEN_KEY, authData.refresh_token);
  }

  async function fetchCaptcha(): Promise<CaptchaChallenge> {
    const challenge = await authApi.getCaptcha();
    captcha.value = challenge;
    return challenge;
  }

  async function login(payload: LoginPayload): Promise<AuthTokenResponse> {
    const authData = await authApi.login(payload);
    setSession(authData);
    return authData;
  }

  async function register(payload: RegisterPayload): Promise<AuthTokenResponse> {
    const authData = await authApi.register(payload);
    setSession(authData);
    return authData;
  }

  async function fetchProfile(): Promise<User | null> {
    if (!token.value) return null;
    try {
      const profile = await authApi.getMe();
      user.value = profile;
      // Sync reactive token ref in case Axios interceptor refreshed it silently
      token.value = localStorage.getItem(ACCESS_TOKEN_KEY);
      return profile;
    } catch {
      logout();
      return null;
    }
  }

  async function updateProfile(payload: UserUpdatePayload): Promise<User> {
    const updatedUser = await authApi.updateProfile(payload);
    user.value = updatedUser;
    return updatedUser;
  }

  async function changePassword(payload: ChangePasswordPayload): Promise<{ message: string }> {
    return await authApi.changePassword(payload);
  }

  function logout(): void {
    token.value = null;
    refreshToken.value = null;
    user.value = null;
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
  }

  return {
    user,
    token,
    refreshToken,
    captcha,
    isAuthenticated,
    fetchCaptcha,
    login,
    register,
    fetchProfile,
    updateProfile,
    changePassword,
    logout,
  };
});