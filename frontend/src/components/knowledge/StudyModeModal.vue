<template>
  <div
    v-if="show"
    class="fixed inset-0 bg-on-surface/40 backdrop-blur-sm z-50 flex items-center justify-center p-4"
    @click.self="close"
  >
    <div class="bg-surface-container-lowest rounded-2xl p-6 max-w-lg w-full border border-outline-variant/30 shadow-2xl flex flex-col gap-5">
      <div class="flex items-start justify-between gap-3">
        <div class="flex items-center gap-3">
          <span class="material-symbols-outlined text-primary text-2xl">school</span>
          <div>
            <h2 class="font-bold text-base text-on-surface">Chọn phương thức học</h2>
            <p class="text-xs text-on-surface-variant mt-0.5 truncate max-w-[280px]">{{ deckName }}</p>
          </div>
        </div>
        <button @click="close" class="text-outline hover:text-on-surface shrink-0">
          <span class="material-symbols-outlined text-lg">close</span>
        </button>
      </div>

      <div class="flex flex-col gap-3">
        <button
          @click="select('srs')"
          class="flex items-start gap-3 p-4 rounded-2xl border-2 transition-all text-left"
          :class="pendingMode === 'srs' ? 'bg-primary-fixed/20 border-primary' : 'bg-surface-container-low border-outline-variant/20 hover:border-primary/50'"
        >
          <span class="material-symbols-outlined text-2xl text-on-surface-variant mt-0.5">format_list_numbered</span>
          <div class="min-w-0">
            <p class="text-sm font-bold text-on-surface">Học theo lịch ngắt quãng chuẩn Anki</p>
            <p class="text-xs text-on-surface-variant mt-1 leading-relaxed">
              Ưu tiên thẻ đang học, tiếp đến thẻ đến hạn ôn hôm nay và thẻ mới theo đúng hạn mức đã cài đặt của bộ thẻ.
            </p>
          </div>
        </button>

        <button
          @click="select('knowledge')"
          class="flex items-start gap-3 p-4 rounded-2xl border-2 transition-all text-left"
          :class="pendingMode === 'knowledge' ? 'bg-primary-fixed/20 border-primary' : 'bg-surface-container-low border-outline-variant/20 hover:border-primary/50'"
        >
          <span class="material-symbols-outlined text-2xl text-primary mt-0.5">hub</span>
          <div class="min-w-0">
            <p class="text-sm font-bold text-on-surface">Học theo Mạng tri thức</p>
            <p class="text-xs text-on-surface-variant mt-1 leading-relaxed">
              Thẻ mới được sắp xếp theo độ liên quan ngữ nghĩa với những thẻ bạn vừa học; thẻ đang học và đến hạn ôn vẫn giữ đúng lịch lặp lại.
            </p>
            <p v-if="!networkReady" class="text-[11px] text-amber-700 mt-1.5 font-semibold">
              Chưa xây dựng Mạng tri thức cho bộ thẻ này — hãy vào mục Mạng tri thức để khởi tạo trước.
            </p>
          </div>
        </button>
      </div>

      <div
        v-if="pendingMode === 'knowledge' && hasImages"
        class="flex items-start gap-3 p-3.5 rounded-2xl bg-amber-50 border border-amber-300 text-amber-900"
      >
        <span class="material-symbols-outlined text-xl shrink-0">warning</span>
        <div class="text-xs leading-relaxed">
          <p class="font-bold">Bộ thẻ này có chứa hình ảnh.</p>
          <p class="mt-1">
            Mô hình ngữ nghĩa chỉ phân tích phần nội dung chữ, nên các thẻ dùng hình ảnh để minh họa nghĩa sẽ có ít liên kết hơn.
          </p>
        </div>
      </div>

      <div class="flex justify-end gap-2 pt-1 border-t border-surface-container-high/40">
        <button
          @click="close"
          class="px-4 py-2 rounded-xl text-xs font-bold text-outline hover:bg-surface-container transition-colors"
        >
          Hủy
        </button>
        <button
          @click="confirm"
          :disabled="!pendingMode || (pendingMode === 'knowledge' && !networkReady)"
          class="px-5 py-2 rounded-xl bg-primary text-on-primary text-xs font-bold disabled:opacity-50 hover:bg-primary-container transition-colors shadow-sm"
        >
          Bắt đầu học
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { useKnowledgeStore } from '../../stores/knowledge';

const props = withDefaults(
  defineProps<{
    show: boolean;
    deckId: number;
    deckName?: string;
  }>(),
  {
    deckName: '',
  }
);

const emit = defineEmits<{
  (e: 'close'): void;
  (e: 'select', mode: 'srs' | 'knowledge'): void;
}>();

const router = useRouter();
const knowledgeStore = useKnowledgeStore();

const pendingMode = ref<'srs' | 'knowledge' | null>(null);
const hasImages = ref(false);
const networkReady = ref(false);

watch(
  () => props.show,
  async (isOpen) => {
    if (!isOpen) return;
    pendingMode.value = null;
    hasImages.value = false;
    networkReady.value = false;
    const data = await knowledgeStore.fetchEligibility(props.deckId);
    if (data) {
      hasImages.value = data.has_images;
      networkReady.value = data.is_ready;
    }
  },
  { immediate: true }
);

function select(mode: 'srs' | 'knowledge') {
  pendingMode.value = mode;
}

function confirm() {
  if (!pendingMode.value) return;
  emit('select', pendingMode.value);
  router.push(`/study?deck_id=${props.deckId}&mode=${pendingMode.value}`);
  close();
}

function close() {
  pendingMode.value = null;
  emit('close');
}
</script>
