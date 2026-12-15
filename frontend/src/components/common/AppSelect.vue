<template>
  <div ref="rootRef" class="relative w-full">
    <button
      type="button"
      class="w-full flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-left text-sm text-slate-900 hover:border-slate-300 focus:border-primary focus:outline-none transition-colors cursor-pointer"
      :class="triggerClass"
      :aria-label="ariaLabel"
      aria-haspopup="listbox"
      :aria-expanded="open"
      @click="toggleOpen"
    >
      <span class="truncate font-medium" :class="selectedOption ? 'text-slate-900' : 'text-slate-400'">
        {{ selectedOption ? selectedOption.fullLabel || selectedOption.label : placeholder }}
      </span>
      <span
        class="material-symbols-outlined text-[18px] text-slate-400 shrink-0 transition-transform duration-150"
        :class="open ? 'rotate-180 text-primary' : ''"
        aria-hidden="true"
      >
        expand_more
      </span>
    </button>

    <div
      v-if="open"
      class="absolute left-0 right-0 z-50 mt-1.5 rounded-xl border border-slate-200 bg-white shadow-lg overflow-hidden"
      role="listbox"
    >
      <div v-if="showSearch" class="border-b border-slate-100 p-2 bg-slate-50/70">
        <div class="relative">
          <span
            class="material-symbols-outlined absolute left-2.5 top-1/2 -translate-y-1/2 text-[16px] text-slate-400 pointer-events-none"
            aria-hidden="true"
          >
            search
          </span>
          <input
            ref="searchInputRef"
            v-model="query"
            type="search"
            placeholder="Tìm nhanh..."
            class="w-full rounded-md border border-slate-200 bg-white pl-8 pr-2.5 py-1.5 text-xs text-slate-800 placeholder:text-slate-400 focus:border-primary focus:outline-none"
            @click.stop
          />
        </div>
      </div>

      <div class="max-h-72 overflow-y-auto py-1">
        <div v-if="filteredOptions.length === 0" class="px-3.5 py-4 text-center text-xs text-slate-400">
          Không tìm thấy lựa chọn phù hợp
        </div>

        <button
          v-for="opt in filteredOptions"
          :key="String(opt.value)"
          type="button"
          role="option"
          :disabled="opt.disabled"
          :aria-selected="opt.value === modelValue"
          class="w-full flex items-center justify-between gap-3 px-3.5 py-2 text-left text-sm transition-colors cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
          :class="
            opt.value === modelValue
              ? 'bg-indigo-50 text-primary font-semibold'
              : 'text-slate-700 hover:bg-slate-50'
          "
          :style="opt.depth ? { paddingLeft: `${14 + opt.depth * 14}px` } : undefined"
          @click="selectOption(opt)"
        >
          <span class="truncate">{{ opt.label }}</span>
          <span class="flex items-center gap-2 shrink-0">
            <span v-if="opt.badge" class="text-xs text-slate-400 font-normal">
              {{ opt.badge }}
            </span>
            <span
              v-if="opt.value === modelValue"
              class="material-symbols-outlined text-[16px] text-primary"
              aria-hidden="true"
            >
              check
            </span>
          </span>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts" generic="T extends string | number | null">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue';

export interface SelectOption<V = string | number | null> {
  value: V;
  label: string;
  fullLabel?: string;
  badge?: string;
  depth?: number;
  disabled?: boolean;
}

const props = withDefaults(
  defineProps<{
    modelValue: T;
    options: SelectOption<T>[];
    placeholder?: string;
    searchable?: boolean;
    ariaLabel?: string;
    triggerClass?: string;
  }>(),
  {
    placeholder: 'Chọn một mục...',
    searchable: undefined,
    ariaLabel: '',
    triggerClass: '',
  }
);

const emit = defineEmits<{
  (e: 'update:modelValue', value: T): void;
  (e: 'change', value: T): void;
}>();

const open = ref(false);
const query = ref('');
const rootRef = ref<HTMLElement | null>(null);
const searchInputRef = ref<HTMLInputElement | null>(null);

const selectedOption = computed(() => props.options.find((o) => o.value === props.modelValue) || null);

const showSearch = computed(() => {
  if (props.searchable !== undefined) return props.searchable;
  return props.options.length > 8;
});

const filteredOptions = computed(() => {
  const q = query.value.trim().toLowerCase();
  if (!q) return props.options;
  return props.options.filter(
    (o) =>
      o.label.toLowerCase().includes(q) ||
      (o.fullLabel && o.fullLabel.toLowerCase().includes(q))
  );
});

async function toggleOpen() {
  open.value = !open.value;
  if (open.value) {
    query.value = '';
    if (showSearch.value) {
      await nextTick();
      searchInputRef.value?.focus();
    }
  }
}

function selectOption(opt: SelectOption<T>) {
  if (opt.disabled) return;
  emit('update:modelValue', opt.value);
  emit('change', opt.value);
  open.value = false;
}

function onDocClick(event: MouseEvent) {
  if (open.value && rootRef.value && !rootRef.value.contains(event.target as Node)) {
    open.value = false;
  }
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && open.value) {
    open.value = false;
  }
}

onMounted(() => {
  document.addEventListener('click', onDocClick);
  window.addEventListener('keydown', onKeydown);
});

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocClick);
  window.removeEventListener('keydown', onKeydown);
});
</script>
