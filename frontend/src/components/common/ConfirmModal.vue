<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 backdrop-blur-xs p-4"
      role="dialog"
      aria-modal="true"
      :aria-labelledby="titleId"
      @click.self="$emit('cancel')"
    >
      <div class="w-full max-w-md rounded-xl bg-white p-6 shadow-xl border border-slate-100">
        <div class="flex items-start gap-3">
          <div
            class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl"
            :class="danger ? 'bg-red-50 text-red-600' : 'bg-indigo-50 text-primary'"
          >
            <span class="material-symbols-outlined text-[22px]" aria-hidden="true">
              {{ danger ? 'delete_forever' : 'help' }}
            </span>
          </div>
          <div class="flex-1 min-w-0">
            <h3 :id="titleId" class="text-base font-bold text-slate-900">{{ title }}</h3>
            <p class="mt-1.5 text-sm text-slate-600 leading-relaxed">{{ message }}</p>
          </div>
        </div>

        <div class="mt-6 flex items-center justify-end gap-2.5">
          <button
            type="button"
            class="rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 transition-colors cursor-pointer"
            @click="$emit('cancel')"
          >
            {{ cancelText }}
          </button>
          <button
            type="button"
            class="rounded-xl px-4 py-2 text-sm font-semibold text-white transition-colors cursor-pointer disabled:opacity-60"
            :class="danger ? 'bg-red-600 hover:bg-red-700' : 'bg-primary hover:bg-indigo-700'"
            :disabled="loading"
            @click="$emit('confirm')"
          >
            {{ loading ? 'Đang xử lý...' : confirmText }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { onBeforeUnmount, watch } from 'vue';

const props = withDefaults(
  defineProps<{
    open: boolean;
    title: string;
    message: string;
    confirmText?: string;
    cancelText?: string;
    danger?: boolean;
    loading?: boolean;
  }>(),
  {
    confirmText: 'Xác nhận',
    cancelText: 'Hủy',
    danger: false,
    loading: false,
  }
);

const emit = defineEmits<{
  (e: 'confirm'): void;
  (e: 'cancel'): void;
}>();

const titleId = `confirm-modal-${Math.random().toString(36).slice(2, 8)}`;

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && props.open && !props.loading) {
    emit('cancel');
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      window.addEventListener('keydown', onKeydown);
    } else {
      window.removeEventListener('keydown', onKeydown);
    }
  },
  { immediate: true }
);

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown);
});
</script>
