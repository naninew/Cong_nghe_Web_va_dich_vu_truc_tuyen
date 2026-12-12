<template>
  <div class="min-h-screen w-full flex items-center justify-center p-4 bg-surface relative overflow-hidden">
    <!-- Ambient Blur Background -->
    <div class="absolute -top-32 -left-32 w-96 h-96 rounded-full bg-primary-fixed-dim/30 blur-3xl pointer-events-none"></div>
    <div class="absolute -bottom-32 -right-32 w-96 h-96 rounded-full bg-secondary-fixed/30 blur-3xl pointer-events-none"></div>

    <div class="w-full max-w-md bg-surface-container-lowest rounded-2xl p-8 border border-outline-variant/30 shadow-xl relative z-10 flex flex-col gap-5">
      <!-- App Brand Header -->
      <div class="flex flex-col items-center text-center gap-2">
        <div class="w-14 h-14 rounded-2xl bg-primary text-on-primary flex items-center justify-center shadow-lg shadow-primary/20">
          <span class="material-symbols-outlined text-3xl">psychology</span>
        </div>
        <h1 class="text-2xl font-extrabold text-on-surface tracking-tight">Create your Memora account</h1>
        <p class="text-xs text-on-surface-variant max-w-xs">
          Start mastering your decks with FSRS scheduling, Anki import, and interactive quizzes.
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

      <!-- Registration Form -->
      <form @submit.prevent="handleRegister" class="w-full flex flex-col gap-3.5">
        <!-- Username -->
        <div class="flex flex-col gap-1">
          <label for="register-username" class="text-xs font-bold text-on-surface">
            Username <span class="text-error">*</span>
          </label>
          <div class="relative">
            <span class="material-symbols-outlined text-lg text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none">
              badge
            </span>
            <input
              id="register-username"
              v-model.trim="username"
              type="text"
              autocomplete="username"
              required
              minlength="3"
              maxlength="50"
              placeholder="e.g. scholar_alex"
              class="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/50 text-sm text-on-surface placeholder:text-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all"
            />
          </div>
          <span class="text-[11px] text-outline">
            3-50 characters (letters, numbers, underscores, dots, or hyphens).
          </span>
        </div>

        <!-- Email -->
        <div class="flex flex-col gap-1">
          <label for="register-email" class="text-xs font-bold text-on-surface">
            Email <span class="text-error">*</span>
          </label>
          <div class="relative">
            <span class="material-symbols-outlined text-lg text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none">
              mail
            </span>
            <input
              id="register-email"
              v-model.trim="email"
              type="email"
              autocomplete="email"
              required
              placeholder="you@example.com"
              class="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/50 text-sm text-on-surface placeholder:text-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all"
            />
          </div>
        </div>

        <!-- Display Name (Optional) -->
        <div class="flex flex-col gap-1">
          <label for="register-display-name" class="text-xs font-bold text-on-surface">
            Display Name <span class="text-outline font-normal">(optional)</span>
          </label>
          <div class="relative">
            <span class="material-symbols-outlined text-lg text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none">
              person
            </span>
            <input
              id="register-display-name"
              v-model.trim="displayName"
              type="text"
              maxlength="255"
              placeholder="How should we greet you?"
              class="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/50 text-sm text-on-surface placeholder:text-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all"
            />
          </div>
        </div>

        <!-- Password -->
        <div class="flex flex-col gap-1">
          <label for="register-password" class="text-xs font-bold text-on-surface">
            Password <span class="text-error">*</span>
          </label>
          <div class="relative">
            <span class="material-symbols-outlined text-lg text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none">
              lock
            </span>
            <input
              id="register-password"
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              autocomplete="new-password"
              required
              minlength="6"
              maxlength="128"
              placeholder="At least 6 characters"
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

        <!-- Confirm Password -->
        <div class="flex flex-col gap-1">
          <label for="register-confirm-password" class="text-xs font-bold text-on-surface">
            Confirm Password <span class="text-error">*</span>
          </label>
          <div class="relative">
            <span class="material-symbols-outlined text-lg text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none">
              verified_user
            </span>
            <input
              id="register-confirm-password"
              v-model="confirmPassword"
              :type="showPassword ? 'text' : 'password'"
              autocomplete="new-password"
              required
              placeholder="Re-enter your password"
              class="w-full pl-10 pr-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/50 text-sm text-on-surface placeholder:text-outline focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20 transition-all"
            />
          </div>
        </div>

        <!-- Image CAPTCHA Verification -->
        <div v-if="captchaEnabled" class="flex flex-col gap-1">
          <label for="register-captcha" class="text-xs font-bold text-on-surface">
            Verification Code <span class="text-error">*</span>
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
              id="register-captcha"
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
          <span class="material-symbols-outlined text-lg">person_add</span>
          <span>{{ isLoading ? 'Creating Account...' : 'Create Account' }}</span>
        </button>
      </form>

      <!-- Navigation Link to Login -->
      <p class="text-center text-xs text-on-surface-variant">
        Already have an account?
        <router-link to="/login" class="font-bold text-primary hover:underline">
          Sign in
        </router-link>
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import axios from 'axios';
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { useAuthStore } from '../stores/auth';

const USERNAME_REGEX = /^[a-zA-Z0-9_.-]+$/;

const router = useRouter();
const authStore = useAuthStore();

const username = ref('');
const email = ref('');
const displayName = ref('');
const password = ref('');
const confirmPassword = ref('');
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

async function handleRegister(): Promise<void> {
  errorMessage.value = '';

  if (username.value.length < 3 || !USERNAME_REGEX.test(username.value)) {
    errorMessage.value =
      'Username must be 3-50 characters and contain only letters, numbers, underscores, dots, or hyphens.';
    return;
  }

  if (password.value.length < 6) {
    errorMessage.value = 'Password must be at least 6 characters long.';
    return;
  }

  if (password.value !== confirmPassword.value) {
    errorMessage.value = 'Password confirmation does not match.';
    return;
  }

  if (captchaEnabled.value && !captchaCode.value) {
    errorMessage.value = 'Please enter the verification code.';
    return;
  }

  isLoading.value = true;
  try {
    await authStore.register({
      username: username.value,
      email: email.value,
      password: password.value,
      display_name: displayName.value || undefined,
      captcha_token: captchaToken.value,
      captcha_code: captchaCode.value,
    });
    router.push('/dashboard');
  } catch (err) {
    errorMessage.value = extractApiError(err, 'Registration failed. Please check your details and try again.');
    await loadCaptcha();
  } finally {
    isLoading.value = false;
  }
}

onMounted(() => {
  loadCaptcha();
});
</script>