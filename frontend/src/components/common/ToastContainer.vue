<template>
  <Teleport to="body">
    <div
      class="fixed top-4 right-4 z-[9999] flex flex-col gap-2.5 max-w-sm w-[calc(100vw-2rem)] pointer-events-none"
      role="region"
      aria-live="polite"
      aria-label="Thông báo"
    >
      <TransitionGroup name="toast-slide">
        <div
          v-for="item in toastStore.items"
          :key="item.id"
          class="pointer-events-auto flex items-start gap-3 rounded-xl border px-4 py-3 shadow-lg backdrop-blur-md transition-all"
          :class="toneClasses(item.type)"
        >
          <span class="material-symbols-outlined text-[20px] shrink-0 mt-0.5" aria-hidden="true">
            {{ toneIcon(item.type) }}
          </span>
          <p class="text-sm font-medium leading-snug flex-1">{{ item.message }}</p>
          <button
            type="button"
            class="shrink-0 rounded-xl p-1 opacity-70 hover:opacity-100 transition-opacity cursor-pointer"
            aria-label="Đóng thông báo"
            @click="toastStore.remove(item.id)"
          >
            <span class="material-symbols-outlined text-[18px]" aria-hidden="true">close</span>
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { useToastStore, type ToastType } from '../../stores/toast';

const toastStore = useToastStore();

function toneClasses(type: ToastType): string {
  switch (type) {
    case 'success':
      return 'bg-emerald-50/95 border-emerald-200 text-emerald-950';
    case 'error':
      return 'bg-red-50/95 border-red-200 text-red-950';
    case 'warning':
      return 'bg-amber-50/95 border-amber-200 text-amber-950';
    default:
      return 'bg-white/95 border-slate-200 text-slate-900';
  }
}

function toneIcon(type: ToastType): string {
  switch (type) {
    case 'success':
      return 'check_circle';
    case 'error':
      return 'error';
    case 'warning':
      return 'warning';
    default:
      return 'info';
  }
}
</script>

<style scoped>
.toast-slide-enter-active,
.toast-slide-leave-active {
  transition: all 0.22s ease;
}
.toast-slide-enter-from {
  opacity: 0;
  transform: translateY(-8px) scale(0.97);
}
.toast-slide-leave-to {
  opacity: 0;
  transform: translateX(16px);
}
</style>
