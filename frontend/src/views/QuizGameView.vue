<template>
  <div class="w-full max-w-7xl mx-auto px-4 sm:px-8 py-6 sm:py-8">
    <!-- Lobby Setup -->
    <div v-if="!gameStore.sessionId" class="space-y-6">
      <div>
        <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Trò chơi Quiz</h1>
      </div>

      <div class="rounded-2xl border border-slate-200 bg-white p-6 space-y-6">
        <!-- 1. Select Deck -->
        <div class="space-y-1.5">
          <label class="flex items-center gap-1.5 text-xs font-bold text-slate-700">
            <span class="material-symbols-outlined text-[17px] text-primary" aria-hidden="true">folder</span>
            <span>Chọn bộ thẻ</span>
          </label>
          <AppSelect
            v-model="selectedDeckId"
            :options="deckSelectOptions"
            aria-label="Chọn bộ thẻ"
          />
        </div>

        <!-- 2. Game Modes (2 columns x 2 rows) -->
        <div class="space-y-2">
          <label class="flex items-center gap-1.5 text-xs font-bold text-slate-700">
            <span class="material-symbols-outlined text-[17px] text-primary" aria-hidden="true">tune</span>
            <span>Chế độ chơi</span>
          </label>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <button
              v-for="m in gameModes"
              :key="m.value"
              type="button"
              class="rounded-xl border-2 p-3.5 text-left transition-all cursor-pointer flex flex-col gap-1"
              :class="
                selectedMode === m.value
                  ? 'border-primary bg-indigo-50/60'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              "
              @click="selectedMode = m.value"
            >
              <div class="flex items-center gap-2">
                <span
                  class="material-symbols-outlined text-[18px]"
                  :class="selectedMode === m.value ? 'text-primary' : 'text-slate-400'"
                  aria-hidden="true"
                >
                  {{ m.icon }}
                </span>
                <span class="font-bold text-sm text-slate-900">{{ m.label }}</span>
              </div>
              <span class="text-xs text-slate-500 leading-snug">{{ m.desc }}</span>
            </button>
          </div>
        </div>

        <!-- 3. Question Direction -->
        <div class="space-y-2">
          <label class="flex items-center gap-1.5 text-xs font-bold text-slate-700">
            <span class="material-symbols-outlined text-[17px] text-primary" aria-hidden="true">swap_horiz</span>
            <span>Chiều hỏi & đáp</span>
          </label>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <button
              v-for="d in directions"
              :key="d.value"
              type="button"
              class="rounded-xl border-2 p-3.5 text-center transition-all cursor-pointer flex flex-col items-center gap-1"
              :class="
                selectedDirection === d.value
                  ? 'border-primary bg-indigo-50/60'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              "
              @click="selectedDirection = d.value"
            >
              <span
                class="material-symbols-outlined text-[20px]"
                :class="selectedDirection === d.value ? 'text-primary' : 'text-slate-400'"
                aria-hidden="true"
              >
                {{ d.icon }}
              </span>
              <span class="font-bold text-sm text-slate-900">{{ d.label }}</span>
            </button>
          </div>
        </div>

        <!-- Custom Field Mapping -->
        <div
          v-if="selectedDirection === 'custom'"
          class="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2.5 text-xs"
        >
          <div v-if="isLoadingFields" class="text-slate-500 font-medium">
            Đang tải danh sách trường của bộ thẻ...
          </div>
          <div v-else class="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div class="space-y-1">
              <label class="block font-bold text-slate-700">Trường câu hỏi *</label>
              <select
                v-model="customQuestionField"
                class="w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-primary focus:outline-none"
              >
                <option value="" disabled>-- Chọn trường câu hỏi --</option>
                <option
                  v-for="f in availableFields"
                  :key="'q-' + f"
                  :value="f"
                  :disabled="f === customAnswerField || (customHintField !== '' && f === customHintField)"
                >
                  {{ f }}
                </option>
              </select>
            </div>
            <div class="space-y-1">
              <label class="block font-bold text-slate-700">Trường đáp án *</label>
              <select
                v-model="customAnswerField"
                class="w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-primary focus:outline-none"
              >
                <option value="" disabled>-- Chọn trường đáp án --</option>
                <option
                  v-for="f in availableFields"
                  :key="'a-' + f"
                  :value="f"
                  :disabled="f === customQuestionField || (customHintField !== '' && f === customHintField)"
                >
                  {{ f }}
                </option>
              </select>
            </div>
            <div class="space-y-1">
              <label class="block font-bold text-slate-700">Trường gợi ý (tùy chọn)</label>
              <select
                v-model="customHintField"
                class="w-full rounded-xl border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-primary focus:outline-none"
              >
                <option value="">-- Không dùng gợi ý --</option>
                <option
                  v-for="f in availableFields"
                  :key="'h-' + f"
                  :value="f"
                  :disabled="f === customQuestionField || f === customAnswerField"
                >
                  {{ f }}
                </option>
              </select>
            </div>
          </div>
          <p v-if="customFieldError" class="text-xs font-semibold text-red-600">
            {{ customFieldError }}
          </p>
        </div>

        <!-- 4. Question Count & Concise Options -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6 pt-4 border-t border-slate-100">
          <div class="space-y-2">
            <label class="block text-xs font-bold text-slate-700">Số lượng câu hỏi</label>
            <div class="grid grid-cols-4 gap-2">
              <button
                v-for="cnt in [5, 10, 20, 50]"
                :key="cnt"
                type="button"
                class="rounded-xl border py-2 text-xs font-bold transition-colors cursor-pointer"
                :class="
                  questionCount === cnt
                    ? 'border-primary bg-primary text-white'
                    : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
                "
                @click="questionCount = cnt"
              >
                {{ cnt }}
              </button>
            </div>
          </div>

          <div class="flex flex-col justify-center gap-3">
            <label class="flex items-start gap-2.5 cursor-pointer">
              <input v-model="srsSync" type="checkbox" class="mt-0.5 h-4 w-4 accent-primary rounded shrink-0" />
              <span class="flex flex-col">
                <span class="text-xs font-semibold text-slate-800">Đồng bộ kết quả vào lịch ôn tập</span>
                <span class="text-[11px] text-slate-500">Đúng giãn ngày ôn, sai nhắc lại sớm (tắt nếu chỉ chơi thử).</span>
              </span>
            </label>
            <label class="flex items-start gap-2.5 cursor-pointer">
              <input v-model="smartDistractors" type="checkbox" class="mt-0.5 h-4 w-4 accent-primary rounded shrink-0" />
              <span class="flex flex-col">
                <span class="text-xs font-semibold text-slate-800">Đáp án nhiễu thông minh bằng AI</span>
                <span class="text-[11px] text-slate-500">AI chọn 3 đáp án dễ nhầm gần nghĩa thay vì lấy ngẫu nhiên.</span>
              </span>
            </label>
          </div>
        </div>

        <button
          type="button"
          :disabled="gameStore.isLoading || (selectedDirection === 'custom' && !!customFieldError)"
          class="w-full rounded-xl bg-primary hover:bg-indigo-700 py-3.5 text-sm font-bold text-white disabled:opacity-60 transition-colors cursor-pointer flex items-center justify-center gap-2"
          @click="launchGame"
        >
          <span class="material-symbols-outlined text-[20px]" aria-hidden="true">play_arrow</span>
          <span>{{ gameStore.isLoading ? 'Đang khởi tạo...' : 'Bắt đầu thử thách' }}</span>
        </button>
      </div>
    </div>

    <!-- Active Quiz Gameplay -->
    <div v-else class="w-full max-w-3xl mx-auto space-y-5">
      <header class="flex items-center justify-between gap-4">
        <div class="flex items-center gap-2">
          <button
            type="button"
            class="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-bold text-slate-600 hover:bg-slate-50 cursor-pointer flex items-center gap-1"
            @click="exitModalOpen = true"
          >
            <span class="material-symbols-outlined text-[16px]" aria-hidden="true">close</span>
            <span>Thoát</span>
          </button>
          <span class="text-xs font-semibold text-slate-500">
            Câu {{ gameStore.currentIndex + 1 }} / {{ gameStore.questions.length }}
          </span>
        </div>

        <div class="flex items-center gap-2">
          <div
            v-if="gameStore.activeMode === 'survival'"
            class="flex items-center gap-0.5 rounded-xl bg-rose-50 px-2.5 py-1 text-rose-600"
          >
            <span v-for="i in 3" :key="i" class="material-symbols-outlined text-[16px]" aria-hidden="true">
              {{ i <= survivalLives ? 'favorite' : 'heart_broken' }}
            </span>
          </div>

          <span
            v-if="gameStore.aiDistractorsUsed"
            class="hidden sm:inline-flex items-center gap-1 rounded-xl bg-indigo-50 px-2.5 py-1 text-[11px] font-bold text-primary"
          >
            <span class="material-symbols-outlined text-[14px]" aria-hidden="true">auto_awesome</span>
            <span>AI Distractors</span>
          </span>

          <span
            v-if="gameStore.combo > 1"
            class="rounded-xl bg-amber-50 px-2.5 py-1 text-xs font-bold text-amber-800"
          >
            Combo {{ gameStore.combo }}×
          </span>

          <span class="rounded-xl bg-slate-100 px-3 py-1 text-xs font-bold text-slate-800">
            {{ gameStore.score }} điểm
          </span>
        </div>
      </header>

      <!-- Session Progress -->
      <div class="h-2 w-full rounded-full bg-slate-200 overflow-hidden">
        <div
          class="h-full rounded-full bg-primary transition-all duration-300"
          :style="{ width: `${((gameStore.currentIndex + 1) / (gameStore.questions.length || 1)) * 100}%` }"
        />
      </div>

      <!-- Speed Blitz 10s Countdown -->
      <div v-if="gameStore.activeMode === 'speed_blitz' && !gameStore.isAnswered" class="space-y-1">
        <div class="flex items-center justify-between text-xs font-bold">
          <span class="text-slate-500">Thời gian còn lại</span>
          <span :class="timerSecondsRemaining <= 3 ? 'text-rose-600' : 'text-primary'">
            {{ timerSecondsRemaining }}s
          </span>
        </div>
        <div class="h-1.5 w-full rounded-full bg-slate-200 overflow-hidden">
          <div
            class="h-full rounded-full transition-all duration-1000 ease-linear"
            :class="timerSecondsRemaining <= 3 ? 'bg-rose-600' : timerSecondsRemaining <= 6 ? 'bg-amber-500' : 'bg-primary'"
            :style="{ width: `${(timerSecondsRemaining / 10) * 100}%` }"
          />
        </div>
      </div>

      <!-- Question Card -->
      <div v-if="gameStore.currentQuestion" class="space-y-4">
        <div class="rounded-2xl border border-slate-200 bg-white p-6 sm:p-8 text-center space-y-3">
          <h2 class="text-xl sm:text-3xl font-extrabold text-slate-900 tracking-tight leading-snug">
            {{ gameStore.currentQuestion.prompt }}
          </h2>

          <img
            v-if="gameStore.currentQuestion.image_url"
            :src="gameStore.currentQuestion.image_url"
            alt="Hình minh họa câu hỏi"
            class="mx-auto max-h-48 rounded-xl object-contain border border-slate-100"
          />

          <div v-if="gameStore.currentQuestion.context_hint" class="flex flex-col items-center gap-2 pt-1">
            <button
              type="button"
              class="inline-flex items-center gap-1 rounded-xl bg-slate-100 hover:bg-slate-200/70 px-3 py-1 text-xs font-semibold text-primary cursor-pointer"
              @click="showGameHint = !showGameHint"
            >
              <span class="material-symbols-outlined text-[15px]" aria-hidden="true">lightbulb</span>
              <span>{{ showGameHint ? 'Ẩn gợi ý' : 'Xem gợi ý' }}</span>
            </button>
            <p
              v-if="showGameHint"
              class="rounded-xl bg-indigo-50 px-3.5 py-2 text-xs font-medium text-slate-700 max-w-lg whitespace-pre-line"
            >
              {{ gameStore.currentQuestion.context_hint }}
            </p>
          </div>
        </div>

        <!-- 4 Options Grid (supports option images too) -->
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <button
            v-for="opt in gameStore.currentQuestion.options"
            :key="opt.key"
            type="button"
            :disabled="gameStore.isAnswered || gameStore.isSubmittingChoice"
            class="rounded-xl border-2 p-4 text-left transition-all cursor-pointer disabled:cursor-default flex flex-col gap-2"
            :class="getOptionClass(opt.key)"
            @click="chooseOption(opt.key)"
          >
            <div class="flex items-start gap-3">
              <span
                class="flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-xs font-extrabold"
                :class="getKeyBadgeClass(opt.key)"
              >
                {{ opt.key }}
              </span>
              <span class="font-bold text-sm sm:text-base leading-snug">
                {{ opt.label }}
              </span>
            </div>
            <img
              v-if="opt.image_url"
              :src="opt.image_url"
              :alt="`Hình minh họa phương án ${opt.key}`"
              class="max-h-32 w-auto rounded-xl object-contain border border-slate-100"
              loading="lazy"
            />
          </button>
        </div>

        <!-- Answer Feedback -->
        <div
          v-if="gameStore.isAnswered && gameStore.lastAnswerResult"
          class="rounded-2xl border p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
          :class="
            gameStore.lastAnswerResult.is_correct
              ? 'border-emerald-200 bg-emerald-50 text-emerald-950'
              : 'border-rose-200 bg-rose-50 text-rose-950'
          "
        >
          <div class="space-y-0.5">
            <p class="text-sm font-bold">
              {{ gameStore.lastAnswerResult.is_correct ? 'Chính xác!' : 'Chưa đúng rồi' }}
            </p>
            <p v-if="gameStore.lastAnswerResult.explanation" class="text-xs opacity-90">
              {{ gameStore.lastAnswerResult.explanation }}
            </p>
          </div>

          <button
            type="button"
            class="shrink-0 rounded-xl bg-slate-900 px-5 py-2.5 text-xs font-bold text-white hover:bg-slate-800 cursor-pointer"
            @click="handleNext"
          >
            {{
              gameStore.isLastQuestion || (gameStore.activeMode === 'survival' && survivalLives <= 0)
                ? 'Xem kết quả'
                : 'Câu tiếp theo →'
            }}
          </button>
        </div>
      </div>
    </div>

    <ConfirmModal
      :open="exitModalOpen"
      title="Thoát phiên Quiz?"
      message="Tiến trình của lượt chơi hiện tại sẽ không được lưu."
      confirm-text="Thoát ngay"
      :danger="true"
      @cancel="exitModalOpen = false"
      @confirm="confirmExit"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useAuthStore } from '../stores/auth';
