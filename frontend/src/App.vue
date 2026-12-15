<template>
  <div class="min-h-screen bg-surface flex flex-col font-sans text-on-surface">
    <!-- Desktop Sidebar (hidden on login and mobile) -->
    <AppSidebar v-if="!isAuthPage" />

    <!-- Desktop Header -->
    <AppHeader v-if="!isAuthPage" />

    <!-- Main Content Area with sidebar offset on desktop -->
    <main
      class="flex-1 flex flex-col transition-all duration-200"
      :class="!isAuthPage ? (isSidebarCollapsed ? 'lg:pl-[72px] pt-16 pb-20 lg:pb-0' : 'lg:pl-60 pt-16 pb-20 lg:pb-0') : ''"
    >
      <router-view />
    </main>

    <!-- Mobile Bottom Navigation Dock -->
    <MobileBottomNav v-if="!isAuthPage" />
    <ToastContainer />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue';
import { useRoute } from 'vue-router';
import { useAuthStore } from './stores/auth';
import { useSidebar } from './composables/useSidebar';
import AppSidebar from './components/layout/AppSidebar.vue';
import AppHeader from './components/layout/AppHeader.vue';
import MobileBottomNav from './components/layout/MobileBottomNav.vue';
import ToastContainer from './components/common/ToastContainer.vue';

const route = useRoute();
const authStore = useAuthStore();
const { isSidebarCollapsed } = useSidebar();

const isAuthPage = computed(() => route.path === '/login');

onMounted(async () => {
  if (authStore.isAuthenticated && !authStore.user) {
    await authStore.fetchProfile();
  }
});
</script>
