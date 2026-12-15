<template>
  <div class="w-full max-w-7xl mx-auto px-4 sm:px-8 py-6 sm:py-8 space-y-7">
    <!-- Loading Skeleton -->
    <div v-if="isLoading" class="space-y-6 animate-pulse">
      <div class="h-32 rounded-xl bg-slate-200/70" />
      <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div v-for="i in 4" :key="i" class="h-28 rounded-xl bg-slate-200/60" />
      </div>
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <div v-for="i in 3" :key="i" class="h-36 rounded-xl bg-slate-200/60" />
      </div>
    </div>

    <template v-else>
      <!-- Hero Banner: Soft Ambient Gradient + 3 Crisp Action Buttons -->
      <section
        class="relative overflow-hidden rounded-2xl bg-gradient-to-r from-surface-container-lowest via-surface-container-low to-surface-container p-6 sm:p-7 border border-slate-200/80 shadow-xs"
      >
        <div class="absolute -right-12 -top-12 w-64 h-64 rounded-full bg-primary-fixed-dim/20 blur-3xl pointer-events-none" />
        <div class="absolute right-48 -bottom-16 w-56 h-56 rounded-full bg-secondary-fixed/25 blur-2xl pointer-events-none" />

        <div class="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div class="space-y-1.5 max-w-xl">
            <h1 class="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
              Chào ngày mới, {{ fullName }}!
            </h1>
            <p class="text-sm text-slate-600">
              Hôm nay bạn có <strong class="text-primary">{{ totalDueAndLearning }} thẻ ôn tập</strong>
              và <strong class="text-emerald-700">{{ totalNewToday }} thẻ mới</strong>.
            </p>
          </div>

          <div class="flex flex-wrap items-center gap-2.5 shrink-0">
            <router-link
              to="/study"
              class="inline-flex items-center gap-2 rounded-xl bg-primary hover:bg-indigo-700 px-5 py-2.5 text-sm font-bold text-white transition-colors"
            >
              <span class="material-symbols-outlined text-[19px]" aria-hidden="true">play_circle</span>
              <span>Học thẻ ngay ({{ totalPendingToday }})</span>
            </router-link>

            <router-link
              to="/study?filter_mode=lapsed_only"
              class="inline-flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-100/80 hover:bg-amber-200/80 px-4 py-2.5 text-sm font-bold text-amber-950 transition-colors"
            >
              <span class="material-symbols-outlined text-[19px] text-amber-800" aria-hidden="true">replay</span>
              <span>Ôn thẻ yếu ({{ weakCount }})</span>
            </router-link>

            <router-link
              to="/games"
              class="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 px-4 py-2.5 text-sm font-bold text-slate-800 transition-colors"
            >
              <span class="material-symbols-outlined text-[19px] text-primary" aria-hidden="true">sports_esports</span>
              <span>Chơi Quiz</span>
            </router-link>
          </div>
        </div>
      </section>

      <!-- 4 Compact KPI Cards (Concise, Zero Filler Text) -->
      <section class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div class="rounded-2xl border border-slate-200 bg-white p-5 flex flex-col justify-between gap-3">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold uppercase tracking-wider text-slate-500">Mục tiêu hôm nay</span>
            <span class="material-symbols-outlined text-[20px] text-primary" aria-hidden="true">flag</span>
          </div>
          <div class="flex items-baseline gap-1.5">
            <span class="text-3xl font-extrabold text-slate-900">{{ completedToday }}</span>
            <span class="text-sm font-medium text-slate-500">/ {{ dailyTarget }} lượt</span>
          </div>
          <div class="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
            <div
              class="h-full rounded-full bg-primary transition-all duration-500"
              :style="{ width: `${progressPercent}%` }"
            />
          </div>
        </div>

        <div class="rounded-2xl border border-slate-200 bg-white p-5 flex flex-col justify-between gap-3">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold uppercase tracking-wider text-slate-500">Chuỗi ngày học</span>
            <span class="material-symbols-outlined text-[20px] text-amber-600" aria-hidden="true">
              local_fire_department
            </span>
          </div>
          <div class="flex items-baseline gap-1.5">
            <span class="text-3xl font-extrabold text-amber-700">{{ streakDays }}</span>
            <span class="text-sm font-medium text-slate-500">ngày liên tiếp</span>
          </div>
        </div>

        <div class="rounded-2xl border border-slate-200 bg-white p-5 flex flex-col justify-between gap-2">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold uppercase tracking-wider text-slate-500">Tổng số thẻ</span>
            <span class="material-symbols-outlined text-[20px] text-emerald-700" aria-hidden="true">style</span>
          </div>
          <div class="flex items-baseline gap-1.5">
            <span class="text-3xl font-extrabold text-slate-900">{{ totalCards.toLocaleString() }}</span>
            <span class="text-sm font-medium text-slate-500">thẻ</span>
          </div>
          <p class="text-xs font-semibold text-slate-500">
            <span class="text-emerald-700">{{ matureCards.toLocaleString() }} đã thuộc</span>
            ·
            <span class="text-primary">{{ newCards.toLocaleString() }} thẻ mới</span>
          </p>
        </div>

        <div class="rounded-2xl border border-slate-200 bg-white p-5 flex flex-col justify-between gap-3">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold uppercase tracking-wider text-slate-500">Tỷ lệ ghi nhớ</span>
            <span class="material-symbols-outlined text-[20px] text-emerald-700" aria-hidden="true">verified</span>
          </div>
          <div class="flex items-baseline gap-1.5">
            <span class="text-3xl font-extrabold text-emerald-700">
              {{ retentionRate !== null ? `${retentionRate}%` : '—' }}
            </span>
            <span v-if="retentionRate !== null" class="text-sm font-medium text-slate-500">30 ngày</span>
          </div>
        </div>
      </section>

      <!-- Empty Onboarding State (0 decks) -->
      <section
        v-if="flatDecks.length === 0"
        class="rounded-2xl border border-slate-200 bg-white p-8 sm:p-10 text-center"
      >
        <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-100 text-primary">
          <span class="material-symbols-outlined text-[28px]" aria-hidden="true">auto_stories</span>
        </div>
        <h2 class="mt-4 text-lg font-bold text-slate-900">Chưa có bộ thẻ nào</h2>

        <div class="mt-5 flex flex-wrap items-center justify-center gap-3">
          <button
            type="button"
            :disabled="isCreatingSample"
            class="inline-flex items-center gap-2 rounded-xl bg-primary px-5 py-2.5 text-sm font-bold text-white hover:bg-indigo-700 disabled:opacity-60 transition-colors cursor-pointer"
            @click="handleCreateSample"
          >
            <span class="material-symbols-outlined text-[20px]" aria-hidden="true">auto_awesome</span>
            <span>{{ isCreatingSample ? 'Đang tạo bộ thẻ...' : 'Tạo bộ thẻ mẫu (12 thẻ)' }}</span>
          </button>

          <router-link
            to="/library?action=import"
            class="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
          >
            <span class="material-symbols-outlined text-[20px]" aria-hidden="true">upload_file</span>
            <span>Nhập file .apkg</span>
          </router-link>

          <router-link
            to="/library?action=create"
            class="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
          >
            <span class="material-symbols-outlined text-[20px]" aria-hidden="true">add</span>
            <span>Tự tạo bộ thẻ</span>
          </router-link>
        </div>
      </section>

      <!-- Active Decks Grid -->
      <section v-else class="space-y-4">
        <div class="flex items-center justify-between">
          <h2 class="text-lg font-bold text-slate-900">Bộ thẻ của bạn</h2>
          <router-link
            to="/library"
            class="inline-flex items-center gap-1 text-sm font-bold text-primary hover:underline"
          >
            <span>Xem tất cả ({{ deckStore.decks.length }})</span>
            <span class="material-symbols-outlined text-[18px]" aria-hidden="true">arrow_forward</span>
          </router-link>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <article
            v-for="deck in topDecks"
            :key="deck.id"
            class="group flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 hover:border-primary/40 transition-all"
          >
            <div>
              <div class="flex items-start justify-between gap-3">
                <h3 class="text-base font-bold text-slate-900 line-clamp-2">{{ deck.name }}</h3>
                <span
                  v-if="pendingCount(deck) > 0"
                  class="shrink-0 rounded-md bg-indigo-100 px-2.5 py-0.5 text-xs font-bold text-indigo-900"
                >
                  {{ pendingCount(deck) }} cần học
                </span>
              </div>
              <p class="mt-1.5 text-xs text-slate-500">
                {{ deck.total_cards.toLocaleString() }} thẻ
              </p>
            </div>

            <div class="mt-5 flex items-center justify-between gap-2 pt-3 border-t border-slate-100">
              <button
                type="button"
                class="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl bg-primary hover:bg-indigo-700 text-white px-3.5 py-2 text-xs font-bold transition-colors cursor-pointer"
                @click="openStudyModal(deck)"
              >
                <span class="material-symbols-outlined text-[17px]" aria-hidden="true">school</span>
                <span>Học ngay</span>
              </button>

              <router-link
                :to="`/games?deck_id=${deck.id}`"
                class="inline-flex items-center justify-center rounded-xl border border-slate-200 p-2 text-slate-700 hover:bg-slate-50 hover:text-primary transition-colors"
                title="Chơi Quiz"
                aria-label="Chơi Quiz cho bộ thẻ này"
              >
                <span class="material-symbols-outlined text-[18px]" aria-hidden="true">sports_esports</span>
              </router-link>

              <router-link
                :to="`/decks/${deck.id}/network`"
                class="inline-flex items-center justify-center rounded-xl border border-slate-200 p-2 text-slate-700 hover:bg-slate-50 hover:text-primary transition-colors"
                title="Mạng tri thức AI"
                aria-label="Xem Mạng tri thức AI"
              >
                <span class="material-symbols-outlined text-[18px]" aria-hidden="true">hub</span>
              </router-link>
            </div>
          </article>
        </div>
      </section>
    </template>

    <StudyModeModal
      :show="studyModalOpen"
      :deck-id="selectedDeck?.id || 0"
      :deck-name="selectedDeck?.name || ''"
      @close="studyModalOpen = false"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import api from '../api/client';