import { useDeckStore } from '../stores/deck';
import { useGameStore } from '../stores/game';
import { useToastStore } from '../stores/toast';
import type { DeckTree } from '../types';
import AppSelect from '../components/common/AppSelect.vue';
import ConfirmModal from '../components/common/ConfirmModal.vue';
import { buildDeckSelectOptions } from '../utils/deckOptions';

const route = useRoute();
const router = useRouter();
const gameStore = useGameStore();
const deckStore = useDeckStore();
const authStore = useAuthStore();
const toastStore = useToastStore();

const selectedDeckId = ref<number | null>(null);
const selectedMode = ref<string>('classic');
const selectedDirection = ref<string>('front_to_back');
const questionCount = ref<number>(10);
const srsSync = ref<boolean>(true);
const smartDistractors = ref<boolean>(true);

const availableFields = ref<string[]>([]);
const isLoadingFields = ref<boolean>(false);
const customQuestionField = ref<string>('');
const customAnswerField = ref<string>('');
const customHintField = ref<string>('');
const showGameHint = ref<boolean>(false);

const survivalLives = ref<number>(3);
const timerSecondsRemaining = ref<number>(10);
let timerInterval: ReturnType<typeof setInterval> | null = null;
let questionStartTime = Date.now();
const selectedChoice = ref<string | null>(null);
const exitModalOpen = ref(false);

