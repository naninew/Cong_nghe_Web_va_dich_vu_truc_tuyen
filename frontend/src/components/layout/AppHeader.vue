<template>
  <header
    class="fixed top-0 right-0 left-0 z-30 h-16 bg-white/90 backdrop-blur-md border-b border-slate-100 px-3 sm:px-6 flex items-center justify-between gap-2 sm:gap-3 transition-all duration-200"
    :class="isSidebarCollapsed ? 'lg:left-[72px]' : 'lg:left-60'"
  >
    <!-- Mobile Brand -->
    <router-link to="/dashboard" class="flex lg:hidden items-center gap-2 shrink-0">
      <img src="/memora-icon.png" alt="Memora" class="h-8 w-8 object-contain" />
      <span class="hidden sm:inline font-extrabold text-base text-slate-900">Memora</span>
    </router-link>

    <!-- Interactive Search Input -->
    <form class="flex-1 max-w-md" @submit.prevent="submitSearch">
      <div class="relative flex items-center">
        <span
          class="material-symbols-outlined absolute left-3 text-[18px] text-slate-400 pointer-events-none"
          aria-hidden="true"
        >
          search
        </span>
        <input
          v-model="searchQuery"
          type="search"
          placeholder="Tìm từ vựng, thẻ hoặc bộ thẻ..."
          aria-label="Tìm kiếm thẻ"
          class="w-full rounded-xl bg-slate-100/80 border border-transparent pl-9 pr-8 py-2 text-sm text-slate-800 placeholder:text-slate-400 focus:bg-white focus:border-primary/40 focus:outline-none transition-all"
        />
        <button
          v-if="searchQuery"
          type="button"
          class="absolute right-2.5 text-slate-400 hover:text-slate-600 cursor-pointer"
          aria-label="Xóa tìm kiếm"
          @click="searchQuery = ''"
        >
          <span class="material-symbols-outlined text-[16px]" aria-hidden="true">close</span>
        </button>
      </div>
    </form>

    <!-- Right Controls: Streak + XP + Account Menu -->
    <div class="flex items-center gap-1.5 sm:gap-2.5 shrink-0">
      <div
        class="inline-flex items-center gap-1 sm:gap-1.5 rounded-full bg-tertiary-fixed px-2.5 sm:px-3 py-1.5 text-xs font-extrabold text-on-tertiary-fixed"
        title="Chuỗi ngày học liên tiếp"
      >
        <span class="material-symbols-outlined text-[16px] text-amber-700" aria-hidden="true">
          local_fire_department
        </span>
        <span>{{ authStore.user?.streak_days || 0 }}<span class="hidden sm:inline"> ngày</span></span>
      </div>

      <div
        class="hidden sm:inline-flex items-center gap-1.5 rounded-full bg-secondary-fixed px-3 py-1.5 text-xs font-extrabold text-on-secondary-fixed"
        title="Điểm kinh nghiệm tích lũy"
      >
        <span class="material-symbols-outlined text-[16px] text-emerald-800" aria-hidden="true">
          bolt
        </span>
        <span>{{ authStore.user?.xp || 0 }} XP</span>
      </div>

      <!-- Profile Dropdown -->
      <div ref="menuRef" class="relative">
        <button
          type="button"
          class="flex items-center gap-2.5 rounded-full p-1 pr-2 hover:bg-slate-100 transition-colors cursor-pointer"
          aria-haspopup="menu"
          :aria-expanded="menuOpen"
          @click="menuOpen = !menuOpen"
        >
          <AppAvatar
            :src="authStore.user?.avatar_url"
            :name="authStore.user?.display_name || authStore.user?.username"
            size="sm"
          />
          <div class="hidden sm:flex flex-col text-left leading-tight">
            <span class="text-xs font-bold text-slate-900 max-w-[130px] truncate">
              {{ authStore.user?.display_name || 'Học viên' }}
            </span>
            <span class="text-[11px] font-medium text-slate-500 max-w-[130px] truncate">
              @{{ authStore.user?.username || 'memora' }}
            </span>
          </div>
          <span class="material-symbols-outlined text-[18px] text-slate-500" aria-hidden="true">
            expand_more
          </span>
        </button>

        <div
          v-if="menuOpen"
          role="menu"
          class="absolute right-0 mt-2 w-56 rounded-xl bg-white border border-slate-100 shadow-xl py-2 z-50"
        >
          <div class="px-4 py-2.5 border-b border-slate-100">
            <p class="text-sm font-bold text-slate-900 truncate">
              {{ authStore.user?.display_name || 'Học viên' }}
            </p>
            <p class="text-xs text-slate-500 truncate">@{{ authStore.user?.username || 'memora' }}</p>
          </div>

          <router-link
            to="/profile"
            role="menuitem"
            class="flex items-center gap-2.5 px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 transition-colors"
            @click="menuOpen = false"
          >
            <span class="material-symbols-outlined text-[18px] text-slate-500" aria-hidden="true">
              person
            </span>
            <span>Hồ sơ & Cài đặt</span>
          </router-link>

          <button
            type="button"
            role="menuitem"
            class="w-full flex items-center gap-2.5 px-4 py-2.5 text-sm font-medium text-red-600 hover:bg-red-50 transition-colors cursor-pointer text-left"
            @click="handleLogout"
          >
            <span class="material-symbols-outlined text-[18px]" aria-hidden="true">logout</span>
            <span>Đăng xuất</span>
          </button>
        </div>
      </div>
    </div>
  </header>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useAuthStore } from '../../stores/auth';
import { useSidebar } from '../../composables/useSidebar';
import AppAvatar from '../common/AppAvatar.vue';

const route = useRoute();
const router = useRouter();
const authStore = useAuthStore();
const { isSidebarCollapsed } = useSidebar();

const searchQuery = ref((route.query.search as string) || '');
const menuOpen = ref(false);
const menuRef = ref<HTMLElement | null>(null);

watch(
  () => route.query.search,
  (val) => {
    if (typeof val === 'string') {
      searchQuery.value = val;
    }
  }
);

function submitSearch() {
  const q = searchQuery.value.trim();
  router.push(q ? { path: '/browse', query: { search: q } } : { path: '/browse' });
}

function handleLogout() {
  menuOpen.value = false;
  authStore.logout();
  router.push('/login');
}

function onDocumentClick(event: MouseEvent) {
  if (menuOpen.value && menuRef.value && !menuRef.value.contains(event.target as Node)) {
    menuOpen.value = false;
  }
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && menuOpen.value) {
    menuOpen.value = false;
  }
}

onMounted(() => {
  document.addEventListener('click', onDocumentClick);
  window.addEventListener('keydown', onKeydown);
});

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick);
  window.removeEventListener('keydown', onKeydown);
});
</script>
