<template>
  <div class="min-h-screen w-full flex items-center justify-center p-4 bg-surface relative overflow-hidden">
    <!-- Ambient Blur Background -->
    <div class="absolute -top-32 -left-32 w-96 h-96 rounded-full bg-primary-fixed-dim/30 blur-3xl pointer-events-none"></div>
    <div class="absolute -bottom-32 -right-32 w-96 h-96 rounded-full bg-secondary-fixed/30 blur-3xl pointer-events-none"></div>

    <div class="w-full max-w-md bg-surface-container-lowest rounded-2xl p-8 border border-outline-variant/30 shadow-xl relative z-10 flex flex-col gap-6">
      <!-- App Brand Header -->
      <div class="flex flex-col items-center text-center gap-2">
        <div class="w-14 h-14 rounded-2xl bg-primary text-on-primary flex items-center justify-center shadow-lg shadow-primary/20">
          <span class="material-symbols-outlined text-3xl">psychology</span>
        </div>
        <h1 class="text-2xl font-extrabold text-on-surface tracking-tight">Welcome back to Memora</h1>
        <p class="text-xs text-on-surface-variant max-w-xs">
          Sign in with your username or email to continue your spaced-repetition training.
        </p>
      </div>

      <!-- Error Alert Banner -->
      <div
        v-if="errorMessage"
        role="alert"
        class="p-3 rounded-xl bg-error-container/80 border border-error/30 text-on-error-container text-xs font-medium flex items-start gap-2"
      >
        <span class="material-symbols-outlined text-base shrink-0 mt-0.5">error</span>
        <span>{{ errorMessage }}</span>
      </div>

      <!-- Credential Login Form -->
      <form @submit.prevent="handleLogin" class="w-full flex flex-col gap-4">
        <!-- Field 1: Username or Email -->
        <div class="flex flex-col gap-1.5">
          <label for="login-identifier" class="text-xs font-bold text-on-surface">
            Username or Email
          </label>
          <div class="relative">
            <span class="material-symbols-outlined text-lg text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none">
              person
            </span>
            <input
              id="login-identifier"
              v-model.trim="identifier"
              type="text"
              autocomplete="username"
              required
              placeholder="Enter your username or email"
              class="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/50 text-sm text-on-surface placeholder:text-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all"
            />
          </div>
        </div>

        <!-- Field 2: Password -->
        <div class="flex flex-col gap-1.5">
          <label for="login-password" class="text-xs font-bold text-on-surface">
            Password
          </label>
          <div class="relative">
            <span class="material-symbols-outlined text-lg text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none">
              lock
            </span>
            <input
              id="login-password"
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              autocomplete="current-password"
              required
              placeholder="Enter your password"
              class="w-full pl-10 pr-10 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/50 text-sm text-on-surface placeholder:text-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all"
            />
            <button
              type="button"
              @click="showPassword = !showPassword"
              :aria-label="showPassword ? 'Hide password' : 'Show password'"
              class="absolute right-3 top-1/2 -translate-y-1/2 text-outline hover:text-on-surface transition-colors flex items-center"
            >
              <span class="material-symbols-outlined text-lg">
                {{ showPassword ? 'visibility_off' : 'visibility' }}
              </span>
            </button>
          </div>
        </div>

        <!-- Field 3: Image CAPTCHA Verification -->
        <div v-if="captchaEnabled" class="flex flex-col gap-1.5">
          <label for="login-captcha" class="text-xs font-bold text-on-surface">
            Verification Code
          </label>
          <div class="flex items-center gap-2">
            <div class="h-12 w-40 rounded-xl border border-outline-variant/50 bg-surface-container-low overflow-hidden flex items-center justify-center shrink-0">
              <img
                v-if="captchaImage"
                :src="captchaImage"
                alt="Security CAPTCHA"
                class="h-full w-full object-contain select-none"
              />
              <span v-else class="text-[11px] text-outline">Loading...</span>
            </div>

            <button
              type="button"
              @click="loadCaptcha"
              :disabled="isCaptchaLoading"
              title="Refresh verification code"
              aria-label="Refresh verification code"
              class="h-12 w-12 rounded-xl border border-outline-variant/50 bg-surface-container-low hover:bg-surface-container text-on-surface-variant flex items-center justify-center transition-colors shrink-0 disabled:opacity-50"
            >
              <span
                class="material-symbols-outlined text-xl"
                :class="{ 'animate-spin': isCaptchaLoading }"
              >
                refresh
              </span>
            </button>

            <input
              id="login-captcha"
              v-model.trim="captchaCode"
              type="text"
              maxlength="10"
              autocomplete="off"
              required
              placeholder="Code"
              class="w-full h-12 px-3 rounded-xl bg-surface-container-low border border-outline-variant/50 text-sm font-mono uppercase tracking-widest text-on-surface placeholder:font-sans placeholder:normal-case placeholder:tracking-normal placeholder:text-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all"
            />
          </div>
        </div>

        <!-- Submit Button -->
        <button
          type="submit"
          :disabled="isLoading"
          class="w-full mt-1 py-3.5 px-4 rounded-xl bg-primary text-on-primary font-bold text-sm shadow-[0_3px_0_0_#1a0f91] active:translate-y-[2px] active:shadow-none hover:bg-primary-container transition-all flex items-center justify-center gap-2 disabled:opacity-60 disabled:pointer-events-none"
        >
          <span class="material-symbols-outlined text-lg">login</span>
          <span>{{ isLoading ? 'Signing In...' : 'Sign In' }}</span>
        </button>
      </form>

      <!-- Navigation Link to Register -->
      <p class="text-center text-xs text-on-surface-variant">
        Don't have an account?
        <router-link to="/register" class="font-bold text-primary hover:underline">
          Create an account
        </router-link>
      </p>

      <!-- Feature Highlight Tags -->
      <div class="pt-4 border-t border-surface-container-high/40 w-full flex items-center justify-around text-[11px] text-outline font-semibold">
        <span class="flex items-center gap-1">
          <span class="material-symbols-outlined text-sm text-secondary">check</span>
          <span>Anki Dataset 100%</span>
        </span>
        <span class="flex items-center gap-1">
          <span class="material-symbols-outlined text-sm text-secondary">check</span>
          <span>4-Option Quiz</span>
        </span>
        <span class="flex items-center gap-1">
          <span class="material-symbols-outlined text-sm text-secondary">check</span>
          <span>FSRS Engine</span>
        </span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import axios from 'axios';
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { useAuthStore } from '../stores/auth';

