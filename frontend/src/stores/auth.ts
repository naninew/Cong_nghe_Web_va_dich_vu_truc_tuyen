import { defineStore } from 'pinia';
import { ref, computed } from 'vue';
import api from '../api/client';
import type { User } from '../types';

export interface RegisterPayload {
  username: string;
  password: string;
  display_name: string;
  email?: string;
  preferred_scheduler?: 'fsrs' | 'sm2';
}

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null);
  const token = ref<string | null>(localStorage.getItem('memora_access_token'));

  const isAuthenticated = computed(() => !!token.value);

  async function login(username: string, password: string) {
    const res = await api.post('/auth/login', { username, password });
    token.value = res.data.access_token;
    user.value = res.data.user;
    localStorage.setItem('memora_access_token', res.data.access_token);
    if (res.data.refresh_token) {
      localStorage.setItem('memora_refresh_token', res.data.refresh_token);
    }
    return res.data;
  }

  async function register(payload: RegisterPayload) {
    const res = await api.post('/auth/register', payload);
    token.value = res.data.access_token;
    user.value = res.data.user;
    localStorage.setItem('memora_access_token', res.data.access_token);
    if (res.data.refresh_token) {
      localStorage.setItem('memora_refresh_token', res.data.refresh_token);
    }
    return res.data;
  }

  async function fetchProfile() {
    if (!token.value) return null;
    try {
      const res = await api.get('/auth/me');
      user.value = res.data;
      return res.data;
    } catch {
      logout();
      return null;
    }
  }

  function logout() {
    token.value = null;
    user.value = null;
    localStorage.removeItem('memora_access_token');
    localStorage.removeItem('memora_refresh_token');
  }

  return {
    user,
    token,
    isAuthenticated,
    login,
    register,
    fetchProfile,
    logout,
  };
});
