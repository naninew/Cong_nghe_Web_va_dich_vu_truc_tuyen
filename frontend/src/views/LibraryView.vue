<template>
  <div class="w-full max-w-7xl mx-auto px-4 sm:px-8 py-6 sm:py-8 space-y-6">
    <!-- Top Header + Primary Actions -->
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Thư viện bộ thẻ</h1>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 transition-colors cursor-pointer"
          @click="openImportModal"
        >
          <span class="material-symbols-outlined text-[18px]" aria-hidden="true">upload_file</span>
          <span>Nhập .apkg</span>
        </button>

        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-xl bg-primary px-4 py-2.5 text-sm font-bold text-white shadow-xs hover:bg-indigo-700 transition-colors cursor-pointer"
          @click="openCreateModal(null)"
        >
          <span class="material-symbols-outlined text-[18px]" aria-hidden="true">add</span>
          <span>Tạo bộ thẻ</span>
        </button>
      </div>
    </div>

    <!-- Search Filter -->
    <div class="relative max-w-md">
      <span
        class="material-symbols-outlined absolute left-3.5 top-1/2 -translate-y-1/2 text-[18px] text-slate-400 pointer-events-none"
        aria-hidden="true"
      >
        search
      </span>
      <input
        v-model="searchQuery"
        type="search"
        placeholder="Lọc theo tên bộ thẻ..."
        aria-label="Lọc bộ thẻ"
        class="w-full rounded-xl border border-slate-200 bg-white pl-10 pr-4 py-2.5 text-sm text-slate-800 placeholder:text-slate-400 focus:border-primary focus:outline-none"
      />
    </div>

    <!-- Loading Skeleton -->
    <div v-if="deckStore.isLoading" class="space-y-3 animate-pulse">
      <div v-for="i in 4" :key="i" class="h-16 rounded-xl bg-slate-200/70" />
    </div>

    <!-- Empty State -->
    <div
      v-else-if="filteredDecks.length === 0"
      class="rounded-2xl border border-slate-200/80 bg-white p-10 text-center shadow-xs"
    >
      <div class="mx-auto flex h-14 w-14 items-center justify-center rounded-xl bg-indigo-50 text-primary">
        <span class="material-symbols-outlined text-[28px]" aria-hidden="true">collections_bookmark</span>
      </div>
      <h2 class="mt-4 text-lg font-bold text-slate-900">
        {{ searchQuery ? 'Không tìm thấy bộ thẻ phù hợp' : 'Bạn chưa có bộ thẻ nào' }}
      </h2>
      <p class="mt-1.5 text-sm text-slate-500 max-w-md mx-auto">
        {{
          searchQuery
            ? 'Thử tìm với từ khóa khác hoặc xóa bộ lọc hiện tại.'
            : 'Tạo bộ thẻ mẫu 12 từ vựng để bắt đầu ngay, hoặc nhập file .apkg từ máy tính.'
        }}
      </p>
      <div v-if="!searchQuery" class="mt-6 flex flex-wrap items-center justify-center gap-3">
        <button
          type="button"
          :disabled="isCreatingSample"
          class="inline-flex items-center gap-2 rounded-xl bg-primary px-5 py-2.5 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
          @click="handleCreateSample"
        >
          <span class="material-symbols-outlined text-[18px]" aria-hidden="true">auto_awesome</span>
          <span>{{ isCreatingSample ? 'Đang tạo...' : 'Tạo bộ thẻ mẫu (12 thẻ)' }}</span>
        </button>
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
          @click="openImportModal"
        >
          <span class="material-symbols-outlined text-[18px]" aria-hidden="true">upload_file</span>
          <span>Nhập file .apkg</span>
        </button>
      </div>
    </div>

    <!-- Deck Tree List -->
    <div v-else class="space-y-2.5">
      <DeckTreeItem
        v-for="deck in filteredDecks"
        :key="deck.id"
        :deck="deck"
        @study="openStudyModal"
        @add-card="openAddCardModal"
        @create-sub="openCreateModal"
        @options="openOptionsModal"
        @edit="openEditModal"
        @delete="requestDeleteDeck"
      />
    </div>

    <!-- Create / Rename Deck Modal -->
    <div
      v-if="deckFormOpen"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 backdrop-blur-xs p-4"
      role="dialog"
      aria-modal="true"
      @click.self="deckFormOpen = false"
    >
      <form
        class="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl border border-slate-100 space-y-4"
        @submit.prevent="saveDeckForm"
      >
        <h2 class="text-lg font-bold text-slate-900">
          {{ editingDeck ? 'Đổi tên bộ thẻ' : parentDeck ? `Tạo bộ thẻ con trong "${parentDeck.name}"` : 'Tạo bộ thẻ mới' }}
        </h2>

        <div>
          <label class="block text-xs font-bold text-slate-600 mb-1.5">Tên bộ thẻ</label>
          <input
            v-model="deckForm.name"
            type="text"
            required
            placeholder="Ví dụ: Tiếng Nhật N3 hoặc Công nghệ Web"
            class="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-900 focus:border-primary focus:outline-none"
          />
        </div>

        <div>
          <label class="block text-xs font-bold text-slate-600 mb-1.5">Mô tả ngắn (tùy chọn)</label>
          <textarea
            v-model="deckForm.description"
            rows="2"
            placeholder="Ghi chú nội dung chính của bộ thẻ..."
            class="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-sm text-slate-900 focus:border-primary focus:outline-none"
          />
        </div>

        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
            @click="deckFormOpen = false"
          >
            Hủy
          </button>
          <button
            type="submit"
            :disabled="isSavingDeck"
            class="rounded-xl bg-primary px-5 py-2 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
          >
            {{ isSavingDeck ? 'Đang lưu...' : 'Lưu lại' }}
          </button>
        </div>
      </form>
    </div>

    <!-- Import APKG Modal -->
    <div
      v-if="importOpen"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 backdrop-blur-xs p-4"
      role="dialog"
      aria-modal="true"
      @click.self="!isImporting && (importOpen = false)"
    >
      <div class="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl border border-slate-100 space-y-5">
        <div class="flex items-start justify-between">
          <div>
            <h2 class="text-lg font-bold text-slate-900">Nhập bộ thẻ Anki (.apkg)</h2>
            <p class="mt-1 text-xs text-slate-500">Hỗ trợ đầy đủ thẻ chữ, âm thanh và hình ảnh.</p>
          </div>
          <button
            v-if="!isImporting"
            type="button"
            class="text-slate-400 hover:text-slate-700 cursor-pointer"
            @click="importOpen = false"
          >
            <span class="material-symbols-outlined text-[20px]" aria-hidden="true">close</span>
          </button>
        </div>

        <label
          class="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 hover:border-primary bg-slate-50/70 p-6 text-center cursor-pointer transition-colors"
        >
          <span class="material-symbols-outlined text-[32px] text-primary" aria-hidden="true">cloud_upload</span>
          <span class="mt-2 text-sm font-semibold text-slate-700">
            {{ selectedFile ? selectedFile.name : 'Chọn tệp .apkg hoặc .colpkg từ máy tính' }}
          </span>
          <input
            type="file"
            accept=".apkg,.colpkg,.zip"
            class="sr-only"
            @change="onFileSelected"
          />
        </label>

        <div v-if="importProgressText" class="rounded-xl bg-indigo-50 px-4 py-3 text-xs font-medium text-primary">
          {{ importProgressText }}
        </div>

        <div class="flex justify-end gap-2">
          <button
            type="button"
            :disabled="isImporting"
            class="rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50 cursor-pointer"
            @click="importOpen = false"
          >
            Đóng
          </button>
          <button
            type="button"
            :disabled="!selectedFile || isImporting"
            class="rounded-xl bg-primary px-5 py-2 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
            @click="startImport"
          >
            {{ isImporting ? 'Đang nhập...' : 'Bắt đầu nhập' }}
          </button>
        </div>
      </div>
    </div>

    <!-- Add Card Modal -->
    <div
      v-if="addCardOpen && addCardTarget"
      class="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 backdrop-blur-xs p-4"
      role="dialog"
      aria-modal="true"
      @click.self="addCardOpen = false"
    >
      <div class="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl border border-slate-100 space-y-4 max-h-[90vh] overflow-y-auto">
        <div class="flex items-start justify-between">
          <div>
            <h2 class="text-lg font-bold text-slate-900">Thêm thẻ mới</h2>
            <p class="text-xs text-slate-500 mt-0.5 truncate max-w-[300px]">Bộ thẻ: {{ addCardTarget.name }}</p>
          </div>
          <button type="button" class="text-slate-400 hover:text-slate-700 cursor-pointer" @click="addCardOpen = false">
            <span class="material-symbols-outlined text-[20px]" aria-hidden="true">close</span>
          </button>
        </div>

        <div v-if="notetypes.length === 0" class="rounded-xl bg-slate-50 p-5 text-center space-y-3">
          <p class="text-sm text-slate-600">
            Bạn chưa có mẫu thẻ (Notetype) nào. Tạo bộ thẻ mẫu hoặc nhập file .apkg để tự động khởi tạo mẫu thẻ.
          </p>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-xl bg-primary px-4 py-2 text-xs font-bold text-white hover:bg-indigo-700 cursor-pointer"
            @click="handleCreateSampleFromCardModal"
          >
            <span class="material-symbols-outlined text-[16px]" aria-hidden="true">auto_awesome</span>
            <span>Khởi tạo mẫu thẻ cơ bản</span>
          </button>
        </div>

        <form v-else class="space-y-4" @submit.prevent="submitNewCard">
          <div>
            <label class="block text-xs font-bold text-slate-600 mb-1">Loại thẻ</label>
            <select
              v-model.number="selectedNotetypeId"
              class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-primary focus:outline-none"
            >
              <option v-for="nt in notetypes" :key="nt.id" :value="nt.id">{{ nt.name }}</option>
            </select>
          </div>

          <div v-for="field in activeNotetypeFields" :key="field.id">
            <label class="block text-xs font-bold text-slate-600 mb-1">{{ field.name }}</label>
            <textarea
              v-model="cardFieldValues[field.name]"
              rows="2"
              class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-primary focus:outline-none"
              :placeholder="`Nhập nội dung ${field.name}...`"
            />
          </div>

          <div>
            <label class="block text-xs font-bold text-slate-600 mb-1">Nhãn (phân cách bằng dấu phẩy)</label>
            <input
              v-model="cardTagsInput"
              type="text"
              placeholder="Ví dụ: web, important"
              class="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-primary focus:outline-none"
            />
          </div>

          <div class="flex justify-end gap-2 pt-2">
            <button
              type="button"
              class="rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
              @click="addCardOpen = false"
            >
              Hủy
            </button>
            <button
              type="submit"
              :disabled="isSavingCard"
              class="rounded-xl bg-primary px-5 py-2 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-60 cursor-pointer"
            >
              {{ isSavingCard ? 'Đang thêm...' : 'Thêm thẻ' }}
            </button>
          </div>
        </form>
      </div>
    </div>

    <DeckOptionsModal
      :show="optionsOpen"
      :deck-id="optionsTarget?.id || 0"
      :deck-name="optionsTarget?.name || ''"
      @close="optionsOpen = false"
      @saved="deckStore.fetchDecks()"
    />

    <StudyModeModal
      :show="studyOpen"
      :deck-id="studyTarget?.id || 0"
      :deck-name="studyTarget?.name || ''"
      @close="studyOpen = false"
    />

    <ConfirmModal
      :open="confirmDeleteOpen"
      title="Xóa bộ thẻ?"
      :message="`Bộ thẻ '${deleteTarget?.name || ''}' và toàn bộ thẻ bên trong sẽ bị xóa vĩnh viễn.`"
      confirm-text="Xóa bộ thẻ"
      :danger="true"
      :loading="isDeletingDeck"
      @cancel="confirmDeleteOpen = false"
      @confirm="confirmDeleteDeck"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import api from '../api/client';
