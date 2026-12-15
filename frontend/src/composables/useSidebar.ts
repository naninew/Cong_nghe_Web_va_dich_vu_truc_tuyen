import { ref } from 'vue';

const STORAGE_KEY = 'memora_sidebar_collapsed';
const isCollapsed = ref(localStorage.getItem(STORAGE_KEY) === '1');

export function useSidebar() {
  function toggleSidebar() {
    isCollapsed.value = !isCollapsed.value;
    localStorage.setItem(STORAGE_KEY, isCollapsed.value ? '1' : '0');
  }

  return {
    isSidebarCollapsed: isCollapsed,
    toggleSidebar,
  };
}
