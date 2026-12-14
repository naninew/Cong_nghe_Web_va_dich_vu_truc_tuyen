<template>
  <div class="w-full max-w-7xl mx-auto px-4 sm:px-8 py-6 sm:py-8 space-y-5">
    <!-- Header -->
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
      <div>
        <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Duyệt thẻ</h1>
      </div>
      <span class="text-xs font-semibold text-slate-500">
        Tổng cộng {{ total }} thẻ
      </span>
    </div>

    <!-- Filters Bar -->
    <div class="space-y-3 rounded-2xl border border-slate-200 bg-white p-4">
      <div class="grid grid-cols-1 sm:grid-cols-12 gap-3">
        <div class="sm:col-span-6 relative">
          <span
            class="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-[18px] text-slate-400 pointer-events-none"
            aria-hidden="true"
          >
            search
          </span>
          <input
            v-model="searchText"
            type="search"
            placeholder="Tìm theo từ khóa, nghĩa hoặc nhãn..."
            class="w-full rounded-xl bg-slate-50 border border-slate-200 pl-9 pr-3 py-2 text-sm text-slate-800 focus:bg-white focus:border-primary focus:outline-none"
            @keydown.enter="applyFilters"
          />
        </div>

        <div class="sm:col-span-4">
          <AppSelect
            v-model="selectedDeckId"
            :options="deckSelectOptions"
            aria-label="Lọc theo bộ thẻ"
            @change="applyFilters"
          />
        </div>

        <div class="sm:col-span-2 flex gap-2">
          <button
            type="button"
            class="flex-1 rounded-xl bg-primary px-3 py-2 text-sm font-bold text-white hover:bg-indigo-700 transition-colors cursor-pointer"
            @click="applyFilters"
          >
            Lọc
          </button>
        </div>
      </div>

      <!-- Quick State Icon Tabs -->
      <div class="flex flex-wrap items-center gap-2 pt-1">
        <button
          v-for="tab in stateTabs"
          :key="tab.value"
          type="button"
          class="inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-xs font-bold transition-colors cursor-pointer"
          :class="
            selectedState === tab.value
              ? 'bg-primary text-white'
              : 'bg-slate-200/75 text-slate-800 hover:bg-slate-200'
          "
          @click="selectStateTab(tab.value)"
        >
          <span class="material-symbols-outlined text-[17px]" aria-hidden="true">{{ tab.icon }}</span>
          <span>{{ tab.label }}</span>
        </button>
      </div>
    </div>

    <!-- Loading -->
    <div v-if="isLoading" class="space-y-3 animate-pulse">
      <div v-for="i in 5" :key="i" class="h-16 rounded-xl bg-slate-200/70" />
    </div>

    <!-- Empty -->
    <div
      v-else-if="items.length === 0"
      class="rounded-2xl border border-slate-200/80 bg-white p-10 text-center"
    >
      <span class="material-symbols-outlined text-[40px] text-slate-300" aria-hidden="true">search_off</span>
      <h2 class="mt-3 text-base font-bold text-slate-900">Không có thẻ nào khớp bộ lọc</h2>
      <p class="mt-1 text-sm text-slate-500">Thử thay đổi từ khóa hoặc chọn lại bộ thẻ.</p>
    </div>

    <template v-else>
      <!-- Desktop Table -->
      <div class="hidden md:block overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-xs">
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="border-b border-slate-100 bg-slate-50/80 text-[11px] font-bold uppercase tracking-wider text-slate-500">
                <th v-for="col in visibleColumns" :key="col" class="px-4 py-3">{{ col }}</th>
                <th class="px-4 py-3">Bộ thẻ</th>
                <th class="px-4 py-3">Trạng thái</th>
                <th class="px-4 py-3 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 text-sm">
              <tr v-for="item in items" :key="item.id" class="hover:bg-slate-50/70 transition-colors">
                <td
                  v-for="(col, idx) in visibleColumns"
                  :key="col"
                  class="px-4 py-3 max-w-[230px] truncate"
                  :class="idx === 0 ? 'font-bold text-slate-900' : 'text-slate-600'"
                >
                  {{ fieldPreview(item, col, idx) }}
                </td>
                <td class="px-4 py-3 text-xs text-slate-500 max-w-[160px] truncate">
                  {{ item.deck_name }}
                </td>
                <td class="px-4 py-3">
                  <span
                    class="inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold"
                    :class="stateBadge(item.state_key)"
                  >
                    {{ item.state_label }}
                  </span>
                </td>
                <td class="px-4 py-3 text-right">
                  <div class="inline-flex items-center justify-end gap-1">
                    <button
                      type="button"
                      class="rounded-xl p-1.5 text-slate-500 hover:bg-slate-100 hover:text-primary cursor-pointer"
                      title="Sửa thẻ"
                      @click="openEditModal(item)"
                    >
                      <span class="material-symbols-outlined text-[18px]" aria-hidden="true">edit</span>
                    </button>
                    <button
                      type="button"
                      class="rounded-xl p-1.5 text-slate-500 hover:bg-slate-100 hover:text-amber-600 cursor-pointer"
                      :title="item.queue === -1 ? 'Bỏ tạm dừng' : 'Tạm dừng thẻ'"
                      @click="toggleSuspend(item)"
                    >
                      <span class="material-symbols-outlined text-[18px]" aria-hidden="true">
                        {{ item.queue === -1 ? 'play_circle' : 'pause_circle' }}
                      </span>
                    </button>
                    <button
                      type="button"
                      class="rounded-xl p-1.5 text-slate-500 hover:bg-slate-100 hover:text-indigo-600 cursor-pointer"
                      title="Đặt lại tiến độ học"
                      @click="requestReset(item)"
                    >
                      <span class="material-symbols-outlined text-[18px]" aria-hidden="true">restart_alt</span>
                    </button>
                    <button
                      type="button"
                      class="rounded-xl p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600 cursor-pointer"
                      title="Xóa thẻ"
                      @click="requestDelete(item)"
                    >
                      <span class="material-symbols-outlined text-[18px]" aria-hidden="true">delete</span>
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Mobile Card Stack -->
      <div class="md:hidden space-y-3">
        <article
          v-for="item in items"
          :key="item.id"
          class="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs space-y-2.5"
        >
          <div class="flex items-start justify-between gap-2">
            <div class="min-w-0">
              <p class="font-bold text-slate-900 truncate">
                {{ fieldPreview(item, visibleColumns[0] || '', 0) }}
              </p>
              <p v-if="visibleColumns[1]" class="mt-0.5 text-sm text-slate-600 line-clamp-2">
                {{ fieldPreview(item, visibleColumns[1], 1) }}
              </p>
            </div>
            <span
              class="shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
              :class="stateBadge(item.state_key)"
            >
              {{ item.state_label }}
            </span>
          </div>

          <div class="flex items-center justify-between pt-2 border-t border-slate-100 text-xs text-slate-500">
            <span class="truncate max-w-[160px]">{{ item.deck_name }}</span>
            <div class="flex items-center gap-1">
              <button
                type="button"
                class="rounded-xl px-2.5 py-1.5 font-semibold text-primary bg-indigo-50 cursor-pointer"
                @click="openEditModal(item)"
              >
                Sửa
              </button>
              <button
                type="button"
                class="rounded-xl px-2.5 py-1.5 font-semibold text-slate-600 bg-slate-100 cursor-pointer"
                @click="toggleSuspend(item)"
              >
                {{ item.queue === -1 ? 'Mở' : 'Dừng' }}
              </button>
              <button
                type="button"
                class="rounded-xl px-2.5 py-1.5 font-semibold text-red-600 bg-red-50 cursor-pointer"
                @click="requestDelete(item)"
              >
                Xóa
              </button>
            </div>
          </div>
        </article>
      </div>

      <!-- Pagination -->
      <div v-if="totalPages > 1" class="flex items-center justify-between pt-2">
        <button
          type="button"
          :disabled="page <= 1"
          class="rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 disabled:opacity-40 cursor-pointer"
          @click="changePage(page - 1)"
        >
          Trang trước
        </button>
        <span class="text-xs font-semibold text-slate-500">Trang {{ page }} / {{ totalPages }}</span>
        <button
          type="button"
          :disabled="page >= totalPages"
          class="rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold text-slate-700 disabled:opacity-40 cursor-pointer"
          @click="changePage(page + 1)"
        >
          Trang sau
        </button>
      </div>
    </template>

    <!-- Edit Card Modal -->
    <div
      v-if="editTarget"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 backdrop-blur-xs p-4"
      role="dialog"
      aria-modal="true"
      @click.self="editTarget = null"
    >
      <form
        class="w-full max-w-lg rounded-xl bg-white p-6 shadow-xl border border-slate-100 space-y-4 max-h-[90vh] overflow-y-auto"
        @submit.prevent="saveCardEdit"
      >
        <div class="flex items-center justify-between">
          <h2 class="text-lg font-bold text-slate-900">Chỉnh sửa thẻ</h2>
          <button type="button" class="text-slate-400 hover:text-slate-700 cursor-pointer" @click="editTarget = null">
            <span class="material-symbols-outlined text-[20px]" aria-hidden="true">close</span>
          </button>
        </div>

        <div v-for="fieldName in editTarget.field_order" :key="fieldName">
          <label class="block text-xs font-bold text-slate-600 mb-1">{{ fieldName }}</label>
          <textarea
            v-model="editFields[fieldName]"
            rows="2"
            class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-primary focus:outline-none"
          />
        </div>

        <div>
          <label class="block text-xs font-bold text-slate-600 mb-1">Nhãn (phân cách bằng dấu phẩy)</label>
          <input
            v-model="editTagsInput"
            type="text"
            class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-primary focus:outline-none"
          />
        </div>

        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
            @click="editTarget = null"
          >
            Hủy
          </button>
          <button
            type="submit"
            :disabled="isSavingEdit"
            class="rounded-xl bg-primary px-5 py-2 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
          >
            {{ isSavingEdit ? 'Đang lưu...' : 'Lưu thay đổi' }}
          </button>
        </div>
      </form>
    </div>

    <ConfirmModal
      :open="confirmModal.open"
      :title="confirmModal.title"
      :message="confirmModal.message"
      :confirm-text="confirmModal.confirmText"
      :danger="confirmModal.danger"
      :loading="confirmModal.loading"
      @cancel="confirmModal.open = false"
      @confirm="runConfirmedAction"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import api from '../api/client';