import { useDeckStore } from '../stores/deck';
import { useToastStore } from '../stores/toast';
import type { DeckTree } from '../types';
import DeckTreeItem from '../components/deck/DeckTreeItem.vue';
import DeckOptionsModal from '../components/deck/DeckOptionsModal.vue';
import StudyModeModal from '../components/knowledge/StudyModeModal.vue';
import ConfirmModal from '../components/common/ConfirmModal.vue';

interface NotetypeItem {
  id: number;
  name: string;
  fields: Array<{ id: number; name: string; ord: number }>;
}

const route = useRoute();
const deckStore = useDeckStore();
const toastStore = useToastStore();

const searchQuery = ref('');
const isCreatingSample = ref(false);

// Deck create/edit state
const deckFormOpen = ref(false);
const editingDeck = ref<DeckTree | null>(null);
const parentDeck = ref<DeckTree | null>(null);
const deckForm = reactive({ name: '', description: '' });
const isSavingDeck = ref(false);

// Import state
const importOpen = ref(false);
const selectedFile = ref<File | null>(null);
const isImporting = ref(false);
const importProgressText = ref('');

// Add Card state
const addCardOpen = ref(false);
const addCardTarget = ref<DeckTree | null>(null);
const notetypes = ref<NotetypeItem[]>([]);
const selectedNotetypeId = ref<number>(0);
const cardFieldValues = reactive<Record<string, string>>({});
const cardTagsInput = ref('');
const isSavingCard = ref(false);

