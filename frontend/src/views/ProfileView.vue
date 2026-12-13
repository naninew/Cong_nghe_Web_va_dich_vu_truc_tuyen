<template>
  <div class="w-full max-w-4xl mx-auto px-4 sm:px-8 py-8 flex flex-col gap-8 pb-24 lg:pb-8">
    <!-- Header -->
    <div>
      <h1 class="text-2xl font-extrabold text-on-surface tracking-tight">Hồ sơ & Cài đặt tài khoản</h1>
      <p class="text-xs text-on-surface-variant">Quản lý thông tin cá nhân, mục tiêu mỗi ngày, thuật toán lặp lại ngắt quãng và bảo mật tài khoản.</p>
    </div>

    <!-- User Profile Card -->
    <div class="bg-surface-container-lowest rounded-2xl p-6 border border-outline-variant/20 shadow-sm flex flex-col sm:flex-row items-center sm:items-start gap-6">
      <div class="relative group">
        <img
          :src="authStore.user?.avatar_url || selectedAvatar"
          alt="Ảnh đại diện"
          class="w-24 h-24 rounded-full object-cover ring-4 ring-primary/20 shadow-md"
        />
      </div>

      <div class="flex-1 flex flex-col items-center sm:items-start gap-2 text-center sm:text-left">
        <div class="flex items-center gap-3 flex-wrap justify-center sm:justify-start">
          <h2 class="text-xl font-bold text-on-surface">{{ authStore.user?.display_name || 'Học viên' }}</h2>
          <span class="px-2.5 py-0.5 rounded-full bg-primary-fixed text-on-primary-fixed text-[11px] font-bold uppercase tracking-wider">
            {{ authStore.user?.preferred_scheduler === 'sm2' ? 'Anki SM-2' : 'FSRS-5' }}
          </span>
        </div>
        <p class="text-xs text-outline font-mono">
          @{{ authStore.user?.username || 'memora' }}
          <span v-if="authStore.user?.email"> · {{ authStore.user.email }}</span>
        </p>

        <div class="flex items-center gap-4 mt-3">
          <div class="flex items-center gap-1.5 px-3 py-1 rounded-xl bg-surface-container-low text-xs font-bold text-on-surface">
            <span class="material-symbols-outlined text-amber-700 text-base">local_fire_department</span>
            <span>{{ authStore.user?.streak_days || 0 }} ngày liên tiếp</span>
          </div>

          <div class="flex items-center gap-1.5 px-3 py-1 rounded-xl bg-surface-container-low text-xs font-bold text-on-surface">
            <span class="material-symbols-outlined text-secondary text-base">bolt</span>
            <span>{{ authStore.user?.xp || 0 }} XP</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Edit Profile Information Section -->
    <div class="bg-surface-container-lowest rounded-2xl p-6 border border-outline-variant/20 shadow-sm flex flex-col gap-6">
      <h3 class="font-bold text-base text-on-surface">Chỉnh sửa hồ sơ & Tùy chọn học tập</h3>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div class="flex flex-col gap-1.5">
          <label class="text-xs font-bold text-on-surface-variant">Tên hiển thị</label>
          <input
            v-model="displayName"
            type="text"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
            placeholder="Nhập tên hiển thị"
          />
        </div>

        <div class="flex flex-col gap-1.5">
          <label class="text-xs font-bold text-on-surface-variant">Email (tùy chọn)</label>
          <input
            v-model="emailInput"
            type="email"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
            placeholder="ten@example.com"
          />
        </div>
      </div>

      <!-- Avatar Presets Gallery -->
      <div class="flex flex-col gap-2">
        <label class="text-xs font-bold text-on-surface-variant">Chọn ảnh đại diện mẫu</label>
        <div class="flex items-center gap-3 flex-wrap">
          <div
            v-for="(url, idx) in avatarPresets"
            :key="idx"
            @click="selectedAvatar = url"
            class="w-12 h-12 rounded-full overflow-hidden cursor-pointer ring-2 transition-all"
            :class="selectedAvatar === url ? 'ring-primary scale-105' : 'ring-transparent hover:ring-outline'"
          >
            <img :src="url" alt="Ảnh mẫu" class="w-full h-full object-cover" />
          </div>
        </div>
      </div>

      <div class="flex flex-col gap-1.5">
        <label class="text-xs font-bold text-on-surface-variant">Hoặc đường dẫn ảnh đại diện tùy chỉnh</label>
        <input
          v-model="selectedAvatar"
          type="text"
          class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary max-w-lg"
          placeholder="https://..."
        />
      </div>

      <!-- Study Preferences -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-4 border-t border-surface-container-high/40">
        <div class="flex flex-col gap-1.5">
          <label class="text-xs font-bold text-on-surface-variant">Mục tiêu lượt ôn toàn hệ thống mỗi ngày</label>
          <select
            v-model="dailyGoal"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none"
          >
            <option :value="20">20 thẻ / ngày (Nhẹ nhàng)</option>
            <option :value="50">50 thẻ / ngày (Tiêu chuẩn)</option>
            <option :value="100">100 thẻ / ngày (Tăng tốc)</option>
            <option :value="200">200 thẻ / ngày (Chuyên sâu)</option>
          </select>
        </div>

        <div class="flex flex-col gap-1.5">
          <label class="text-xs font-bold text-on-surface-variant">Thuật toán lặp lại mặc định</label>
          <select
            v-model="preferredScheduler"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none"
          >
            <option value="fsrs">FSRS-5 (Tối ưu hóa lịch ôn hiện đại)</option>
            <option value="sm2">Anki SM-2 (Lặp lại ngắt quãng cổ điển)</option>
          </select>
          <label class="flex items-center gap-2 text-[11px] text-on-surface-variant mt-1 cursor-pointer">
            <input type="checkbox" v-model="applyToAllDecks" class="accent-primary rounded" />
            <span>Áp dụng thuật toán này cho tất cả bộ thẻ hiện có</span>
          </label>
        </div>
      </div>

      <p v-if="profileStatusMsg" class="text-xs font-semibold text-secondary">
        {{ profileStatusMsg }}
      </p>
      <p v-if="profileErrorMsg" class="text-xs font-semibold text-error">
        {{ profileErrorMsg }}
      </p>

      <div class="flex justify-end pt-2">
        <button
          @click="saveProfile"
          :disabled="isSaving"
          class="px-6 py-2.5 rounded-xl bg-primary text-on-primary text-xs font-bold shadow-[0_3px_0_0_#1a0f91] active:translate-y-[2px] active:shadow-none hover:bg-primary-container transition-all disabled:opacity-50"
        >
          <span>{{ isSaving ? 'Đang lưu...' : 'Lưu thay đổi hồ sơ' }}</span>
        </button>
      </div>
    </div>

    <!-- Change Password Section -->
    <div class="bg-surface-container-lowest rounded-2xl p-6 border border-outline-variant/20 shadow-sm flex flex-col gap-4">
      <div class="flex items-center gap-2">
        <span class="material-symbols-outlined text-primary text-xl">lock_reset</span>
        <h3 class="font-bold text-base text-on-surface">Đổi mật khẩu tài khoản</h3>
      </div>

      <form @submit.prevent="handleChangePassword" class="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-bold text-on-surface-variant">Mật khẩu hiện tại</label>
          <input
            v-model="currentPassword"
            type="password"
            required
            placeholder="Nhập mật khẩu cũ"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-bold text-on-surface-variant">Mật khẩu mới</label>
          <input
            v-model="newPassword"
            type="password"
            required
            minlength="6"
            placeholder="Ít nhất 6 ký tự"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          />
        </div>
        <button
          type="submit"
          :disabled="isChangingPw"
          class="px-5 py-2.5 rounded-xl bg-surface-container-high text-on-surface font-bold text-xs hover:bg-surface-container-highest transition-colors disabled:opacity-50"
        >
          {{ isChangingPw ? 'Đang cập nhật...' : 'Cập nhật mật khẩu' }}
        </button>
      </form>
      <p v-if="pwStatusMsg" class="text-xs font-semibold text-secondary">{{ pwStatusMsg }}</p>
      <p v-if="pwErrorMsg" class="text-xs font-semibold text-error">{{ pwErrorMsg }}</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { useAuthStore } from '../stores/auth';