const gameModes = [
  { value: 'classic', label: 'Cổ điển', icon: 'bolt', desc: '4 lựa chọn tiêu chuẩn' },
  { value: 'speed_blitz', label: 'Tốc độ 10 giây', icon: 'timer', desc: 'Giới hạn 10 giây mỗi câu' },
  { value: 'survival', label: 'Sinh tồn 3 mạng', icon: 'favorite', desc: 'Tối đa 3 lượt trả lời sai' },
  { value: 'lapsed_only', label: 'Luyện thẻ yếu', icon: 'replay', desc: 'Ôn các thẻ hay quên' },
];

const directions = [
  { value: 'front_to_back', label: 'Mặt trước → Mặt sau', icon: 'arrow_forward' },
  { value: 'back_to_front', label: 'Mặt sau → Mặt trước', icon: 'arrow_back' },
  { value: 'custom', label: 'Tùy chọn trường', icon: 'tune' },
];

const customFieldError = computed(() => {
  if (selectedDirection.value !== 'custom' || isLoadingFields.value) return null;
  if (availableFields.value.length < 2) {
    return 'Bộ thẻ cần ít nhất 2 trường dữ liệu khác nhau.';
  }
  if (!customQuestionField.value || !customAnswerField.value) {
    return 'Vui lòng chọn Trường câu hỏi và Trường đáp án.';
  }
  const chosen = [customQuestionField.value, customAnswerField.value, customHintField.value].filter(Boolean);
  if (new Set(chosen).size !== chosen.length) {
    return 'Các trường Câu hỏi, Đáp án và Gợi ý không được trùng nhau.';
  }
  return null;
});

