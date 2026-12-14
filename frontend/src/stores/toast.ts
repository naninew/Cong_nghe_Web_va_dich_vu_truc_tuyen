import { defineStore } from 'pinia';
import { ref } from 'vue';

export type ToastType = 'success' | 'error' | 'info' | 'warning';

export interface ToastItem {
  id: number;
  message: string;
  type: ToastType;
}

export const useToastStore = defineStore('toast', () => {
  const items = ref<ToastItem[]>([]);
  let nextId = 1;

  function show(message: string, type: ToastType = 'info', durationMs: number = 3400) {
    const id = nextId++;
    items.value.push({ id, message, type });
    if (durationMs > 0) {
      window.setTimeout(() => remove(id), durationMs);
    }
    return id;
  }

  function success(message: string, durationMs = 3200) {
    return show(message, 'success', durationMs);
  }

  function error(message: string, durationMs = 4500) {
    return show(message, 'error', durationMs);
  }

  function warning(message: string, durationMs = 3800) {
    return show(message, 'warning', durationMs);
  }

  function info(message: string, durationMs = 3200) {
    return show(message, 'info', durationMs);
  }

  function remove(id: number) {
    items.value = items.value.filter((item) => item.id !== id);
  }

  return {
    items,
    show,
    success,
    error,
    warning,
    info,
    remove,
  };
});
