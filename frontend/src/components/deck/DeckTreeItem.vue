<template>
  <div class="space-y-2">
    <div
      class="flex flex-wrap sm:flex-nowrap items-center justify-between gap-3 rounded-2xl border border-slate-200/80 bg-white px-4 py-3.5 hover:border-primary/30 hover:shadow-xs transition-all"
      :style="{ marginLeft: `${depth * 18}px` }"
    >
      <!-- Left: Expand + Deck Info -->
      <div class="flex items-center gap-2.5 min-w-0 flex-1">
        <button
          v-if="deck.children && deck.children.length > 0"
          type="button"
          class="flex h-7 w-7 shrink-0 items-center justify-center rounded-xl text-slate-400 hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
          :aria-label="expanded ? 'Thu gọn bộ thẻ con' : 'Mở rộng bộ thẻ con'"
          @click="expanded = !expanded"
        >
          <span class="material-symbols-outlined text-[18px]" aria-hidden="true">
            {{ expanded ? 'expand_more' : 'chevron_right' }}
          </span>
        </button>
        <div v-else class="w-7 shrink-0" />

        <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-primary">
          <span class="material-symbols-outlined text-[19px]" aria-hidden="true">
            {{ depth > 0 ? 'folder_open' : 'collections_bookmark' }}
          </span>
        </div>

        <div class="min-w-0 flex-1">
          <p class="font-bold text-sm text-slate-900 truncate">{{ displayName }}</p>
          <div class="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <span>{{ deck.total_cards }} thẻ</span>
            <span v-if="pendingCount > 0" class="font-semibold text-primary">
              · {{ pendingCount }} cần học
            </span>
            <span v-else class="font-medium text-emerald-600">· Đã hoàn thành</span>
          </div>
        </div>
      </div>

      <!-- Right: Clean 3-Action Bar (Học, Quiz, Overflow ⋯) -->
      <div class="flex items-center gap-2 shrink-0">
        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-xl bg-primary hover:bg-indigo-700 px-3.5 py-2 text-xs font-bold text-white transition-colors cursor-pointer"
          @click="$emit('study', deck)"
        >
          <span class="material-symbols-outlined text-[16px]" aria-hidden="true">play_arrow</span>
          <span>Học</span>
        </button>

        <router-link
          :to="`/games?deck_id=${deck.id}`"
          class="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 transition-colors"
        >
          <span class="material-symbols-outlined text-[16px] text-primary" aria-hidden="true">quiz</span>
          <span>Quiz</span>
        </router-link>

        <!-- Overflow Menu -->
        <div ref="menuRef" class="relative">
          <button
            type="button"
            class="flex h-8 w-8 items-center justify-center rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-100 cursor-pointer transition-colors"
            aria-label="Thao tác khác"
            aria-haspopup="menu"
            :aria-expanded="menuOpen"
            @click="menuOpen = !menuOpen"
          >
            <span class="material-symbols-outlined text-[18px]" aria-hidden="true">more_horiz</span>
          </button>

          <div
            v-if="menuOpen"
            role="menu"
            class="absolute right-0 mt-1.5 w-52 rounded-xl border border-slate-100 bg-white py-1.5 shadow-xl z-40"
          >
            <button
              type="button"
              role="menuitem"
              class="menu-item"
              @click="trigger('add-card')"
            >
              <span class="material-symbols-outlined text-[17px]" aria-hidden="true">add_card</span>
              <span>Thêm thẻ mới</span>
            </button>

            <router-link
              :to="`/decks/${deck.id}/network`"
              role="menuitem"
              class="menu-item"
              @click="menuOpen = false"
            >
              <span class="material-symbols-outlined text-[17px] text-primary" aria-hidden="true">hub</span>
              <span>Mạng tri thức AI</span>
            </router-link>

            <router-link
              :to="`/decks/${deck.id}/stats`"
              role="menuitem"
              class="menu-item"
              @click="menuOpen = false"
            >
              <span class="material-symbols-outlined text-[17px]" aria-hidden="true">bar_chart</span>
              <span>Thống kê bộ thẻ</span>
            </router-link>

            <button
              type="button"
              role="menuitem"
              class="menu-item"
              @click="trigger('options')"
            >
              <span class="material-symbols-outlined text-[17px]" aria-hidden="true">tune</span>
              <span>Cài đặt mục tiêu</span>
            </button>

            <button
              type="button"
              role="menuitem"
              class="menu-item"
              @click="trigger('create-sub')"
            >
              <span class="material-symbols-outlined text-[17px]" aria-hidden="true">create_new_folder</span>
              <span>Tạo bộ thẻ con</span>
            </button>

            <button
              type="button"
              role="menuitem"
              class="menu-item"
              @click="triggerExport"
            >
              <span class="material-symbols-outlined text-[17px]" aria-hidden="true">download</span>
              <span>Xuất file .apkg</span>
            </button>

            <button
              v-if="(deck.children && deck.children.length > 0) || depth > 0"
              type="button"
              role="menuitem"
              class="menu-item"
              @click="triggerSplit"
            >
              <span class="material-symbols-outlined text-[17px]" aria-hidden="true">call_split</span>
              <span>{{ deck.children?.length ? 'Tách bộ thẻ con ra ngoài' : 'Tách thành bộ thẻ riêng' }}</span>
            </button>

            <button
              type="button"
              role="menuitem"
              class="menu-item"
              @click="trigger('edit')"
            >
              <span class="material-symbols-outlined text-[17px]" aria-hidden="true">edit</span>
              <span>Đổi tên</span>
            </button>

            <div class="my-1 border-t border-slate-100" />

            <button
              type="button"
              role="menuitem"
              class="menu-item text-red-600 hover:bg-red-50"
              @click="trigger('delete')"
            >
              <span class="material-symbols-outlined text-[17px]" aria-hidden="true">delete</span>
              <span>Xóa bộ thẻ</span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Recursive Children -->
    <template v-if="expanded && deck.children?.length">
      <DeckTreeItem
        v-for="child in deck.children"
        :key="child.id"
        :deck="child"
        :depth="depth + 1"
        @study="$emit('study', $event)"
        @add-card="$emit('add-card', $event)"
        @create-sub="$emit('create-sub', $event)"
        @options="$emit('options', $event)"
        @edit="$emit('edit', $event)"
        @delete="$emit('delete', $event)"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import api from '../../api/client';