import { useDeckStore } from '../stores/deck';
import { useToastStore } from '../stores/toast';
import type { CardBrowseItem, DeckTree } from '../types';
import AppSelect from '../components/common/AppSelect.vue';
import ConfirmModal from '../components/common/ConfirmModal.vue';
import { buildDeckSelectOptions } from '../utils/deckOptions';

const route = useRoute();
const deckStore = useDeckStore();
const toastStore = useToastStore();

const items = ref<CardBrowseItem[]>([]);
const commonFields = ref<string[]>([]);
const total = ref(0);
const page = ref(1);
const totalPages = ref(1);
const isLoading = ref(true);

const searchText = ref((route.query.search as string) || '');
const selectedDeckId = ref<number | null>(
  route.query.deck_id ? Number(route.query.deck_id) : null
);
const selectedState = ref<string>((route.query.state as string) || 'all');

const stateTabs = [
  { value: 'all', label: 'Tất cả thẻ', icon: 'style' },
  { value: 'lapsed', label: 'Thẻ yếu', icon: 'warning' },
  { value: 'due', label: 'Đến hạn hôm nay', icon: 'schedule' },
  { value: 'learning', label: 'Đang học', icon: 'school' },
  { value: 'new', label: 'Thẻ mới', icon: 'add_circle' },
  { value: 'suspended', label: 'Tạm dừng', icon: 'pause_circle' },
];