async function loadDeckFields(deckId: number | null) {
  isLoadingFields.value = true;
  try {
    const fields = await gameStore.fetchDeckFields(deckId);
    availableFields.value = fields;
    if (!fields.includes(customQuestionField.value)) {
      customQuestionField.value = fields[0] || '';
    }
    if (!fields.includes(customAnswerField.value) || customAnswerField.value === customQuestionField.value) {
      customAnswerField.value = fields.find((f) => f !== customQuestionField.value) || '';
    }
    if (
      customHintField.value &&
      (!fields.includes(customHintField.value) ||
        customHintField.value === customQuestionField.value ||
        customHintField.value === customAnswerField.value)
    ) {
      customHintField.value = '';
    }
  } catch {
    availableFields.value = [];
  } finally {
    isLoadingFields.value = false;
  }
}

watch(selectedDeckId, (newDeckId) => {
  loadDeckFields(newDeckId);
});

const deckSelectOptions = computed(() =>
  buildDeckSelectOptions(deckStore.decks, { label: 'Tất cả bộ thẻ trong thư viện' })
);

const flatDecksList = computed(() => {
  const result: Array<{ id: number; fullName: string; total_cards: number }> = [];
  function traverse(nodes: DeckTree[], prefix = '') {
    for (const n of nodes) {
      const full = prefix ? `${prefix}::${n.name}` : n.name;
      result.push({ id: n.id, fullName: full, total_cards: n.total_cards });
      if (n.children && n.children.length > 0) {
        traverse(n.children, full);
      }
    }
  }
  traverse(deckStore.decks);
  return result;
});