const router = useRouter();
const authStore = useAuthStore();

const identifier = ref('');
const password = ref('');
const showPassword = ref(false);

const captchaToken = ref('');
const captchaImage = ref('');
const captchaCode = ref('');
const captchaEnabled = ref(true);

const isLoading = ref(false);
const isCaptchaLoading = ref(false);
const errorMessage = ref('');

function extractApiError(err: unknown, fallback: string): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail;
    if (typeof detail === 'string' && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      return detail.map((item: { msg?: string }) => item.msg || fallback).join(', ');
    }
  }
  return fallback;
}

async function loadCaptcha(): Promise<void> {
  isCaptchaLoading.value = true;
  try {
    const challenge = await authStore.fetchCaptcha();
    captchaToken.value = challenge.captcha_token;
    captchaImage.value = challenge.image_base64;
    captchaEnabled.value = challenge.enabled;
    captchaCode.value = '';
  } catch (err) {
    errorMessage.value = extractApiError(err, 'Unable to load verification code. Please try again.');
  } finally {
    isCaptchaLoading.value = false;
  }
}

async function handleLogin(): Promise<void> {
  errorMessage.value = '';

  if (!identifier.value || !password.value) {
    errorMessage.value = 'Please enter both your username/email and password.';
    return;
  }

  if (captchaEnabled.value && !captchaCode.value) {
    errorMessage.value = 'Please enter the verification code.';
    return;
  }

  isLoading.value = true;
  try {
    await authStore.login({
      identifier: identifier.value,
      password: password.value,
      captcha_token: captchaToken.value,
      captcha_code: captchaCode.value,
    });
    router.push('/dashboard');
  } catch (err) {
    errorMessage.value = extractApiError(err, 'Sign-in failed. Please check your credentials.');
    await loadCaptcha();
  } finally {
    isLoading.value = false;
  }
}

onMounted(() => {
  loadCaptcha();
});
</script>