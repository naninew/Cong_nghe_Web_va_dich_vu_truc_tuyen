<template>
  <div class="w-full max-w-4xl mx-auto px-4 sm:px-8 py-8 flex flex-col gap-8 pb-24 lg:pb-8">
    <!-- Header -->
    <div>
      <h1 class="text-2xl font-extrabold text-on-surface tracking-tight">Account Profile & Settings</h1>
      <p class="text-xs text-on-surface-variant">
        Manage your account details, daily study target, and password security.
      </p>
    </div>

    <!-- User Profile Overview Card -->
    <div class="bg-surface-container-lowest rounded-2xl p-6 border border-outline-variant/20 shadow-sm flex flex-col sm:flex-row items-center sm:items-start gap-6">
      <!-- Avatar with Ring -->
      <div class="relative group">
        <img
          :src="authStore.user?.avatar_url || selectedAvatar"
          alt="User Avatar"
          class="w-24 h-24 rounded-full object-cover ring-4 ring-primary/20 shadow-md"
        />
      </div>

      <!-- Info & Stats -->
      <div class="flex-1 flex flex-col items-center sm:items-start gap-2 text-center sm:text-left">
        <div class="flex items-center gap-3 flex-wrap justify-center sm:justify-start">
          <h2 class="text-xl font-bold text-on-surface">{{ authStore.user?.display_name || 'Scholar' }}</h2>
          <span class="px-2.5 py-0.5 rounded-full bg-primary-fixed text-on-primary-fixed text-[11px] font-bold uppercase tracking-wider">
            {{ authStore.user?.role || 'User' }}
          </span>
        </div>
        <div class="flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-3 text-xs text-outline font-mono">
          <span v-if="authStore.user?.username">@{{ authStore.user.username }}</span>
          <span v-if="authStore.user?.username" class="hidden sm:inline">•</span>
          <span>{{ authStore.user?.email }}</span>
        </div>

        <!-- Mini Stats -->
        <div class="flex items-center gap-4 mt-3">
          <div class="flex items-center gap-1.5 px-3 py-1 rounded-xl bg-surface-container-low text-xs font-bold text-on-surface">
            <span class="material-symbols-outlined text-amber-700 text-base">local_fire_department</span>
            <span>{{ authStore.user?.streak_days || 0 }} Days Streak</span>
          </div>

          <div class="flex items-center gap-1.5 px-3 py-1 rounded-xl bg-surface-container-low text-xs font-bold text-on-surface">
            <span class="material-symbols-outlined text-secondary text-base">bolt</span>
            <span>{{ authStore.user?.xp || 0 }} XP</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Edit Profile Information Section -->
    <form
      @submit.prevent="saveProfile"
      class="bg-surface-container-lowest rounded-2xl p-6 border border-outline-variant/20 shadow-sm flex flex-col gap-6"
    >
      <h3 class="font-bold text-base text-on-surface">Edit Profile</h3>

      <!-- Profile Status Alert -->
      <div
        v-if="profileFeedback"
        role="alert"
        class="p-3 rounded-xl text-xs font-medium flex items-start gap-2 border"
        :class="
          profileFeedback.type === 'success'
            ? 'bg-secondary-container/60 border-secondary/30 text-on-secondary-container'
            : 'bg-error-container/80 border-error/30 text-on-error-container'
        "
      >
        <span class="material-symbols-outlined text-base shrink-0 mt-0.5">
          {{ profileFeedback.type === 'success' ? 'check_circle' : 'error' }}
        </span>
        <span>{{ profileFeedback.message }}</span>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <!-- Username Input -->
        <div class="flex flex-col gap-1.5">
          <label for="profile-username" class="text-xs font-bold text-on-surface-variant">Username</label>
          <input
            id="profile-username"
            v-model.trim="username"
            type="text"
            minlength="3"
            maxlength="50"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
            placeholder="e.g. scholar_alex"
          />
          <span class="text-[11px] text-outline">
            3-50 characters (letters, numbers, underscores, dots, or hyphens).
          </span>
        </div>

        <!-- Display Name Input -->
        <div class="flex flex-col gap-1.5">
          <label for="profile-display-name" class="text-xs font-bold text-on-surface-variant">Display Name</label>
          <input
            id="profile-display-name"
            v-model.trim="displayName"
            type="text"
            required
            maxlength="255"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
            placeholder="Enter your display name"
          />
        </div>
      </div>

      <!-- Avatar Presets Gallery -->
      <div class="flex flex-col gap-2">
        <label class="text-xs font-bold text-on-surface-variant">Choose Avatar Preset</label>
        <div class="flex items-center gap-3 flex-wrap">
          <button
            v-for="(url, idx) in avatarPresets"
            :key="idx"
            type="button"
            @click="selectedAvatar = url"
            class="w-12 h-12 rounded-full overflow-hidden cursor-pointer ring-2 transition-all"
            :class="selectedAvatar === url ? 'ring-primary scale-105' : 'ring-transparent hover:ring-outline'"
          >
            <img :src="url" alt="Avatar Preset" class="w-full h-full object-cover" />
          </button>
        </div>
      </div>

      <!-- Custom Avatar URL -->
      <div class="flex flex-col gap-1.5">
        <label for="profile-avatar-url" class="text-xs font-bold text-on-surface-variant">
          Or Custom Avatar Image URL
        </label>
        <input
          id="profile-avatar-url"
          v-model.trim="selectedAvatar"
          type="text"
          maxlength="1024"
          class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary max-w-lg"
          placeholder="https://..."
        />
      </div>

      <!-- Study Preferences -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-4 border-t border-surface-container-high/40">
        <div class="flex flex-col gap-1.5">
          <label for="profile-daily-goal" class="text-xs font-bold text-on-surface-variant">Daily Review Target</label>
          <select
            id="profile-daily-goal"
            v-model.number="dailyGoal"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          >
            <option :value="20">20 cards / day (Light)</option>
            <option :value="50">50 cards / day (Standard)</option>
            <option :value="100">100 cards / day (Intensive)</option>
            <option :value="200">200 cards / day (Mastery)</option>
          </select>
        </div>

        <div class="flex flex-col gap-1.5">
          <label for="profile-scheduler" class="text-xs font-bold text-on-surface-variant">
            Preferred SRS Scheduler
          </label>
          <select
            id="profile-scheduler"
            v-model="preferredScheduler"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          >
            <option value="fsrs">FSRS v4.5 (Modern Machine Learning)</option>
            <option value="sm2">Anki SM-2 (Classic Spaced Repetition)</option>
          </select>
        </div>
      </div>

      <!-- Save Profile Button -->
      <div class="flex justify-end pt-2">
        <button
          type="submit"
          :disabled="isSavingProfile"
          class="px-6 py-2.5 rounded-xl bg-primary text-on-primary text-xs font-bold shadow-[0_3px_0_0_#1a0f91] active:translate-y-[2px] active:shadow-none hover:bg-primary-container transition-all disabled:opacity-50"
        >
          <span>{{ isSavingProfile ? 'Saving...' : 'Save Profile Changes' }}</span>
        </button>
      </div>
    </form>

    <!-- Change Password & Security Section -->
    <form
      @submit.prevent="handleChangePassword"
      class="bg-surface-container-lowest rounded-2xl p-6 border border-outline-variant/20 shadow-sm flex flex-col gap-5"
    >
      <div class="flex items-center justify-between flex-wrap gap-2">
        <div class="flex items-center gap-2">
          <span class="material-symbols-outlined text-primary text-xl">lock_reset</span>
          <h3 class="font-bold text-base text-on-surface">Change Password & Security</h3>
        </div>
        <button
          type="button"
          @click="handleLogout"
          class="px-3.5 py-1.5 rounded-xl border border-error/40 text-error hover:bg-error-container/40 text-xs font-bold flex items-center gap-1.5 transition-colors"
        >
          <span class="material-symbols-outlined text-base">logout</span>
          <span>Sign Out</span>
        </button>
      </div>

      <!-- Password Status Alert -->
      <div
        v-if="passwordFeedback"
        role="alert"
        class="p-3 rounded-xl text-xs font-medium flex items-start gap-2 border"
        :class="
          passwordFeedback.type === 'success'
            ? 'bg-secondary-container/60 border-secondary/30 text-on-secondary-container'
            : 'bg-error-container/80 border-error/30 text-on-error-container'
        "
      >
        <span class="material-symbols-outlined text-base shrink-0 mt-0.5">
          {{ passwordFeedback.type === 'success' ? 'check_circle' : 'error' }}
        </span>
        <span>{{ passwordFeedback.message }}</span>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div class="flex flex-col gap-1.5">
          <label for="current-password" class="text-xs font-bold text-on-surface-variant">Current Password</label>
          <input
            id="current-password"
            v-model="currentPassword"
            type="password"
            autocomplete="current-password"
            required
            placeholder="Enter current password"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          />
        </div>

        <div class="flex flex-col gap-1.5">
          <label for="new-password" class="text-xs font-bold text-on-surface-variant">New Password</label>
          <input
            id="new-password"
            v-model="newPassword"
            type="password"
            autocomplete="new-password"
            required
            minlength="6"
            maxlength="128"
            placeholder="At least 6 characters"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          />
        </div>

        <div class="flex flex-col gap-1.5">
          <label for="confirm-new-password" class="text-xs font-bold text-on-surface-variant">Confirm New Password</label>
          <input
            id="confirm-new-password"
            v-model="confirmNewPassword"
            type="password"
            autocomplete="new-password"
            required
            placeholder="Re-enter new password"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          />
        </div>
      </div>

      <div class="flex justify-end pt-1">
        <button
          type="submit"
          :disabled="isChangingPassword"
          class="px-6 py-2.5 rounded-xl bg-surface-container-high hover:bg-surface-container-highest text-on-surface text-xs font-bold transition-colors disabled:opacity-50"
        >
          <span>{{ isChangingPassword ? 'Updating Password...' : 'Update Password' }}</span>
        </button>
      </div>
    </form>
  </div>
