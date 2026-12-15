<template>
  <div class="w-full max-w-7xl mx-auto px-4 sm:px-8 py-6 sm:py-8 space-y-6">
    <div>
      <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Hồ sơ & Cài đặt</h1>
    </div>

    <!-- User Summary & Avatar Upload -->
    <section class="rounded-2xl border border-slate-200 bg-white p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-5">
      <div class="flex items-center gap-4">
        <AppAvatar
          :src="authStore.user?.avatar_url"
          :name="authStore.user?.display_name || authStore.user?.username"
          size="lg"
        />
        <div class="min-w-0">
          <h2 class="text-lg font-bold text-slate-900 truncate">
            {{ authStore.user?.display_name || 'Học viên' }}
          </h2>
          <p class="text-xs text-slate-500 truncate mt-0.5">
            @{{ authStore.user?.username || 'memora' }}
            <span v-if="authStore.user?.email"> · {{ authStore.user.email }}</span>
          </p>
          <div class="flex flex-wrap items-center gap-2.5 mt-2.5">
            <div class="inline-flex items-center gap-1.5 rounded-full bg-tertiary-fixed px-3 py-1 text-xs font-extrabold text-on-tertiary-fixed">
              <span class="material-symbols-outlined text-[16px] text-amber-700" aria-hidden="true">
                local_fire_department
              </span>
              <span>{{ authStore.user?.streak_days || 0 }} ngày liên tiếp</span>
            </div>
            <div class="inline-flex items-center gap-1.5 rounded-full bg-secondary-fixed px-3 py-1 text-xs font-extrabold text-on-secondary-fixed">
              <span class="material-symbols-outlined text-[16px] text-emerald-800" aria-hidden="true">
                bolt
              </span>
              <span>{{ authStore.user?.xp || 0 }} XP</span>
            </div>
          </div>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <input
          ref="avatarInputRef"
          type="file"
          accept="image/png,image/jpeg,image/webp,image/gif"
          class="hidden"
          @change="handleAvatarUpload"
        />
        <button
          type="button"
          :disabled="isUploadingAvatar"
          class="inline-flex items-center gap-1.5 rounded-xl bg-primary px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 disabled:opacity-60 transition-colors cursor-pointer"
          @click="avatarInputRef?.click()"
        >
          <span class="material-symbols-outlined text-[16px]" aria-hidden="true">upload</span>
          <span>{{ isUploadingAvatar ? 'Đang tải...' : 'Tải ảnh lên' }}</span>
        </button>

        <button
          v-if="authStore.user?.avatar_url"
          type="button"
          :disabled="isUploadingAvatar"
          class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-60 transition-colors cursor-pointer"
          @click="removeAvatar"
        >
          <span>Xóa ảnh</span>
        </button>
      </div>
    </section>

    <!-- Profile & Study Settings -->
    <section class="rounded-2xl border border-slate-200 bg-white p-6 space-y-5">
      <h3 class="text-base font-bold text-slate-900">Thông tin cá nhân & Mục tiêu học</h3>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div class="space-y-1.5">
          <label class="block text-xs font-bold text-slate-600">Tên hiển thị</label>
          <input
            v-model="displayName"
            type="text"
            placeholder="Nhập tên hiển thị"
            class="w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-primary focus:outline-none"
          />
        </div>

        <div class="space-y-1.5">
          <label class="block text-xs font-bold text-slate-600">Email (tùy chọn)</label>
          <input
            v-model="emailInput"
            type="email"
            placeholder="ten@example.com"
            class="w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-primary focus:outline-none"
          />
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-4 border-t border-slate-100">
        <div class="space-y-1.5">
          <label class="block text-xs font-bold text-slate-600">Mục tiêu ôn tập mỗi ngày</label>
          <AppSelect
            v-model="dailyGoal"
            :options="dailyGoalOptions"
            :searchable="false"
            aria-label="Mục tiêu ôn tập mỗi ngày"
          />
        </div>

        <div class="space-y-1.5">
          <label class="block text-xs font-bold text-slate-600">Thuật toán lặp lại mặc định</label>
          <AppSelect
            v-model="preferredScheduler"
            :options="schedulerOptions"
            :searchable="false"
            aria-label="Thuật toán lặp lại mặc định"
          />
          <label class="flex items-center gap-2 text-xs text-slate-600 pt-1 cursor-pointer">
            <input v-model="applyToAllDecks" type="checkbox" class="accent-primary rounded" />
            <span>Áp dụng cho tất cả bộ thẻ hiện có</span>
          </label>
        </div>
      </div>

      <div class="flex justify-end pt-2">
        <button
          type="button"
          :disabled="isSaving"
          class="rounded-xl bg-primary px-5 py-2.5 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-60 transition-colors cursor-pointer"
          @click="saveProfile"
        >
          {{ isSaving ? 'Đang lưu...' : 'Lưu thay đổi' }}
        </button>
      </div>
    </section>

    <!-- Change Password -->
    <section class="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
      <h3 class="text-base font-bold text-slate-900">Đổi mật khẩu</h3>

      <form class="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end" @submit.prevent="handleChangePassword">
        <div class="space-y-1.5">
          <label class="block text-xs font-bold text-slate-600">Mật khẩu hiện tại</label>
          <input
            v-model="currentPassword"
            type="password"
            required
            placeholder="Nhập mật khẩu cũ"
            class="w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-primary focus:outline-none"
          />
        </div>
        <div class="space-y-1.5">
          <label class="block text-xs font-bold text-slate-600">Mật khẩu mới</label>
          <input
            v-model="newPassword"
            type="password"
            required
            minlength="6"
            placeholder="Ít nhất 6 ký tự"
            class="w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-primary focus:outline-none"
          />
        </div>
        <button
          type="submit"
          :disabled="isChangingPw"
          class="rounded-xl border border-slate-200 bg-slate-50 px-5 py-2.5 text-sm font-bold text-slate-800 hover:bg-slate-100 disabled:opacity-60 transition-colors cursor-pointer"
        >
          {{ isChangingPw ? 'Đang cập nhật...' : 'Cập nhật mật khẩu' }}
        </button>
      </form>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue';