import { useDeckStore } from '../../stores/deck';
import { useToastStore } from '../../stores/toast';
import type { DeckTree } from '../../types';

const props = withDefaults(
  defineProps<{
    deck: DeckTree;
    depth?: number;
  }>(),
  {
    depth: 0,
  }
);

const emit = defineEmits<{
  (e: 'study', deck: DeckTree): void;
  (e: 'add-card', deck: DeckTree): void;
  (e: 'create-sub', deck: DeckTree): void;
  (e: 'options', deck: DeckTree): void;
  (e: 'edit', deck: DeckTree): void;
  (e: 'delete', deck: DeckTree): void;
}>();

const deckStore = useDeckStore();
const toastStore = useToastStore();
const expanded = ref(!props.deck.is_collapsed);
const menuOpen = ref(false);
const menuRef = ref<HTMLElement | null>(null);

const displayName = computed(() => {
  const parts = props.deck.name.split('::');
  return parts[parts.length - 1];
});

const pendingCount = computed(() => {
  return (props.deck.counts?.new || 0) + (props.deck.counts?.learning || 0) + (props.deck.counts?.due || 0);
});

function trigger(event: 'add-card' | 'create-sub' | 'options' | 'edit' | 'delete') {
  menuOpen.value = false;
  switch (event) {
    case 'add-card':
      emit('add-card', props.deck);
      break;
    case 'create-sub':
      emit('create-sub', props.deck);
      break;
    case 'options':
      emit('options', props.deck);
      break;
    case 'edit':
      emit('edit', props.deck);
      break;
    case 'delete':
      emit('delete', props.deck);
      break;
  }
}

async function triggerExport() {
  menuOpen.value = false;
  try {
    const res = await api.get(`/import-export/export/deck/${props.deck.id}`, {
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement('a');
    link.href = url;
    const safeName = props.deck.name.replace(/[^\w\s-]/g, '_').replace(/\s+/g, '_');
    link.setAttribute('download', `${safeName || 'memora_deck'}.apkg`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
    toastStore.success('Đã xuất file .apkg thành công!');
  } catch {
    toastStore.error('Xuất file .apkg thất bại. Vui lòng thử lại.');
  }
}

async function triggerSplit() {
  menuOpen.value = false;
  try {
    await api.post(`/decks/${props.deck.id}/split`);
    await deckStore.fetchDecks();
    toastStore.success('Đã tách thành các bộ thẻ độc lập!');
  } catch (err: any) {
    toastStore.error(err?.response?.data?.detail || 'Không thể tách bộ thẻ này.');
  }
}

function onDocClick(event: MouseEvent) {
  if (menuOpen.value && menuRef.value && !menuRef.value.contains(event.target as Node)) {
    menuOpen.value = false;
  }
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && menuOpen.value) {
    menuOpen.value = false;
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

<style scoped>
.menu-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 0.625rem;
  padding: 0.55rem 0.9rem;
  font-size: 0.8125rem;
  font-weight: 500;
  color: #334155;
  text-align: left;
  cursor: pointer;
  transition: background-color 0.15s ease;
}

.menu-item:hover {
  background-color: #f8fafc;
}
</style>