// Options, Study, Delete modals
const optionsOpen = ref(false);
const optionsTarget = ref<DeckTree | null>(null);
const studyOpen = ref(false);
const studyTarget = ref<DeckTree | null>(null);
const confirmDeleteOpen = ref(false);
const deleteTarget = ref<DeckTree | null>(null);
const isDeletingDeck = ref(false);

const activeNotetypeFields = computed(() => {
  const nt = notetypes.value.find((item) => item.id === selectedNotetypeId.value);
  return nt ? nt.fields : [];
});

watch(selectedNotetypeId, () => {
  for (const key of Object.keys(cardFieldValues)) {
    delete cardFieldValues[key];
  }
  for (const f of activeNotetypeFields.value) {
    cardFieldValues[f.name] = '';
  }
});

const filteredDecks = computed(() => {
  const q = searchQuery.value.trim().toLowerCase();
  if (!q) return deckStore.decks;

  const filterNodes = (nodes: DeckTree[]): DeckTree[] => {
    const out: DeckTree[] = [];
    for (const node of nodes) {
      const children = node.children ? filterNodes(node.children) : [];
      if (node.name.toLowerCase().includes(q) || children.length > 0) {
        out.push({ ...node, children });
      }
    }
    return out;
  };
  return filterNodes(deckStore.decks);
});