function selectStateTab(stateVal: string) {
  selectedState.value = stateVal;
  applyFilters();
}

const editTarget = ref<CardBrowseItem | null>(null);
const editFields = reactive<Record<string, string>>({});
const editTagsInput = ref('');
const isSavingEdit = ref(false);

const confirmModal = reactive<{
  open: boolean;
  title: string;
  message: string;
  confirmText: string;
  danger: boolean;
  loading: boolean;
  action: (() => Promise<void>) | null;
}>({
  open: false,
  title: '',
  message: '',
  confirmText: 'Xác nhận',
  danger: false,
  loading: false,
  action: null,
});

const deckSelectOptions = computed(() =>
  buildDeckSelectOptions(deckStore.decks, { label: 'Tất cả bộ thẻ' })
);

const flatDecks = computed(() => {
  const out: DeckTree[] = [];
  const walk = (nodes: DeckTree[]) => {
    for (const n of nodes) {
      out.push(n);
      if (n.children?.length) walk(n.children);
    }
  };
  walk(deckStore.decks);
  return out;
});

const visibleColumns = computed(() => {
  if (commonFields.value.length > 0) return commonFields.value.slice(0, 2);
  return ['Mặt trước', 'Mặt sau'];
});

function fieldPreview(item: CardBrowseItem, col: string, fallbackIndex: number): string {
  if (item.field_previews && item.field_previews[col]) {
    return item.field_previews[col];
  }
  const key = item.field_order?.[fallbackIndex];
  return (key && (item.field_previews?.[key] || item.fields?.[key])) || '—';
}