async function launchGame() {
  if (selectedDirection.value === 'custom' && customFieldError.value) {
    toastStore.warning(customFieldError.value);
    return;
  }
  survivalLives.value = 3;
  showGameHint.value = false;
  selectedChoice.value = null;
  try {
    await gameStore.startGame(
      selectedDeckId.value,
      questionCount.value,
      srsSync.value,
      selectedMode.value,
      selectedDirection.value,
      selectedDirection.value === 'custom' ? customQuestionField.value || null : null,
      selectedDirection.value === 'custom' ? customAnswerField.value || null : null,
      selectedDirection.value === 'custom' ? customHintField.value || null : null,
      smartDistractors.value
    );
    startQuestionTimer();
  } catch (err: any) {
    toastStore.error(err?.response?.data?.detail || 'Không thể bắt đầu Quiz. Bộ thẻ cần tối thiểu 4 thẻ.');
  }
}

function startQuestionTimer() {
  if (timerInterval) clearInterval(timerInterval);
  questionStartTime = Date.now();
  timerSecondsRemaining.value = 10;

  if (gameStore.activeMode === 'speed_blitz') {
    timerInterval = setInterval(() => {
      if (timerSecondsRemaining.value > 1) {
        timerSecondsRemaining.value -= 1;
      } else {
        if (timerInterval) clearInterval(timerInterval);
        if (!gameStore.isAnswered && !gameStore.isSubmittingChoice) {
          chooseOption('X');
        }
      }
    }, 1000);
  }
}