function openCreateModal(parent: DeckTree | null) {
  editingDeck.value = null;
  parentDeck.value = parent;
  deckForm.name = '';
  deckForm.description = '';
  deckFormOpen.value = true;
}

function openEditModal(deck: DeckTree) {
  editingDeck.value = deck;
  parentDeck.value = null;
  const parts = deck.name.split('::');
  deckForm.name = parts[parts.length - 1];
  deckForm.description = deck.description || '';
  deckFormOpen.value = true;
}

async function saveDeckForm() {
  const rawName = deckForm.name.trim();
  if (!rawName) return;
  isSavingDeck.value = true;
  try {
    if (editingDeck.value) {
      const parts = editingDeck.value.name.split('::');
      parts[parts.length - 1] = rawName;
      await api.patch(`/decks/${editingDeck.value.id}`, {
        name: parts.join('::'),
        description: deckForm.description.trim(),
      });
      toastStore.success('Đã cập nhật tên bộ thẻ.');
    } else {
      const fullName = parentDeck.value ? `${parentDeck.value.name}::${rawName}` : rawName;
      await deckStore.createDeck(fullName, deckForm.description.trim());
      toastStore.success('Đã tạo bộ thẻ mới.');
    }
    await deckStore.fetchDecks();
    deckFormOpen.value = false;
  } catch {
    toastStore.error('Không thể lưu bộ thẻ. Vui lòng thử lại.');
  } finally {
    isSavingDeck.value = false;
  }
}

function openImportModal() {
  selectedFile.value = null;
  importProgressText.value = '';
  importOpen.value = true;
}

function onFileSelected(event: Event) {
  const input = event.target as HTMLInputElement;
  selectedFile.value = input.files?.[0] || null;
}

