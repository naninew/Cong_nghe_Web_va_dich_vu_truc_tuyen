<template>
  <div class="min-h-screen w-full flex items-center justify-center p-4 bg-surface relative overflow-hidden">
    <!-- Ambient Blur Background -->
    <div class="absolute -top-32 -left-32 w-96 h-96 rounded-full bg-primary-fixed-dim/30 blur-3xl pointer-events-none"></div>
    <div class="absolute -bottom-32 -right-32 w-96 h-96 rounded-full bg-secondary-fixed/30 blur-3xl pointer-events-none"></div>

    <div class="w-full max-w-md bg-surface-container-lowest rounded-2xl p-8 border border-outline-variant/30 shadow-xl relative z-10 flex flex-col gap-6">
      <!-- App Brand Logo -->
      <div class="flex flex-col items-center text-center gap-3">
        <div class="w-14 h-14 rounded-2xl bg-primary text-on-primary flex items-center justify-center shadow-lg shadow-primary/20">
          <span class="material-symbols-outlined text-3xl">psychology</span>
        </div>
        <div class="flex flex-col gap-1">
          <h1 class="text-2xl font-extrabold text-on-surface tracking-tight">Chào mừng đến với Memora</h1>
          <p class="text-xs text-on-surface-variant max-w-xs">
            Nền tảng học thẻ ghi nhớ lặp lại ngắt quãng chuẩn Anki và trò chơi ôn tập tương tác.
          </p>
        </div>
      </div>

      <!-- Mode Switch Tabs: Đăng nhập / Tạo tài khoản -->
      <div class="grid grid-cols-2 p-1 rounded-xl bg-surface-container-low border border-outline-variant/20 text-xs font-bold">
        <button
          type="button"
          @click="switchMode('login')"
          class="py-2 rounded-lg transition-all"
          :class="mode === 'login' ? 'bg-primary text-on-primary shadow-sm' : 'text-on-surface-variant hover:text-on-surface'"
        >
          Đăng nhập
        </button>
        <button
          type="button"
          @click="switchMode('register')"
          class="py-2 rounded-lg transition-all"
          :class="mode === 'register' ? 'bg-primary text-on-primary shadow-sm' : 'text-on-surface-variant hover:text-on-surface'"
        >
          Tạo tài khoản mới
        </button>
      </div>

      <!-- Error Banner -->
      <div
        v-if="errorMsg"
        class="px-3.5 py-2.5 rounded-xl bg-red-50 border border-error/30 text-error text-xs font-semibold flex items-center gap-2"
      >
        <span class="material-symbols-outlined text-base shrink-0">error</span>
        <span>{{ errorMsg }}</span>
      </div>

      <!-- Form A: Đăng nhập -->
      <form v-if="mode === 'login'" @submit.prevent="handleLogin" class="flex flex-col gap-4">
        <div class="flex flex-col gap-1.5">
          <label class="text-xs font-bold text-on-surface-variant">Tên tài khoản</label>
          <input
            v-model="loginUsername"
            type="text"
            required
            autocomplete="username"
            placeholder="Nhập tên tài khoản (vd: hocvien1)"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          />
        </div>

        <div class="flex flex-col gap-1.5">
          <label class="text-xs font-bold text-on-surface-variant">Mật khẩu</label>
          <div class="relative">
            <input
              v-model="loginPassword"
              :type="showPassword ? 'text' : 'password'"
              required
              autocomplete="current-password"
              placeholder="Nhập mật khẩu"
              class="w-full px-3.5 py-2.5 pr-10 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
            />
            <button
              type="button"
              @click="showPassword = !showPassword"
              class="absolute right-3 top-1/2 -translate-y-1/2 text-outline hover:text-on-surface"
              tabindex="-1"
            >
              <span class="material-symbols-outlined text-base">{{ showPassword ? 'visibility_off' : 'visibility' }}</span>
            </button>
          </div>
        </div>

        <button
          type="submit"
          :disabled="isLoading"
          class="w-full py-3.5 px-4 rounded-xl bg-primary text-on-primary font-bold text-sm shadow-[0_3px_0_0_#1a0f91] active:translate-y-[2px] active:shadow-none hover:bg-primary-container transition-all flex items-center justify-center gap-2 disabled:opacity-50 mt-1"
        >
          <span class="material-symbols-outlined text-lg">login</span>
          <span>{{ isLoading ? 'Đang đăng nhập...' : 'Đăng nhập' }}</span>
        </button>
      </form>

      <!-- Form B: Tạo tài khoản mới -->
      <form v-else @submit.prevent="handleRegister" class="flex flex-col gap-3.5">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-bold text-on-surface-variant">Tên tài khoản *</label>
          <input
            v-model="regUsername"
            type="text"
            required
            autocomplete="username"
            placeholder="Từ 3–32 ký tự (chữ, số, _, ., -)"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-bold text-on-surface-variant">Tên hiển thị *</label>
          <input
            v-model="regDisplayName"
            type="text"
            required
            placeholder="Ví dụ: Nguyễn Minh An"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          />
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-bold text-on-surface-variant">Email (tùy chọn)</label>
          <input
            v-model="regEmail"
            type="email"
            autocomplete="email"
            placeholder="ten@example.com"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
          />
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-bold text-on-surface-variant">Mật khẩu *</label>
            <input
              v-model="regPassword"
              :type="showPassword ? 'text' : 'password'"
              required
              minlength="6"
              autocomplete="new-password"
              placeholder="Ít nhất 6 ký tự"
              class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
            />
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-bold text-on-surface-variant">Xác nhận mật khẩu *</label>
            <input
              v-model="regConfirmPassword"
              :type="showPassword ? 'text' : 'password'"
              required
              minlength="6"
              autocomplete="new-password"
              placeholder="Nhập lại mật khẩu"
              class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
            />
          </div>
        </div>

        <div class="flex flex-col gap-1">
          <label class="text-xs font-bold text-on-surface-variant">Thuật toán lặp lại mặc định</label>
          <select
            v-model="regScheduler"
            class="px-3.5 py-2.5 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none"
          >
            <option value="fsrs">FSRS-5 (Tối ưu hóa lịch ôn theo trí nhớ)</option>
            <option value="sm2">Anki SM-2 (Thuật toán Anki truyền thống)</option>
          </select>
        </div>

        <button
          type="submit"
          :disabled="isLoading"
          class="w-full py-3.5 px-4 rounded-xl bg-secondary text-white font-bold text-sm shadow-[0_3px_0_0_#00452e] active:translate-y-[2px] active:shadow-none hover:bg-secondary/90 transition-all flex items-center justify-center gap-2 disabled:opacity-50 mt-1"
        >
          <span class="material-symbols-outlined text-lg">person_add</span>
          <span>{{ isLoading ? 'Đang tạo tài khoản...' : 'Tạo tài khoản và bắt đầu học' }}</span>
        </button>
      </form>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import { useAuthStore } from '../stores/auth';

