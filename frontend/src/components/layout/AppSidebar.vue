<template>
  <aside
    class="hidden lg:flex fixed inset-y-0 left-0 z-30 w-60 flex-col bg-white border-r border-slate-100 px-4 py-5"
    aria-label="Điều hướng chính"
  >
    <!-- Brand -->
    <router-link
      to="/dashboard"
      class="flex items-center gap-2.5 px-2 mb-7 rounded-xl py-1 hover:opacity-90 transition-opacity"
    >
      <img src="/memora-icon.png" alt="Memora" class="h-9 w-9 object-contain shrink-0" />
      <span class="text-lg font-extrabold tracking-tight text-slate-900">Memora</span>
    </router-link>

    <!-- Primary Study Flow -->
    <nav class="flex-1 space-y-1">
      <router-link
        v-for="item in primaryLinks"
        :key="item.to"
        :to="item.to"
        class="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition-all cursor-pointer"
        :class="
          isActive(item.match)
            ? 'bg-indigo-50 text-primary'
            : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
        "
      >
        <span class="material-symbols-outlined text-[20px]" aria-hidden="true">{{ item.icon }}</span>
        <span>{{ item.label }}</span>
      </router-link>

      <div class="my-4 border-t border-slate-100" />

      <router-link
        v-for="item in secondaryLinks"
        :key="item.to"
        :to="item.to"
        class="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all cursor-pointer"
        :class="
          isActive(item.match)
            ? 'bg-indigo-50 text-primary font-semibold'
            : 'text-slate-500 hover:bg-slate-50 hover:text-slate-900'
        "
      >
        <span class="material-symbols-outlined text-[20px]" aria-hidden="true">{{ item.icon }}</span>
        <span>{{ item.label }}</span>
      </router-link>
    </nav>
  </aside>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router';

const route = useRoute();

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