import { useAuthStore } from '../stores/auth';
import { useDeckStore } from '../stores/deck';
import { useToastStore } from '../stores/toast';
import type { DeckTree, StatsOverview } from '../types';
import StudyModeModal from '../components/knowledge/StudyModeModal.vue';

const authStore = useAuthStore();
const deckStore = useDeckStore();
const toastStore = useToastStore();

const overview = ref<StatsOverview | null>(null);
const isLoading = ref(true);
const isCreatingSample = ref(false);
const studyModalOpen = ref(false);
const selectedDeck = ref<DeckTree | null>(null);

const fullName = computed(() => authStore.user?.display_name || overview.value?.user?.name || 'Học viên');
const completedToday = computed(() => overview.value?.daily_goal?.completed || 0);
const dailyTarget = computed(() => Math.max(1, overview.value?.daily_goal?.target || 50));
const progressPercent = computed(() => Math.min(100, Math.round((completedToday.value / dailyTarget.value) * 100)));
const dueCount = computed(() => overview.value?.due_count || 0);
const weakCount = computed(() => overview.value?.weak_cards_count || 0);
const streakDays = computed(() => overview.value?.user?.streak_days ?? authStore.user?.streak_days ?? 0);
const totalCards = computed(() => overview.value?.total_cards || 0);
const matureCards = computed(() => overview.value?.mature_cards || 0);
const newCards = computed(() => overview.value?.new_cards || 0);
const retentionRate = computed(() => overview.value?.retention_rate ?? null);

