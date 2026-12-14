<template>
  <div
    class="relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-indigo-100 font-bold text-primary select-none"
    :class="sizeClass"
  >
    <img
      v-if="src && !imgError"
      :src="src"
      :alt="name || 'Avatar'"
      class="h-full w-full object-cover"
      @error="imgError = true"
    />
    <span v-else>{{ initials }}</span>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';

const props = withDefaults(
  defineProps<{
    src?: string | null;
    name?: string | null;
    size?: 'sm' | 'md' | 'lg';
  }>(),
  {
    src: null,
    name: '',
    size: 'md',
  }
);

const imgError = ref(false);

watch(
  () => props.src,
  () => {
    imgError.value = false;
  }
);

const sizeClass = computed(() => {
  switch (props.size) {
    case 'sm':
      return 'h-8 w-8 text-xs';
    case 'lg':
      return 'h-16 w-16 text-xl';
    default:
      return 'h-9 w-9 text-sm';
  }
});

const initials = computed(() => {
  const cleaned = (props.name || 'M').trim();
  if (!cleaned) return 'M';
  const parts = cleaned.split(/\s+/);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
  }
  return cleaned.slice(0, 2).toUpperCase();
});
</script>