async function startImport() {
  if (!selectedFile.value) return;
  isImporting.value = true;
  importProgressText.value = 'Đang tải tệp lên hệ thống...';
  try {
    const formData = new FormData();
    formData.append('file', selectedFile.value);
    const res = await api.post('/import-export/import/apkg', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
    });
    const jobId = res.data.job_id;
    importProgressText.value = 'Đang giải nén và đồng bộ thẻ...';

    for (let i = 0; i < 60; i++) {
      await new Promise((r) => setTimeout(r, 1000));
      const statusRes = await api.get(`/import-export/import/status/${jobId}`);
      const st = statusRes.data.status;
      if (st === 'completed') {
        await deckStore.fetchDecks();
        importOpen.value = false;
        toastStore.success('Đã nhập bộ thẻ .apkg thành công!');
        return;
      }
      if (st === 'failed') {
        throw new Error(statusRes.data.error || 'Import failed');
      }
    }
    toastStore.info('Quá trình nhập vẫn đang chạy nền, hãy tải lại trang sau ít phút.');
    importOpen.value = false;
  } catch {
    importProgressText.value = '';
    toastStore.error('Nhập file .apkg thất bại. Kiểm tra lại định dạng tệp.');
  } finally {
    isImporting.value = false;
  }
}

async function openAddCardModal(deck: DeckTree) {
  addCardTarget.value = deck;
  cardTagsInput.value = '';
  addCardOpen.value = true;
  try {
    const res = await api.get('/cards/notetypes/list');
    notetypes.value = res.data || [];
    if (notetypes.value.length > 0 && !selectedNotetypeId.value) {
      selectedNotetypeId.value = notetypes.value[0].id;
    }
  } catch {
    toastStore.error('Không thể tải danh sách loại thẻ.');
  }
}

async function submitNewCard() {
  if (!addCardTarget.value || !selectedNotetypeId.value) return;
  const hasContent = Object.values(cardFieldValues).some((v) => v.trim().length > 0);
  if (!hasContent) {
    toastStore.warning('Vui lòng nhập nội dung cho ít nhất một trường.');
    return;
  }
  isSavingCard.value = true;
  try {
    const tags = cardTagsInput.value
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean);
    await api.post('/cards', {
      deck_id: addCardTarget.value.id,
      notetype_id: selectedNotetypeId.value,
      fields: { ...cardFieldValues },
      tags,
    });
    for (const k of Object.keys(cardFieldValues)) cardFieldValues[k] = '';
    cardTagsInput.value = '';
    await deckStore.fetchDecks();
    toastStore.success('Đã thêm thẻ mới vào bộ thẻ!');
    addCardOpen.value = false;
  } catch {
    toastStore.error('Không thể thêm thẻ mới.');
  } finally {
    isSavingCard.value = false;
  }
}

async function handleCreateSample() {
  isCreatingSample.value = true;
  try {
    await deckStore.createSampleDeck();
    toastStore.success('Đã tạo bộ thẻ mẫu gồm 12 thẻ!');
  } catch {
    toastStore.error('Không thể tạo bộ thẻ mẫu.');
  } finally {
    isCreatingSample.value = false;
  }
}

async function handleCreateSampleFromCardModal() {
  await handleCreateSample();
  const res = await api.get('/cards/notetypes/list');
  notetypes.value = res.data || [];
  if (notetypes.value.length > 0) {
    selectedNotetypeId.value = notetypes.value[0].id;
  }
}

function openOptionsModal(deck: DeckTree) {
  optionsTarget.value = deck;
  optionsOpen.value = true;
}

function openStudyModal(deck: DeckTree) {
  studyTarget.value = deck;
  studyOpen.value = true;
}

function requestDeleteDeck(deck: DeckTree) {
  deleteTarget.value = deck;
  confirmDeleteOpen.value = true;
}

async function confirmDeleteDeck() {
  if (!deleteTarget.value) return;
  isDeletingDeck.value = true;
  try {
    await deckStore.deleteDeck(deleteTarget.value.id);
    toastStore.success('Đã xóa bộ thẻ.');
    confirmDeleteOpen.value = false;
  } catch {
    toastStore.error('Xóa bộ thẻ thất bại.');
  } finally {
    isDeletingDeck.value = false;
  }
}

onMounted(async () => {
  await deckStore.fetchDecks();
  if (route.query.action === 'import') openImportModal();
  if (route.query.action === 'create') openCreateModal(null);
});
</script>
