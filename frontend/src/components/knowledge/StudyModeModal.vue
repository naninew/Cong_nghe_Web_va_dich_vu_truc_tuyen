<template>
  <div
    v-if="show"
    class="fixed inset-0 bg-on-surface/40 backdrop-blur-sm z-50 flex items-center justify-center p-4"
    @click.self="close"
  >
    <div class="bg-surface-container-lowest rounded-2xl p-6 max-w-lg w-full border border-outline-variant/30 shadow-2xl flex flex-col gap-5">
      <!-- Header -->
      <div class="flex items-start justify-between gap-3">
        <div class="flex items-center gap-3">
          <span class="material-symbols-outlined text-primary text-2xl">school</span>
          <div>
            <h2 class="font-bold text-base text-on-surface">Chọn Cách Học</h2>
            <p class="text-xs text-on-surface-variant mt-0.5 truncate max-w-[280px]">{{ deckName }}</p>
          </div>
        </div>
        <button @click="close" class="text-outline hover:text-on-surface shrink-0">
          <span class="material-symbols-outlined text-lg">close</span>
        </button>
      </div>

      <!-- Mode options -->
      <div class="flex flex-col gap-3">
        <!-- Classic SRS -->
        <button
          @click="select('srs')"
          class="flex items-start gap-3 p-4 rounded-2xl bg-surface-container-low border-2 border-outline-variant/20 hover:border-primary/50 transition-all text-left"
        >
          <span class="material-symbols-outlined text-2xl text-on-surface-variant mt-0.5">format_list_numbered</span>
          <div class="min-w-0">
            <p class="text-sm font-bold text-on-surface">Học Truyền Thống (SRS)</p>
            <p class="text-xs text-on-surface-variant mt-1 leading-relaxed">
              Học theo đúng thứ tự sẵn có của bộ thẻ: thẻ đang học → thẻ đến hạn ôn → thẻ mới,
              đúng lịch lặp lại ngắt quãng (Anki / FSRS).
            </p>
          </div>
        </button>

        <!-- Knowledge network -->
        <button
          @click="select('knowledge')"
          class="flex items-start gap-3 p-4 rounded-2xl bg-surface-container-low border-2 border-outline-variant/20 hover:border-primary/50 transition-all text-left"
        >
          <span class="material-symbols-outlined text-2xl text-primary mt-0.5">hub</span>
          <div class="min-w-0">
            <p class="text-sm font-bold text-on-surface">Học Theo Mạng Tri Thức</p>
            <p class="text-xs text-on-surface-variant mt-1 leading-relaxed">
              Thẻ mới sẽ được chọn theo mối liên quan ngữ nghĩa: bạn học thẻ nào thì thẻ gần
              giống nhất sẽ tới trước. Thẻ đang học và thẻ đến hạn ôn vẫn giữ nguyên lịch SRS.
            </p>
            <p v-if="!networkReady" class="text-[11px] text-amber-700 mt-1.5 font-semibold">
              Chưa xây dựng mạng tri thức cho bộ thẻ này - hãy vào trang Mạng Tri Thức để dựng trước.
            </p>
          </div>
        </button>
      </div>

      <!-- Image warning -->
      <div
        v-if="pendingMode === 'knowledge' && hasImages"
        class="flex items-start gap-3 p-3.5 rounded-2xl bg-amber-50 border border-amber-300 text-amber-900"
      >
        <span class="material-symbols-outlined text-xl shrink-0">warning</span>
        <div class="text-xs leading-relaxed">
          <p class="font-bold">Bộ thẻ này có thẻ chứa hình ảnh.</p>
          <p class="mt-1">
            Mô hình ngữ nghĩa BGE-M3 chỉ hiểu chữ viết, nên các thẻ mà nghĩa được nằm trong hình
            sẽ không được phân tích đầy đủ. Bạn vẫn có thể dùng tính năng này, nhưng các liên kết
            liên quan có thể kém chính xác hơn.
          </p>
        </div>
      </div>

      <!-- Actions -->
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
          {{ pendingMode === 'knowledge' ? 'Bắt Đầu Học' : 'Bắt Đầu Học' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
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

const eligibility = computed(() => knowledgeStore.eligibility);

// Load the eligibility of the deck when the modal opens.
// `immediate` is required because the parent mounts this component with `show=true`
// (v-if), so the watcher would otherwise never fire on the first open.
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
      networkReady.value = data.embedded_cards > 0;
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