import { useDeckStore } from '../stores/deck';
import api from '../api/client';

const authStore = useAuthStore();
const deckStore = useDeckStore();

const displayName = ref('');
const emailInput = ref('');
const selectedAvatar = ref('');
const dailyGoal = ref(50);
const preferredScheduler = ref<'fsrs' | 'sm2'>('fsrs');
const applyToAllDecks = ref(true);

const isSaving = ref(false);
const profileStatusMsg = ref('');
const profileErrorMsg = ref('');

const currentPassword = ref('');
const newPassword = ref('');
const isChangingPw = ref(false);
const pwStatusMsg = ref('');
const pwErrorMsg = ref('');

const avatarPresets = [
  'https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=150',
  'https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=150',
  'https://images.unsplash.com/photo-1580489944761-15a19d654956?w=150',
  'https://images.unsplash.com/photo-1492562080023-ab3db95bfbce?w=150',
  'https://images.unsplash.com/photo-1570295999919-56ceb5ecca61?w=150',
];

onMounted(async () => {
  await authStore.fetchProfile();
  if (authStore.user) {
    displayName.value = authStore.user.display_name;
    emailInput.value = authStore.user.email || '';
    selectedAvatar.value = authStore.user.avatar_url || avatarPresets[0];
    dailyGoal.value = authStore.user.daily_goal || 50;
    preferredScheduler.value = authStore.user.preferred_scheduler || 'fsrs';
  }
});

async function saveProfile() {
  isSaving.value = true;
  profileStatusMsg.value = '';
  profileErrorMsg.value = '';
  try {
    const res = await api.put('/auth/me', {
      display_name: displayName.value,
      email: emailInput.value,
      avatar_url: selectedAvatar.value,
      daily_goal: Number(dailyGoal.value),
      preferred_scheduler: preferredScheduler.value,
      apply_scheduler_to_all_decks: applyToAllDecks.value,
    });
    authStore.user = res.data;
    dailyGoal.value = res.data.daily_goal || 50;
    preferredScheduler.value = res.data.preferred_scheduler || 'fsrs';
    await deckStore.fetchDecks();
    profileStatusMsg.value = 'Đã lưu thay đổi hồ sơ và đồng bộ thuật toán thành công.';
  } catch (err: any) {
    profileErrorMsg.value = err?.response?.data?.detail || 'Không thể cập nhật hồ sơ.';
  } finally {
    isSaving.value = false;
  }
}

async function handleChangePassword() {
  isChangingPw.value = true;
  pwStatusMsg.value = '';
  pwErrorMsg.value = '';
  try {
    await api.post('/auth/change-password', {
      current_password: currentPassword.value,
      new_password: newPassword.value,
    });
    currentPassword.value = '';
    newPassword.value = '';
    pwStatusMsg.value = 'Đổi mật khẩu thành công.';
  } catch (err: any) {
    pwErrorMsg.value = err?.response?.data?.detail || 'Không thể đổi mật khẩu.';
  } finally {
    isChangingPw.value = false;
  }
}
</script>