function stateBadge(key: string): string {
  switch (key) {
    case 'new':
      return 'bg-sky-100 text-sky-900';
    case 'learning':
      return 'bg-tertiary-fixed text-on-tertiary-fixed';
    case 'lapsed':
      return 'bg-rose-100 text-rose-900';
    case 'suspended':
      return 'bg-slate-200 text-slate-800';
    default:
      return 'bg-secondary-fixed text-on-secondary-fixed';
  }
}

async function fetchCards() {
  isLoading.value = true;
  try {
    const res = await api.get('/cards/browse', {
      params: {
        deck_id: selectedDeckId.value || undefined,
        state: selectedState.value,
        search: searchText.value.trim() || undefined,
        page: page.value,
        page_size: 20,
      },
    });
    items.value = res.data.items || [];
    commonFields.value = res.data.common_fields || [];
    total.value = res.data.total || 0;
    totalPages.value = res.data.total_pages || 1;
  } catch {
    toastStore.error('Không thể tải danh sách thẻ.');
  } finally {
    isLoading.value = false;
  }
}

function applyFilters() {
  page.value = 1;
  fetchCards();
}

function changePage(nextPage: number) {
  page.value = nextPage;
  fetchCards();
}

function openEditModal(item: CardBrowseItem) {
  editTarget.value = item;
  for (const k of Object.keys(editFields)) delete editFields[k];
  for (const fieldName of item.field_order) {
    editFields[fieldName] = item.fields[fieldName] || '';
  }
  editTagsInput.value = (item.tags || []).join(', ');
}

async function saveCardEdit() {
  if (!editTarget.value) return;
  isSavingEdit.value = true;
  try {
    const tags = editTagsInput.value
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean);
    await api.patch(`/cards/${editTarget.value.id}`, {
      fields: { ...editFields },
      tags,
    });
    editTarget.value = null;
    await fetchCards();
    toastStore.success('Đã cập nhật nội dung thẻ.');
  } catch {
    toastStore.error('Lưu thay đổi thất bại.');
  } finally {
    isSavingEdit.value = false;
  }
}

async function toggleSuspend(item: CardBrowseItem) {
  const suspend = item.queue !== -1;
  try {
    await api.patch(`/cards/${item.id}`, { is_suspended: suspend });
    await fetchCards();
    toastStore.success(suspend ? 'Đã tạm dừng thẻ.' : 'Đã kích hoạt lại thẻ.');
  } catch {
    toastStore.error('Không thể cập nhật trạng thái thẻ.');
  }
}

function requestReset(item: CardBrowseItem) {
  confirmModal.title = 'Đặt lại tiến độ học?';
  confirmModal.message = 'Thẻ này sẽ quay về trạng thái Mới và bắt đầu lại lịch ôn tập.';
  confirmModal.confirmText = 'Đặt lại';
  confirmModal.danger = false;
  confirmModal.action = async () => {
    await api.post(`/cards/${item.id}/reset`);
    await fetchCards();
    toastStore.success('Đã đặt lại tiến độ thẻ.');
  };
  confirmModal.open = true;
}

function requestDelete(item: CardBrowseItem) {
  confirmModal.title = 'Xóa thẻ này?';
  confirmModal.message = 'Hành động này sẽ xóa vĩnh viễn thẻ khỏi bộ thẻ của bạn.';
  confirmModal.confirmText = 'Xóa thẻ';
  confirmModal.danger = true;
  confirmModal.action = async () => {
    await api.delete(`/cards/${item.id}`);
    await fetchCards();
    toastStore.success('Đã xóa thẻ.');
  };
  confirmModal.open = true;
}

async function runConfirmedAction() {
  if (!confirmModal.action) return;
  confirmModal.loading = true;
  try {
    await confirmModal.action();
    confirmModal.open = false;
  } catch {
    toastStore.error('Thao tác thất bại. Vui lòng thử lại.');
  } finally {
    confirmModal.loading = false;
  }
}

watch(
  () => route.query.search,
  (val) => {
    searchText.value = typeof val === 'string' ? val : '';
    page.value = 1;
    fetchCards();
  }
);

onMounted(async () => {
  await Promise.all([deckStore.fetchDecks(), fetchCards()]);
});
</script>