const flatDecks = computed(() => {
  const result: DeckTree[] = [];
  const walk = (nodes: DeckTree[]) => {
    for (const node of nodes) {
      result.push(node);
      if (node.children?.length) walk(node.children);
    }
  };
  walk(deckStore.decks);
  return result;
});

const topDecks = computed(() => {
  const score = (d: DeckTree) => {
    const active = (d.counts?.learning || 0) + (d.counts?.due || 0);
    const pending = active + (d.counts?.new || 0);
    // Prioritize decks with active study goals/pending cards first
    if (pending > 0) return 100000 + pending * 10 + active;
    if (d.name.endsWith('N4')) return 5000;
    if (d.name.endsWith('N5')) return 4000;
    if (d.name.endsWith('N2')) return 2000;
    if (d.name.endsWith('N1')) return 1000;
    return 0;
  };
  return [...deckStore.decks].sort((a, b) => score(b) - score(a)).slice(0, 6);
});

const totalDueAndLearning = computed(() => {
  if (deckStore.decks.length === 0) return dueCount.value;
  return deckStore.decks.reduce((acc, d) => acc + (d.counts?.learning || 0) + (d.counts?.due || 0), 0);
});

const totalNewToday = computed(() =>
  deckStore.decks.reduce((acc, d) => acc + (d.counts?.new || 0), 0)
);

const totalPendingToday = computed(() => totalDueAndLearning.value + totalNewToday.value);

function pendingCount(deck: DeckTree): number {
  return (deck.counts?.new || 0) + (deck.counts?.learning || 0) + (deck.counts?.due || 0);
}

function openStudyModal(deck: DeckTree) {
  selectedDeck.value = deck;
  studyModalOpen.value = true;
}

async function loadData() {
  isLoading.value = true;
  try {
    const [statsRes] = await Promise.all([api.get('/stats/overview'), deckStore.fetchDecks()]);
    overview.value = statsRes.data;
  } catch {
    toastStore.error('Không thể tải dữ liệu trang chủ. Vui lòng thử lại.');
  } finally {
    isLoading.value = false;
  }
}

async function handleCreateSample() {
  isCreatingSample.value = true;
  try {
    await deckStore.createSampleDeck();
    const statsRes = await api.get('/stats/overview');
    overview.value = statsRes.data;
    toastStore.success('Đã tạo bộ thẻ mẫu gồm 12 thẻ Web & AI!');
  } catch {
    toastStore.error('Không thể tạo bộ thẻ mẫu lúc này.');
  } finally {
    isCreatingSample.value = false;
  }
}

onMounted(loadData);
</script>
