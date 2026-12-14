<template>
  <nav
    class="lg:hidden fixed bottom-0 inset-x-0 z-30 h-16 bg-white/95 backdrop-blur-md border-t border-slate-200/80 px-2 flex items-center justify-around"
    aria-label="Điều hướng di động"
  >
    <router-link
      v-for="tab in mainTabs"
      :key="tab.to"
      :to="tab.to"
      class="flex flex-col items-center justify-center min-w-[60px] min-h-[44px] rounded-xl px-2 py-1 text-[11px] font-semibold transition-colors"
      :class="route.path.startsWith(tab.to) ? 'text-primary' : 'text-slate-500'"
    >
      <span class="material-symbols-outlined text-[21px]" aria-hidden="true">{{ tab.icon }}</span>
      <span class="mt-0.5">{{ tab.label }}</span>
    </router-link>

    <button
      type="button"
      class="flex flex-col items-center justify-center min-w-[60px] min-h-[44px] rounded-xl px-2 py-1 text-[11px] font-semibold cursor-pointer transition-colors"
      :class="moreOpen ? 'text-primary' : 'text-slate-500'"
      aria-haspopup="dialog"
      :aria-expanded="moreOpen"
      @click="moreOpen = true"
    >
      <span class="material-symbols-outlined text-[21px]" aria-hidden="true">menu</span>
      <span class="mt-0.5">Thêm</span>
    </button>
  </nav>

  <!-- Slide-up More Drawer -->
  <Teleport to="body">
    <div
      v-if="moreOpen"
      class="lg:hidden fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-xs flex items-end"
      role="dialog"
      aria-modal="true"
      aria-label="Menu mở rộng"
      @click.self="moreOpen = false"
    >
      <div class="w-full rounded-t-3xl bg-white p-5 pb-8 shadow-2xl space-y-2">
        <div class="mx-auto mb-3 h-1 w-10 rounded-full bg-slate-200" />
        <router-link
          v-for="item in drawerItems"
          :key="item.to"
          :to="item.to"
          class="flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          @click="moreOpen = false"
        >
          <span class="material-symbols-outlined text-[20px] text-primary" aria-hidden="true">
            {{ item.icon }}
          </span>
          <span>{{ item.label }}</span>
        </router-link>

        <button
          type="button"
          class="w-full flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-semibold text-red-600 hover:bg-red-50 cursor-pointer text-left"
          @click="handleLogout"
        >
          <span class="material-symbols-outlined text-[20px]" aria-hidden="true">logout</span>
          <span>Đăng xuất</span>
        </button>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useAuthStore } from '../../stores/auth';

const route = useRoute();
const router = useRouter();
const authStore = useAuthStore();
const moreOpen = ref(false);

const mainTabs = [
  { to: '/dashboard', label: 'Trang chủ', icon: 'home' },
  { to: '/library', label: 'Bộ thẻ', icon: 'collections_bookmark' },
  { to: '/study', label: 'Học thẻ', icon: 'school' },
  { to: '/games', label: 'Quiz', icon: 'quiz' },
];

const drawerItems = [
  { to: '/knowledge', label: 'Mạng tri thức AI', icon: 'hub' },
  { to: '/browse', label: 'Duyệt thẻ', icon: 'manage_search' },
  { to: '/analytics', label: 'Tiến độ học tập', icon: 'insights' },
  { to: '/profile', label: 'Hồ sơ & Cài đặt', icon: 'person' },
];

function handleLogout() {
  moreOpen.value = false;
  authStore.logout();
  router.push('/login');
}
</script>
