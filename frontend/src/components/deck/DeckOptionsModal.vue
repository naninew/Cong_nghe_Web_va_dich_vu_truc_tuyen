<template>
  <div
    v-if="show"
    class="fixed inset-0 bg-on-surface/40 backdrop-blur-sm z-50 flex items-center justify-center p-4"
    @click.self="$emit('close')"
  >
    <div class="bg-surface-container-lowest rounded-2xl p-6 max-w-lg w-full border border-outline-variant/30 shadow-2xl flex flex-col gap-5 max-h-[90vh] overflow-y-auto">
      <div class="flex items-start justify-between gap-3 pb-3 border-b border-surface-container-high/40">
        <div class="flex items-center gap-2.5 min-w-0">
          <span class="material-symbols-outlined text-primary text-2xl">tune</span>
          <div class="min-w-0">
            <h2 class="font-bold text-base text-on-surface">Cài đặt mục tiêu & Thuật toán bộ thẻ</h2>
            <p class="text-xs text-on-surface-variant truncate">{{ deckName }}</p>
          </div>
        </div>
        <button @click="$emit('close')" class="text-outline hover:text-on-surface shrink-0">
          <span class="material-symbols-outlined text-lg">close</span>
        </button>
      </div>

      <div v-if="isLoading" class="py-10 text-center text-xs text-outline">
        <span class="material-symbols-outlined animate-spin text-2xl text-primary mb-2">progress_activity</span>
        <p>Đang tải cấu hình bộ thẻ...</p>
      </div>

      <div v-else class="flex flex-col gap-4 text-xs">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div class="flex flex-col gap-1">
            <label class="font-bold text-on-surface-variant">Số thẻ mới mỗi ngày</label>
            <input
              v-model.number="form.new_per_day"
              type="number"
              min="0"
              max="9999"
              class="px-3 py-2 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
            />
            <span class="text-[11px] text-outline">Giới hạn thẻ mới được đưa vào học mỗi ngày</span>
          </div>

          <div class="flex flex-col gap-1">
            <label class="font-bold text-on-surface-variant">Số thẻ ôn tập tối đa mỗi ngày</label>
            <input
              v-model.number="form.reviews_per_day"
              type="number"
              min="0"
              max="99999"
              class="px-3 py-2 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary"
            />
            <span class="text-[11px] text-outline">Số lượt thẻ đến hạn tối đa mỗi ngày</span>
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-surface-container-high/40">
          <div class="flex flex-col gap-1">
            <label class="font-bold text-on-surface-variant">Thuật toán lặp lại</label>
            <select
              v-model="schedulerChoice"
              class="px-3 py-2 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none"
            >
              <option value="fsrs">FSRS-5 (Khuyến nghị)</option>
              <option value="sm2">Anki SM-2 (Cổ điển)</option>
            </select>
          </div>

          <div class="flex flex-col gap-1">
            <label class="font-bold text-on-surface-variant">Tỷ lệ ghi nhớ mục tiêu (FSRS-5)</label>
            <input
              v-model.number="form.desired_retention"
              type="number"
              step="0.01"
              min="0.70"
              max="0.99"
              :disabled="schedulerChoice !== 'fsrs'"
              class="px-3 py-2 rounded-xl bg-surface-container-low border border-outline-variant/30 text-xs text-on-surface outline-none focus:border-primary disabled:opacity-50"
            />
            <span class="text-[11px] text-outline">Mặc định Anki là 0.90 (90%)</span>
          </div>
        </div>

        <!-- Extra study today -->
        <div class="p-3.5 rounded-xl bg-primary-fixed/15 border border-primary/20 flex flex-col gap-2">
          <div class="flex items-center justify-between">
            <span class="font-bold text-on-surface">Học thêm thẻ mới trong hôm nay</span>
            <span class="text-[11px] text-primary font-semibold">Không làm đổi mục tiêu các ngày sau</span>
          </div>
          <div class="flex items-center gap-2">
            <button
              v-for="amt in [5, 10, 20]"
              :key="amt"
              type="button"
              @click="addExtraToday(amt)"
              :disabled="isAddingExtra"
              class="px-3 py-1.5 rounded-lg bg-surface-container-lowest border border-primary/30 text-primary font-bold hover:bg-primary hover:text-on-primary transition-colors disabled:opacity-50"
            >
              +{{ amt }} thẻ mới hôm nay
            </button>
          </div>
          <p v-if="extraMsg" class="text-[11px] font-semibold text-secondary">{{ extraMsg }}</p>
        </div>

        <p v-if="errorMsg" class="text-xs font-semibold text-error">{{ errorMsg }}</p>
      </div>

      <div class="flex justify-end gap-2 pt-3 border-t border-surface-container-high/40">
        <button
          type="button"
          @click="$emit('close')"
          class="px-4 py-2 rounded-xl text-xs font-bold text-outline hover:bg-surface-container"
        >
          Đóng
        </button>
        <button
          type="button"
          @click="saveConfig"
          :disabled="isSaving || isLoading"
          class="px-5 py-2 rounded-xl bg-primary text-on-primary text-xs font-bold hover:bg-primary-container transition-colors disabled:opacity-50"
        >
          {{ isSaving ? 'Đang lưu...' : 'Lưu cài đặt' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch } from 'vue';
import api from '../../api/client';

const props = defineProps<{
  show: boolean;
  deckId: number;
  deckName: string;
}>();

const emit = defineEmits<{
  (e: 'close'): void;
  (e: 'saved'): void;
}>();

const isLoading = ref(false);
const isSaving = ref(false);
const isAddingExtra = ref(false);
const errorMsg = ref('');
const extraMsg = ref('');
const schedulerChoice = ref<'fsrs' | 'sm2'>('fsrs');

const form = reactive({
  new_per_day: 20,
  reviews_per_day: 200,
  desired_retention: 0.9,
});

watch(
  () => props.show,
  async (open) => {
    if (!open) return;
    isLoading.value = true;
    errorMsg.value = '';
    extraMsg.value = '';
    try {
      const res = await api.get(`/decks/${props.deckId}/config`);
      form.new_per_day = res.data.new_per_day ?? 20;
      form.reviews_per_day = res.data.reviews_per_day ?? 200;
      form.desired_retention = res.data.desired_retention ?? 0.9;
      schedulerChoice.value = res.data.fsrs_enabled ? 'fsrs' : 'sm2';
    } catch (err: any) {
      errorMsg.value = err?.response?.data?.detail || 'Không thể tải cấu hình bộ thẻ.';
    } finally {
      isLoading.value = false;
    }
  },
  { immediate: true }
);

async function saveConfig() {
  isSaving.value = true;
  errorMsg.value = '';
  try {
    await api.put(`/decks/${props.deckId}/config`, {
      new_per_day: form.new_per_day,
      reviews_per_day: form.reviews_per_day,
      fsrs_enabled: schedulerChoice.value === 'fsrs',
      desired_retention: form.desired_retention,
    });
    emit('saved');
    emit('close');
  } catch (err: any) {
    errorMsg.value = err?.response?.data?.detail || 'Không thể lưu cấu hình.';
  } finally {
    isSaving.value = false;
  }
}

async function addExtraToday(amount: number) {
  isAddingExtra.value = true;
  extraMsg.value = '';
  errorMsg.value = '';
  try {
    const res = await api.post('/study/custom-increase', {
      deck_id: props.deckId,
      amount,
    });
    extraMsg.value = `Đã cộng thêm ${amount} thẻ mới cho hôm nay (còn ${res.data.remaining_new} thẻ mới có thể học).`;
    emit('saved');
  } catch (err: any) {
    errorMsg.value = err?.response?.data?.detail || 'Không thể tăng hạn mức hôm nay.';
  } finally {
    isAddingExtra.value = false;
  }
}
</script>