function getOptionClass(key: string) {
  if (gameStore.isSubmittingChoice && !gameStore.isAnswered) {
    return key === selectedChoice.value
      ? 'border-primary bg-indigo-50'
      : 'border-slate-200 bg-white opacity-75';
  }
  if (!gameStore.isAnswered || !gameStore.lastAnswerResult) {
    return 'border-slate-200 bg-white hover:border-primary hover:bg-indigo-50/40 text-slate-800';
  }
  const res = gameStore.lastAnswerResult;
  if (key === res.correct_key) {
    return 'border-emerald-500 bg-emerald-50 text-emerald-950';
  }
  if (key === selectedChoice.value && !res.is_correct) {
    return 'border-rose-500 bg-rose-50 text-rose-950';
  }
  return 'border-slate-200 bg-slate-50 text-slate-400 opacity-75';
}

function getKeyBadgeClass(key: string) {
  if (gameStore.isSubmittingChoice && !gameStore.isAnswered) {
    return key === selectedChoice.value ? 'bg-primary text-white' : 'bg-slate-100 text-slate-700';
  }
  if (!gameStore.isAnswered || !gameStore.lastAnswerResult) {
    return 'bg-slate-100 text-slate-700';
  }
  const res = gameStore.lastAnswerResult;
  if (key === res.correct_key) return 'bg-emerald-600 text-white';
  if (key === selectedChoice.value && !res.is_correct) return 'bg-rose-600 text-white';
  return 'bg-slate-200 text-slate-500';
}

async function chooseOption(key: string) {
  if (gameStore.isAnswered || gameStore.isSubmittingChoice) return;
  if (timerInterval) clearInterval(timerInterval);
  selectedChoice.value = key;
  const timeTaken = Date.now() - questionStartTime;
  try {
    const res = await gameStore.submitAnswer(key, timeTaken);
    if (res) {
      await authStore.fetchProfile();
      if (!res.is_correct && gameStore.activeMode === 'survival') {
        survivalLives.value -= 1;
      }
    }
  } catch {
    toastStore.error('Không thể gửi câu trả lời.');
  }
}

async function handleNext() {
  selectedChoice.value = null;
  showGameHint.value = false;
  const isSurvivalDead = gameStore.activeMode === 'survival' && survivalLives.value <= 0;

  if (gameStore.isLastQuestion || isSurvivalDead) {
    const finished = await gameStore.finishGame();
    router.push({
      path: '/games/result',
      query: finished?.session_id ? { session_id: finished.session_id } : undefined,
    });
  } else {
    await gameStore.nextQuestion();
    startQuestionTimer();
  }
}

function confirmExit() {
  exitModalOpen.value = false;
  if (timerInterval) clearInterval(timerInterval);
  gameStore.resetGame();
}

function handleKeydown(e: KeyboardEvent) {
  if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
  if (!gameStore.sessionId) return;

  const keyUpper = e.key.toUpperCase();
  if (['1', '2', '3', '4', 'A', 'B', 'C', 'D'].includes(keyUpper)) {
    const keyMap: Record<string, string> = { '1': 'A', '2': 'B', '3': 'C', '4': 'D' };
    const optionKey = keyMap[keyUpper] || keyUpper;
    if (!gameStore.isAnswered && !gameStore.isSubmittingChoice) {
      chooseOption(optionKey);
    }
  } else if (e.code === 'Space' || e.code === 'Enter') {
    if (gameStore.isAnswered) {
      e.preventDefault();
      handleNext();
    }
  }
}

onMounted(async () => {
  await deckStore.fetchDecks();
  if (route.query.deck_id) {
    selectedDeckId.value = Number(route.query.deck_id);
  }
  if (route.query.mode) {
    selectedMode.value = String(route.query.mode);
  }
  await loadDeckFields(selectedDeckId.value);
  window.addEventListener('keydown', handleKeydown);
});

onUnmounted(() => {
  if (timerInterval) clearInterval(timerInterval);
  window.removeEventListener('keydown', handleKeydown);
});
</script>