</template>

<script setup lang="ts">
import axios from 'axios';
import { ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { useAuthStore } from '../stores/auth';

interface FeedbackBanner {
  type: 'success' | 'error';
  message: string;
}

const USERNAME_REGEX = /^[a-zA-Z0-9_.-]+$/;

const avatarPresets = [
  'https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150',
  'https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=150',
  'https://images.unsplash.com/photo-1580489944761-15a19d654956?w=150',
  'https://images.unsplash.com/photo-1492562080023-ab3db95bfbce?w=150',
  'https://images.unsplash.com/photo-1570295999919-56ceb5ecca61?w=150',
];

const router = useRouter();
const authStore = useAuthStore();

const username = ref('');
const displayName = ref('');
const selectedAvatar = ref(avatarPresets[0]);
const dailyGoal = ref(50);
const preferredScheduler = ref('fsrs');

const isSavingProfile = ref(false);
const profileFeedback = ref<FeedbackBanner | null>(null);

const currentPassword = ref('');
const newPassword = ref('');
const confirmNewPassword = ref('');
const isChangingPassword = ref(false);
const passwordFeedback = ref<FeedbackBanner | null>(null);

watch(
  () => authStore.user,
  (u) => {
    if (u) {
      username.value = u.username || '';
      displayName.value = u.display_name || '';
      selectedAvatar.value = u.avatar_url || avatarPresets[0];
      dailyGoal.value = u.daily_goal || 50;
    }
  },
  { immediate: true }
);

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

async function saveProfile(): Promise<void> {
  profileFeedback.value = null;

  if (username.value && (username.value.length < 3 || !USERNAME_REGEX.test(username.value))) {
    profileFeedback.value = {
      type: 'error',
      message: 'Username must be 3-50 characters and contain only letters, numbers, underscores, dots, or hyphens.',
    };
    return;
  }

  if (!displayName.value) {
    profileFeedback.value = {
      type: 'error',
      message: 'Display name cannot be empty.',
    };
    return;
  }

  isSavingProfile.value = true;
  try {
    const updated = await authStore.updateProfile({
      username: username.value || undefined,
      display_name: displayName.value,
      avatar_url: selectedAvatar.value || undefined,
      daily_goal: Number(dailyGoal.value),
    });
    dailyGoal.value = updated.daily_goal || 50;
    profileFeedback.value = {
      type: 'success',
      message: 'Profile updated successfully.',
    };
  } catch (err) {
    profileFeedback.value = {
      type: 'error',
      message: extractApiError(err, 'Failed to update profile.'),
    };
  } finally {
    isSavingProfile.value = false;
  }
}

async function handleChangePassword(): Promise<void> {
  passwordFeedback.value = null;

  if (newPassword.value.length < 6) {
    passwordFeedback.value = {
      type: 'error',
      message: 'New password must be at least 6 characters long.',
    };
    return;
  }

  if (newPassword.value !== confirmNewPassword.value) {
    passwordFeedback.value = {
      type: 'error',
      message: 'New password confirmation does not match.',
    };
    return;
  }

  isChangingPassword.value = true;
  try {
    const res = await authStore.changePassword({
      current_password: currentPassword.value,
      new_password: newPassword.value,
    });
    currentPassword.value = '';
    newPassword.value = '';
    confirmNewPassword.value = '';
    passwordFeedback.value = {
      type: 'success',
      message: res.message || 'Password updated successfully.',
    };
  } catch (err) {
    passwordFeedback.value = {
      type: 'error',
      message: extractApiError(err, 'Failed to update password.'),
    };
  } finally {
    isChangingPassword.value = false;
  }
}

function handleLogout(): void {
  authStore.logout();
  router.push('/login');
}
</script>