import api from '../api/client';
import { useAuthStore } from '../stores/auth';
import { useDeckStore } from '../stores/deck';
import { useToastStore } from '../stores/toast';
import AppAvatar from '../components/common/AppAvatar.vue';
import AppSelect, { type SelectOption } from '../components/common/AppSelect.vue';

const authStore = useAuthStore();
const deckStore = useDeckStore();
const toastStore = useToastStore();

const avatarInputRef = ref<HTMLInputElement | null>(null);
const isUploadingAvatar = ref(false);

const dailyGoalOptions: SelectOption<number>[] = [
  { value: 20, label: '20 thẻ / ngày (Nhẹ nhàng)' },
  { value: 50, label: '50 thẻ / ngày (Tiêu chuẩn)' },
  { value: 100, label: '100 thẻ / ngày (Tăng tốc)' },
  { value: 200, label: '200 thẻ / ngày (Chuyên sâu)' },
];

const schedulerOptions: SelectOption<'fsrs' | 'sm2'>[] = [
  { value: 'fsrs', label: 'FSRS-5 (Khuyến nghị)' },
  { value: 'sm2', label: 'Anki SM-2 (Cổ điển)' },
];

const displayName = ref('');
const emailInput = ref('');
const dailyGoal = ref(50);
const preferredScheduler = ref<'fsrs' | 'sm2'>('fsrs');
const applyToAllDecks = ref(true);
const isSaving = ref(false);

const currentPassword = ref('');
const newPassword = ref('');
const isChangingPw = ref(false);

onMounted(async () => {
  await authStore.fetchProfile();
  if (authStore.user) {
    displayName.value = authStore.user.display_name;
    emailInput.value = authStore.user.email || '';
    dailyGoal.value = authStore.user.daily_goal || 50;
    preferredScheduler.value = authStore.user.preferred_scheduler || 'fsrs';
  }
});

async function handleAvatarUpload(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = '';
  if (!file) return;

  if (file.size > 2 * 1024 * 1024) {
    toastStore.warning('Ảnh đại diện phải nhỏ hơn 2MB.');
    return;
  }

  isUploadingAvatar.value = true;
  try {
    const formData = new FormData();
    formData.append('file', file);
    const res = await api.post('/auth/avatar', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    authStore.user = res.data;
    toastStore.success('Đã cập nhật ảnh đại diện.');
  } catch (err: any) {
    toastStore.error(err?.response?.data?.detail || 'Không thể tải ảnh đại diện.');
  } finally {
    isUploadingAvatar.value = false;
  }
}

async function removeAvatar() {
  isUploadingAvatar.value = true;
  try {
    const res = await api.put('/auth/me', { avatar_url: '' });
    authStore.user = res.data;
    toastStore.success('Đã gỡ ảnh đại diện.');
  } catch {
    toastStore.error('Không thể gỡ ảnh đại diện.');
  } finally {
    isUploadingAvatar.value = false;
  }
}

async function saveProfile() {
  isSaving.value = true;
  try {
    const res = await api.put('/auth/me', {
      display_name: displayName.value,
      email: emailInput.value,
      daily_goal: Number(dailyGoal.value),
      preferred_scheduler: preferredScheduler.value,
      apply_scheduler_to_all_decks: applyToAllDecks.value,
    });
    authStore.user = res.data;
    dailyGoal.value = res.data.daily_goal || 50;
    preferredScheduler.value = res.data.preferred_scheduler || 'fsrs';
    await deckStore.fetchDecks();
    toastStore.success('Đã lưu thay đổi hồ sơ.');
  } catch (err: any) {
    toastStore.error(err?.response?.data?.detail || 'Không thể cập nhật hồ sơ.');
  } finally {
    isSaving.value = false;
  }
}

async function handleChangePassword() {
  isChangingPw.value = true;
  try {
    await api.post('/auth/change-password', {
      current_password: currentPassword.value,
      new_password: newPassword.value,
    });
    currentPassword.value = '';
    newPassword.value = '';
    toastStore.success('Đổi mật khẩu thành công.');
  } catch (err: any) {
    toastStore.error(err?.response?.data?.detail || 'Không thể đổi mật khẩu.');
  } finally {
    isChangingPw.value = false;
  }
}
</script>