const router = useRouter();
const authStore = useAuthStore();

const mode = ref<'login' | 'register'>('login');
const isLoading = ref(false);
const showPassword = ref(false);
const errorMsg = ref('');

const loginUsername = ref('');
const loginPassword = ref('');

const regUsername = ref('');
const regDisplayName = ref('');
const regEmail = ref('');
const regPassword = ref('');
const regConfirmPassword = ref('');
const regScheduler = ref<'fsrs' | 'sm2'>('fsrs');

function switchMode(next: 'login' | 'register') {
  mode.value = next;
  errorMsg.value = '';
}

async function handleLogin() {
  errorMsg.value = '';
  isLoading.value = true;
  try {
    await authStore.login(loginUsername.value.trim(), loginPassword.value);
    router.push('/dashboard');
  } catch (err: any) {
    errorMsg.value = err?.response?.data?.detail || 'Đăng nhập thất bại. Vui lòng kiểm tra lại.';
  } finally {
    isLoading.value = false;
  }
}

async function handleRegister() {
  errorMsg.value = '';
  if (regPassword.value !== regConfirmPassword.value) {
    errorMsg.value = 'Mật khẩu xác nhận không khớp.';
    return;
  }
  isLoading.value = true;
  try {
    await authStore.register({
      username: regUsername.value.trim(),
      password: regPassword.value,
      display_name: regDisplayName.value.trim(),
      email: regEmail.value.trim() || undefined,
      preferred_scheduler: regScheduler.value,
    });
    router.push('/dashboard');
  } catch (err: any) {
    const detail = err?.response?.data?.detail;
    if (Array.isArray(detail)) {
      errorMsg.value = detail[0]?.msg || 'Dữ liệu đăng ký không hợp lệ.';
    } else {
      errorMsg.value = detail || 'Không thể tạo tài khoản. Vui lòng thử lại.';
    }
  } finally {
    isLoading.value = false;
  }
}
</script>
