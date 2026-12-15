<template>
  <aside
    class="hidden lg:flex fixed inset-y-0 left-0 z-30 flex-col bg-white border-r border-slate-100 py-5 transition-all duration-200"
    :class="isSidebarCollapsed ? 'w-[72px] px-2.5' : 'w-60 px-4'"
    aria-label="Điều hướng chính"
  >
    <!-- Brand + Collapse Toggle -->
    <div
      class="flex items-center mb-7 px-1"
      :class="isSidebarCollapsed ? 'flex-col gap-3' : 'justify-between gap-2'"
    >
      <router-link
        to="/dashboard"
        class="flex items-center gap-2.5 rounded-xl py-1 hover:opacity-90 transition-opacity"
        :title="isSidebarCollapsed ? 'Memora' : undefined"
      >
        <img src="/memora-icon.png" alt="Memora" class="h-9 w-9 object-contain shrink-0" />
        <span v-if="!isSidebarCollapsed" class="text-lg font-extrabold tracking-tight text-slate-900">Memora</span>
      </router-link>

      <button
        type="button"
        class="flex h-8 w-8 items-center justify-center rounded-xl text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition-colors cursor-pointer shrink-0"
        :title="isSidebarCollapsed ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'"
        :aria-label="isSidebarCollapsed ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'"
        @click="toggleSidebar"
      >
        <span class="material-symbols-outlined text-[20px]" aria-hidden="true">menu</span>
      </button>
    </div>

    <!-- Primary Study Flow -->
    <nav class="flex-1 space-y-1">
      <router-link
        v-for="item in primaryLinks"
        :key="item.to"
        :to="item.to"
        :title="isSidebarCollapsed ? item.label : undefined"
        class="flex items-center rounded-xl py-2.5 text-sm font-semibold transition-all cursor-pointer"
        :class="[
          isSidebarCollapsed ? 'justify-center px-2' : 'gap-3 px-3',
          isActive(item.match)
            ? 'bg-indigo-50 text-primary'
            : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900',
        ]"
      >
        <span class="material-symbols-outlined text-[20px] shrink-0" aria-hidden="true">{{ item.icon }}</span>
        <span v-if="!isSidebarCollapsed" class="truncate">{{ item.label }}</span>
      </router-link>

      <div class="my-4 border-t border-slate-100" />

      <router-link
        v-for="item in secondaryLinks"
        :key="item.to"
        :to="item.to"
        :title="isSidebarCollapsed ? item.label : undefined"
        class="flex items-center rounded-xl py-2.5 text-sm font-medium transition-all cursor-pointer"
        :class="[
          isSidebarCollapsed ? 'justify-center px-2' : 'gap-3 px-3',
          isActive(item.match)
            ? 'bg-indigo-50 text-primary font-semibold'
            : 'text-slate-500 hover:bg-slate-50 hover:text-slate-900',
        ]"
      >
        <span class="material-symbols-outlined text-[20px] shrink-0" aria-hidden="true">{{ item.icon }}</span>
        <span v-if="!isSidebarCollapsed" class="truncate">{{ item.label }}</span>
      </router-link>
    </nav>
  </aside>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router';
import { useSidebar } from '../../composables/useSidebar';

const route = useRoute();
const { isSidebarCollapsed, toggleSidebar } = useSidebar();

const primaryLinks = [
  { to: '/dashboard', label: 'Trang chủ', icon: 'home', match: ['/dashboard', '/'] },
  { to: '/library', label: 'Bộ thẻ', icon: 'collections_bookmark', match: ['/library'] },
  { to: '/study', label: 'Học thẻ', icon: 'school', match: ['/study'] },
  { to: '/games', label: 'Quiz', icon: 'quiz', match: ['/games'] },
  { to: '/knowledge', label: 'Mạng AI', icon: 'hub', match: ['/knowledge', '/network'] },
];

const secondaryLinks = [
  { to: '/browse', label: 'Duyệt thẻ', icon: 'manage_search', match: ['/browse'] },
  { to: '/analytics', label: 'Tiến độ', icon: 'insights', match: ['/analytics', '/stats'] },
];

function isActive(matches: string[]): boolean {
  return matches.some((m) => (m === '/' ? route.path === '/' : route.path.startsWith(m) || route.path.includes(m)));
}
</script>
