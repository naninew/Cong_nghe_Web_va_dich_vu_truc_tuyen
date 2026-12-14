<template>
  <div class="w-full max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 py-5 sm:py-8 space-y-4 sm:space-y-5">
    <!-- Top Bar with Deck Switcher -->
    <div class="flex flex-col md:flex-row md:items-center md:justify-between gap-3 sm:gap-4">
      <div class="flex items-center gap-3">
        <button
          v-if="activeDeckId && !isParentFolderDeck"
          type="button"
          class="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 px-3 py-2 text-xs font-bold text-slate-700 cursor-pointer shrink-0"
          @click="backToNetworkHub"
        >
          <span class="material-symbols-outlined text-[16px]" aria-hidden="true">arrow_back</span>
          <span>Danh sách</span>
        </button>
        <h1 class="text-xl sm:text-2xl font-extrabold tracking-tight text-slate-900">Mạng tri thức AI</h1>
      </div>

      <div class="flex flex-wrap items-center gap-2 sm:gap-2.5 w-full md:w-auto">
        <div class="w-full sm:w-72">
          <AppSelect
            v-model="activeDeckId"
            :options="deckSelectOptions"
            placeholder="Chọn bộ thẻ để xem hoặc tạo..."
            aria-label="Chọn bộ thẻ"
            @change="onDeckChange"
          />
        </div>

        <button
          v-if="activeDeckId && !isParentFolderDeck"
          type="button"
          :disabled="knowledgeStore.isBuilding"
          class="flex-1 sm:flex-initial inline-flex items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 px-3.5 py-2 text-xs sm:text-sm font-semibold text-slate-700 disabled:opacity-60 cursor-pointer"
          @click="handleBuild"
        >
          <span class="material-symbols-outlined text-[18px] text-primary" aria-hidden="true">hub</span>
          <span>{{ knowledgeStore.isBuilding ? 'Đang phân tích AI...' : hasGraph ? 'Cập nhật mạng' : 'Tạo mạng AI' }}</span>
        </button>

        <router-link
          v-if="activeDeckId && hasGraph"
          :to="`/study?deck_id=${activeDeckId}&mode=knowledge&filter_mode=new_only`"
          class="flex-1 sm:flex-initial inline-flex items-center justify-center gap-1.5 rounded-xl bg-primary hover:bg-indigo-700 px-4 py-2 text-xs sm:text-sm font-bold text-white shadow-xs"
        >
          <span class="material-symbols-outlined text-[18px]" aria-hidden="true">play_arrow</span>
          <span>Học theo mạng AI</span>
        </router-link>
      </div>
    </div>

    <!-- Empty No-Decks State -->
    <div
      v-if="flatDecks.length === 0"
      class="rounded-2xl border border-slate-200/80 bg-white p-10 text-center"
    >
      <p class="text-base font-bold text-slate-900">Bạn chưa có bộ thẻ nào</p>
      <p class="mt-1 text-sm text-slate-500">Hãy tạo hoặc nhập bộ thẻ trước khi xây dựng Mạng tri thức AI.</p>
      <router-link
        to="/library"
        class="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-primary px-5 py-2.5 text-sm font-bold text-white"
      >
        Đi tới Bộ thẻ
      </router-link>
    </div>

    <!-- Built Networks Hub (/knowledge without selected deck) -->
    <div v-else-if="!activeDeckId" class="space-y-4">
      <div class="flex flex-wrap items-center justify-between gap-2">
        <h2 class="text-base font-bold text-slate-800">
          Mạng AI đã tạo ({{ builtNetworks.length }})
        </h2>
      </div>

      <div v-if="isLoadingBuiltList" class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <div
          v-for="n in 6"
          :key="n"
          class="h-36 rounded-2xl border border-slate-200/80 bg-white p-5 animate-pulse"
        />
      </div>

      <div
        v-else-if="builtNetworks.length === 0"
        class="rounded-2xl border border-slate-200/80 bg-white p-10 text-center space-y-3"
      >
        <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-50 text-primary">
          <span class="material-symbols-outlined text-[26px]" aria-hidden="true">hub</span>
        </div>
        <p class="text-base font-bold text-slate-900">Chưa có Mạng tri thức AI nào được tạo</p>
        <p class="text-sm text-slate-500">Chọn một bộ thẻ ở góc trên phải để khởi tạo mạng AI đầu tiên.</p>
      </div>

      <div v-else class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <div
          v-for="net in builtNetworks"
          :key="net.deck_id"
          class="group rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs hover:border-indigo-300 hover:shadow-sm transition-all flex flex-col justify-between gap-4"
        >
          <div class="space-y-2">
            <div class="flex items-start justify-between gap-2">
              <div class="min-w-0">
                <p v-if="formatNetworkName(net.name).parent" class="text-[11px] font-semibold text-slate-400 truncate">
                  {{ formatNetworkName(net.name).parent }}
                </p>
                <h3 class="text-base font-extrabold text-slate-900 truncate">
                  {{ formatNetworkName(net.name).title }}
                </h3>
              </div>
              <span
                class="shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-bold"
                :class="net.edge_count > 0 ? 'bg-indigo-50 text-primary' : 'bg-slate-100 text-slate-500'"
              >
                {{ net.edge_count > 0 ? `${net.edge_count.toLocaleString('vi-VN')} liên kết` : 'Chưa liên kết' }}
              </span>
            </div>

            <div class="flex items-center gap-3 text-xs font-medium text-slate-500">
              <span>{{ net.card_count.toLocaleString('vi-VN') }} thẻ</span>
            </div>
          </div>

          <div class="flex items-center gap-2">
            <button
              type="button"
              class="flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl bg-primary hover:bg-indigo-700 px-3.5 py-2 text-xs font-bold text-white cursor-pointer"
              @click="openDeckNetwork(net.deck_id)"
            >
              <span class="material-symbols-outlined text-[16px]" aria-hidden="true">hub</span>
              <span>Xem đồ thị</span>
            </button>
            <router-link
              v-if="net.edge_count > 0"
              :to="`/study?deck_id=${net.deck_id}&mode=knowledge&filter_mode=new_only`"
              class="inline-flex items-center justify-center gap-1 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 px-3 py-2 text-xs font-bold text-slate-700"
            >
              <span class="material-symbols-outlined text-[16px] text-primary" aria-hidden="true">play_arrow</span>
              <span>Học ngay</span>
            </router-link>
          </div>
        </div>
      </div>
    </div>

    <!-- Parent Folder Selected: Prompt Picking a Specific Subdeck -->
    <div
      v-else-if="isParentFolderDeck"
      class="rounded-2xl border border-slate-200/80 bg-white p-6 sm:p-8 space-y-5"
    >
      <div class="space-y-1">
        <h2 class="text-lg font-extrabold text-slate-900">
          Chọn chuyên mục con trong {{ activeDeckNode?.name }}
        </h2>
        <p class="text-sm text-slate-500">
          Thư mục cha gộp chung nhiều loại thẻ khác nhau nên không dựng chung một Mạng AI. Hãy chọn từng bộ thẻ con bên dưới:
        </p>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        <button
          v-for="sub in activeLeafSubdecks"
          :key="sub.id"
          type="button"
          class="flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 hover:border-indigo-300 hover:bg-indigo-50/50 p-4 text-left transition-colors cursor-pointer"
          @click="openDeckNetwork(sub.id)"
        >
          <div class="min-w-0">
            <p v-if="formatNetworkName(sub.name).parent" class="text-[11px] font-semibold text-slate-400 truncate">
              {{ formatNetworkName(sub.name).parent }}
            </p>
            <p class="text-sm font-extrabold text-slate-900 truncate">{{ formatNetworkName(sub.name).title }}</p>
            <p class="text-xs text-slate-500 mt-0.5">{{ sub.total_cards.toLocaleString('vi-VN') }} thẻ</p>
          </div>
          <span
            class="shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-bold"
            :class="builtDeckIds.has(sub.id) ? 'bg-indigo-100 text-primary' : 'bg-slate-200/80 text-slate-600'"
          >
            {{ builtDeckIds.has(sub.id) ? 'Đã có mạng' : 'Chưa tạo' }}
          </span>
        </button>
      </div>
    </div>

    <!-- Building Progress -->
    <div
      v-else-if="knowledgeStore.isBuilding"
      class="rounded-2xl border border-indigo-100 bg-indigo-50/60 p-6 space-y-3"
    >
      <div class="flex items-center justify-between text-sm font-bold text-primary">
        <span>Đang xử lý...</span>
        <span>{{ knowledgeStore.job?.progress_percent || 0 }}%</span>
      </div>
      <div class="h-2 w-full rounded-full bg-white overflow-hidden">
        <div
          class="h-full rounded-full bg-primary transition-all duration-300"
          :style="{ width: `${knowledgeStore.job?.progress_percent || 10}%` }"
        />
      </div>
    </div>

    <!-- Not Built Yet -->
    <div
      v-else-if="!hasGraph && !knowledgeStore.isLoadingGraph"
      class="rounded-2xl border border-slate-200/80 bg-white p-10 text-center space-y-4"
    >
      <div class="mx-auto flex h-14 w-14 items-center justify-center rounded-xl bg-indigo-50 text-primary">
        <span class="material-symbols-outlined text-[30px]" aria-hidden="true">hub</span>
      </div>
      <div>
        <h2 class="text-lg font-bold text-slate-900">Chưa xây dựng Mạng tri thức cho bộ thẻ này</h2>
        <p class="mt-1 text-sm text-slate-500 max-w-md mx-auto">
          Hệ thống sẽ tự động gom nhóm các thẻ có nội dung liên quan thành đồ thị trực quan.
        </p>
      </div>
      <button
        type="button"
        class="inline-flex items-center gap-2 rounded-xl bg-primary hover:bg-indigo-700 px-6 py-3 text-sm font-bold text-white cursor-pointer"
        @click="handleBuild"
      >
        <span class="material-symbols-outlined text-[18px]" aria-hidden="true">auto_awesome</span>
        <span>Khởi tạo Mạng tri thức AI</span>
      </button>
    </div>

    <!-- Graph Canvas (70-75% width) + Analysis Panel -->
    <div v-else class="grid grid-cols-1 lg:grid-cols-12 gap-4 sm:gap-5 items-start">
      <div class="lg:col-span-8 h-[390px] sm:h-[520px] lg:h-[640px] rounded-2xl border border-slate-200/80 bg-white p-2 sm:p-3 shadow-xs">
        <KnowledgeGraph
          ref="graphRef"
          :graph="displayedGraph"
          :loading="knowledgeStore.isLoadingGraph"
          :selected-cluster-id="selectedClusterId"
          :is-cluster-focus="viewScope === 'cluster' && selectedClusterId !== null"
          :active-cluster-name="activeClusterLabel"
          :total-network-nodes="knowledgeStore.graph?.nodes.length || 0"
          @select-node="selectedNode = $event"
          @toggle-scope="toggleViewScope"
        />
      </div>

      <aside class="lg:col-span-4 space-y-4">
        <!-- Selected Node 3D Flip Mini-Flashcard -->
        <div v-if="selectedNode" class="mini-card-scene">
          <div
            role="button"
            tabindex="0"
            @click="isQuickFlipped = !isQuickFlipped"
            @keydown.space.prevent="isQuickFlipped = !isQuickFlipped"
            @keydown.enter.prevent="isQuickFlipped = !isQuickFlipped"
            class="mini-card-inner grid cursor-pointer select-none"
            :class="{ 'is-flipped': isQuickFlipped }"
          >
            <!-- Front Face -->
            <div
              class="mini-card-face col-start-1 row-start-1 rounded-2xl border border-indigo-200 bg-indigo-50/60 p-4 flex flex-col justify-between gap-4 shadow-xs"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="text-xs font-bold uppercase tracking-wider text-primary">Thẻ đang chọn</span>
                <span class="rounded-full bg-white px-2 py-0.5 text-[11px] font-bold text-slate-600">
                  Cụm #{{ selectedNode.cluster_id + 1 }} · Ôn {{ selectedNode.reps }} lần
                </span>
              </div>

              <p class="py-3 text-center text-xl font-extrabold text-slate-900 leading-snug">
                {{ selectedPromptParts.front }}
              </p>

              <div class="flex items-center justify-center gap-1.5 text-[11px] font-semibold text-primary">
                <span class="material-symbols-outlined text-[15px]" aria-hidden="true">sync</span>
                <span>Chạm thẻ để lật đáp án</span>
              </div>
            </div>

            <!-- Back Face -->
            <div
              class="mini-card-face mini-card-back col-start-1 row-start-1 rounded-2xl border border-indigo-300 bg-white p-4 flex flex-col justify-between gap-3 shadow-sm"
            >
              <div class="flex items-center justify-between gap-2">
                <span class="text-sm font-extrabold text-slate-900 truncate">{{ selectedPromptParts.front }}</span>
                <span class="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-400 shrink-0">
                  <span class="material-symbols-outlined text-[14px]" aria-hidden="true">sync</span>
                  <span>Lật lại</span>
                </span>
              </div>

              <div v-if="isLoadingCardDetail" class="text-xs text-slate-500 py-2">Đang tải nghĩa thẻ...</div>
              <div v-else class="rounded-xl bg-slate-50 border border-slate-100 px-3 py-2.5 space-y-1 text-xs">
                <p v-if="selectedPromptParts.shortMeaning" class="font-bold text-sm text-primary">
                  {{ selectedPromptParts.shortMeaning }}
                </p>
                <p v-if="selectedCardPreview?.reading" class="font-semibold text-indigo-700">
                  {{ selectedCardPreview.reading }}
                </p>
                <p v-if="selectedCardPreview?.meaning" class="text-slate-700 leading-relaxed">
                  {{ selectedCardPreview.meaning }}
                </p>
                <p v-else-if="!selectedPromptParts.shortMeaning" class="text-slate-400 italic">
                  Chưa có mô tả chi tiết cho thẻ này.
                </p>
              </div>

              <div class="grid grid-cols-4 gap-1.5" @click.stop>
                <button
                  type="button"
                  :disabled="isSubmittingQuickGrade"
                  @click="gradeSelectedNode(1)"
                  class="rounded-lg border border-rose-200 bg-rose-50 hover:bg-rose-100 py-1.5 text-[11px] font-bold text-rose-700 disabled:opacity-50 cursor-pointer"
                >
                  Quên
                </button>
                <button
                  type="button"
                  :disabled="isSubmittingQuickGrade"
                  @click="gradeSelectedNode(2)"
                  class="rounded-lg border border-amber-200 bg-amber-50 hover:bg-amber-100 py-1.5 text-[11px] font-bold text-amber-800 disabled:opacity-50 cursor-pointer"
                >
                  Khó
                </button>
                <button
                  type="button"
                  :disabled="isSubmittingQuickGrade"
                  @click="gradeSelectedNode(3)"
                  class="rounded-lg border border-blue-200 bg-blue-50 hover:bg-blue-100 py-1.5 text-[11px] font-bold text-blue-700 disabled:opacity-50 cursor-pointer"
                >
                  Tốt
                </button>
                <button
                  type="button"
                  :disabled="isSubmittingQuickGrade"
                  @click="gradeSelectedNode(4)"
                  class="rounded-lg border border-emerald-200 bg-emerald-50 hover:bg-emerald-100 py-1.5 text-[11px] font-bold text-emerald-700 disabled:opacity-50 cursor-pointer"
                >
                  Dễ
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- AI Next Learning Path Card -->
        <div
          v-if="aiRecommendations.length"
          class="rounded-2xl border border-indigo-200/80 bg-white p-4 space-y-3 shadow-xs"
        >
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-1.5">
              <span class="material-symbols-outlined text-[18px] text-primary" aria-hidden="true">route</span>
              <h2 class="text-sm font-bold text-slate-900">AI đề xuất học tiếp</h2>
            </div>
            <span class="text-[11px] font-semibold text-primary">Tương đồng BGE-M3</span>
          </div>

          <div class="space-y-2">
            <button
              v-for="step in aiRecommendations"
              :key="`${step.from.id}-${step.to.id}`"
              type="button"
              @click="focusRecommendation(step)"
              class="w-full text-left rounded-xl border border-slate-100 bg-slate-50/70 hover:border-indigo-200 hover:bg-indigo-50/40 p-2.5 transition-colors cursor-pointer space-y-1"
            >
              <div class="flex items-center justify-between gap-2 text-[11px]">
                <span class="text-slate-500 truncate">
                  Từ: <strong class="text-slate-700">{{ stripArrowMeaning(step.from.label) }}</strong>
                </span>
                <span class="shrink-0 rounded-full bg-indigo-100 px-2 py-0.5 font-bold text-primary">
                  {{ step.similarity.toFixed(2) }}
                </span>
              </div>
              <div class="flex items-center gap-1.5 text-xs font-bold text-slate-900">
                <span class="material-symbols-outlined text-[15px] text-primary shrink-0" aria-hidden="true">arrow_forward</span>
                <span class="truncate">{{ stripArrowMeaning(step.to.label) }}</span>
              </div>
            </button>
          </div>
        </div>

        <!-- Compact Analysis Summary -->
        <div class="rounded-2xl border border-slate-200/80 bg-white p-4 space-y-3 shadow-xs">
          <div class="flex items-center justify-between gap-2">
            <h2 class="text-sm font-bold text-slate-900">Phân tích cụm chủ đề</h2>
            <button
              v-if="viewScope === 'cluster' && (knowledgeStore.graph?.nodes.length || 0) > 75"
              type="button"
              @click="viewScope = 'full'; selectedClusterId = null"
              class="text-[11px] font-bold text-primary hover:underline cursor-pointer"
            >
              Xem toàn bộ
            </button>
          </div>

          <div v-if="knowledgeStore.graph" class="grid grid-cols-3 gap-2 text-center">
            <div class="rounded-xl bg-slate-50 p-2.5">
              <p class="text-lg font-extrabold text-slate-900">{{ knowledgeStore.graph.stats.total_nodes }}</p>
              <p class="text-[11px] text-slate-500">Khái niệm</p>
            </div>
            <div class="rounded-xl bg-slate-50 p-2.5">
              <p class="text-lg font-extrabold text-primary">{{ knowledgeStore.graph.stats.total_edges }}</p>
              <p class="text-[11px] text-slate-500">Liên kết</p>
            </div>
            <div class="rounded-xl bg-slate-50 p-2.5">
              <p class="text-lg font-extrabold text-emerald-600">{{ knowledgeStore.graph.stats.total_clusters }}</p>
              <p class="text-[11px] text-slate-500">Cụm nghĩa</p>
            </div>
          </div>

          <div v-if="knowledgeStore.analysis?.clusters?.length" class="space-y-1.5 pt-1 max-h-64 overflow-y-auto pr-0.5">
            <button
              v-for="cluster in knowledgeStore.analysis.clusters.slice(0, 12)"
              :key="cluster.id"
              type="button"
              @click="toggleCluster(cluster.id)"
              class="w-full text-left rounded-xl border px-3 py-2 text-xs transition-colors cursor-pointer"
              :class="
                viewScope === 'cluster' && selectedClusterId === cluster.id
                  ? 'border-primary bg-indigo-50/80'
                  : 'border-slate-100 bg-slate-50/60 hover:border-indigo-200 hover:bg-indigo-50/30'
              "
            >
              <div class="flex items-center justify-between gap-2 font-bold text-slate-800">
                <span class="truncate">{{ stripArrowMeaning(cluster.representative) }}</span>
                <span class="text-primary shrink-0">{{ cluster.size }} thẻ</span>
              </div>
            </button>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import api from '../api/client';
import { useDeckStore } from '../stores/deck';
import { useKnowledgeStore } from '../stores/knowledge';
import { useToastStore } from '../stores/toast';
import type { DeckTree, KnGraph, KnNode } from '../types';
import AppSelect from '../components/common/AppSelect.vue';
import KnowledgeGraph from '../components/knowledge/KnowledgeGraph.vue';
import { buildDeckSelectOptions } from '../utils/deckOptions';

const route = useRoute();
const router = useRouter();
const deckStore = useDeckStore();
const knowledgeStore = useKnowledgeStore();
const toastStore = useToastStore();

const graphRef = ref<InstanceType<typeof KnowledgeGraph> | null>(null);
const activeDeckId = ref<number>(route.params.id ? Number(route.params.id) : 0);
const selectedNode = ref<KnNode | null>(null);
const selectedClusterId = ref<number | null>(null);
const viewScope = ref<'cluster' | 'full'>('cluster');
const builtDeckIds = ref<Set<number>>(new Set());
interface BuiltNetworkSummary {
  deck_id: number;
  name: string;
  card_count: number;
  edge_count: number;
  model?: string | null;
  built_at?: string | null;
}
const builtNetworks = ref<BuiltNetworkSummary[]>([]);
const isLoadingBuiltList = ref(false);

interface CardPreviewInfo {
  reading: string;
  meaning: string;
}
const cardPreviewCache = new Map<number, CardPreviewInfo>();
const selectedCardPreview = ref<CardPreviewInfo | null>(null);
const isLoadingCardDetail = ref(false);
const isSubmittingQuickGrade = ref(false);
const isQuickFlipped = ref(false);

function stripArrowMeaning(raw: string): string {
  const text = (raw || '').trim();
  const idx = text.indexOf('=>');
  return idx !== -1 ? text.slice(0, idx).trim() || text : text;
}

const selectedPromptParts = computed(() => {
  const raw = selectedNode.value?.label || '';
  const idx = raw.indexOf('=>');
  if (idx !== -1) {
    return {
      front: raw.slice(0, idx).trim(),
      shortMeaning: raw.slice(idx + 2).trim(),
    };
  }
  return { front: raw, shortMeaning: '' };
});

function stripHtmlText(raw: string): string {
  if (!raw) return '';
  return raw
    .replace(/\[sound:[^\]]*\]/gi, ' ')
    .replace(/<br\s*\/?>/gi, ' · ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&nbsp;/gi, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

watch(
  () => selectedNode.value?.id,
  async (cardId) => {
    selectedCardPreview.value = null;
    isQuickFlipped.value = false;
    if (!cardId) return;
    if (cardPreviewCache.has(cardId)) {
      selectedCardPreview.value = cardPreviewCache.get(cardId)!;
      return;
    }
    isLoadingCardDetail.value = true;
    try {
      const res = await api.get(`/cards/${cardId}`);
      const fields: Record<string, string> = res.data?.fields || {};
      const lowerMap: Record<string, string> = {};
      for (const [k, v] of Object.entries(fields)) {
        lowerMap[k.toLowerCase()] = stripHtmlText(String(v || ''));
      }
      const reading =
        lowerMap['reading'] ||
        lowerMap['onkun'] ||
        lowerMap['furigana'] ||
        lowerMap['hiragana'] ||
        lowerMap['cách đọc'] ||
        '';
      const meaning =
        lowerMap['meaning'] ||
        lowerMap['usage'] ||
        lowerMap['back'] ||
        lowerMap['nghĩa'] ||
        lowerMap['answer'] ||
        Object.values(lowerMap).filter(Boolean).slice(1).join(' · ') ||
        '';
      const preview = { reading, meaning };
      cardPreviewCache.set(cardId, preview);
      if (selectedNode.value?.id === cardId) {
        selectedCardPreview.value = preview;
      }
    } catch {
      selectedCardPreview.value = null;
    } finally {
      isLoadingCardDetail.value = false;
    }
  }
);

async function gradeSelectedNode(rating: number) {
  if (!selectedNode.value || !activeDeckId.value) return;
  const targetId = selectedNode.value.id;
  isSubmittingQuickGrade.value = true;
  try {
    await api.post('/study/answer', {
      card_id: targetId,
      rating,
      time_taken_ms: 2500,
    });
    await knowledgeStore.loadDeck(activeDeckId.value);
    const refreshed = knowledgeStore.graph?.nodes.find((n) => n.id === targetId) || null;
    selectedNode.value = refreshed;
    await nextTick();
    if (refreshed) graphRef.value?.focusNode(refreshed.id);
    toastStore.success('Đã ghi nhận kết quả và cập nhật đồ thị!');
  } catch {
    toastStore.error('Không thể cập nhật thẻ lúc này.');
  } finally {
    isSubmittingQuickGrade.value = false;
  }
}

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

const parentDeckIds = computed(() => {
  const ids = new Set<number>();
  for (const d of flatDecks.value) {
    if (d.children?.length) ids.add(d.id);
  }
  return ids;
});

const activeDeckNode = computed(() => flatDecks.value.find((d) => d.id === activeDeckId.value) || null);
const isParentFolderDeck = computed(() => Boolean(activeDeckNode.value && activeDeckNode.value.children?.length));

const activeLeafSubdecks = computed(() => {
  if (!activeDeckNode.value) return [];
  const leaves: DeckTree[] = [];
  const walk = (nodes: DeckTree[]) => {
    for (const n of nodes) {
      if (n.children?.length) {
        walk(n.children);
      } else {
        leaves.push(n);
      }
    }
  };
  walk(activeDeckNode.value.children || []);
  return leaves;
});

const deckSelectOptions = computed(() =>
  buildDeckSelectOptions(deckStore.decks).map((opt) => {
    const idNum = Number(opt.value);
    const isParent = parentDeckIds.value.has(idNum);
    const isBuilt = !isParent && builtDeckIds.value.has(idNum);
    return {
      ...opt,
      value: idNum,
      disabled: isParent,
      badge: isParent ? `Thư mục · ${opt.badge || ''}` : isBuilt ? `✓ Đã có mạng · ${opt.badge || ''}` : opt.badge,
    };
  })
);

const hasGraph = computed(() => Boolean(knowledgeStore.graph && knowledgeStore.graph.nodes.length > 0));

const displayedGraph = computed<KnGraph | null>(() => {
  const full = knowledgeStore.graph;
  if (!full) return null;
  if (viewScope.value === 'full' || selectedClusterId.value === null) return full;

  const cid = selectedClusterId.value;
  const nodes = full.nodes.filter((n) => n.cluster_id === cid);
  const nodeIds = new Set(nodes.map((n) => n.id));
  const edges = full.edges.filter((e) => nodeIds.has(e.source) && nodeIds.has(e.target));
  return {
    ...full,
    nodes,
    edges,
  };
});

const activeClusterLabel = computed(() => {
  if (viewScope.value !== 'cluster' || selectedClusterId.value === null) return '';
  const cl = knowledgeStore.analysis?.clusters.find((c) => c.id === selectedClusterId.value);
  const count = displayedGraph.value?.nodes.length || 0;
  return cl ? `Cụm: ${stripArrowMeaning(cl.representative)} (${count} thẻ)` : `Cụm (${count} thẻ)`;
});

interface AiStep {
  from: KnNode;
  to: KnNode;
  similarity: number;
  clusterId: number;
}

const aiRecommendations = computed<AiStep[]>(() => {
  const full = knowledgeStore.graph;
  if (!full || !full.nodes.length || !full.edges.length) return [];
  const byId = new Map<number, KnNode>(full.nodes.map((n) => [n.id, n]));
  const studiedSet = new Set<number>();
  for (const n of full.nodes) {
    if (n.mastery_level !== 'new') studiedSet.add(n.id);
  }

  const candidates: AiStep[] = [];
  for (const e of full.edges) {
    const sNode = byId.get(e.source);
    const tNode = byId.get(e.target);
    if (!sNode || !tNode) continue;
    const sStudied = studiedSet.has(sNode.id);
    const tStudied = studiedSet.has(tNode.id);
    if (sStudied && !tStudied) {
      candidates.push({ from: sNode, to: tNode, similarity: e.similarity, clusterId: tNode.cluster_id });
    } else if (tStudied && !sStudied) {
      candidates.push({ from: tNode, to: sNode, similarity: e.similarity, clusterId: sNode.cluster_id });
    }
  }

  // Prioritize active cluster first, then highest similarity
  candidates.sort((a, b) => {
    const aInCurr = a.clusterId === selectedClusterId.value ? 1 : 0;
    const bInCurr = b.clusterId === selectedClusterId.value ? 1 : 0;
    if (aInCurr !== bInCurr) return bInCurr - aInCurr;
    return b.similarity - a.similarity;
  });

  const seenTarget = new Set<number>();
  const top: AiStep[] = [];
  for (const c of candidates) {
    if (seenTarget.has(c.to.id)) continue;
    seenTarget.add(c.to.id);
    top.push(c);
    if (top.length >= 4) break;
  }
  return top;
});

function pickShowcaseCluster(graph: KnGraph): number | null {
  if (graph.nodes.length <= 75) return null;
  const byCluster = new Map<number, KnNode[]>();
  for (const n of graph.nodes) {
    if (!byCluster.has(n.cluster_id)) byCluster.set(n.cluster_id, []);
    byCluster.get(n.cluster_id)!.push(n);
  }
  let bestId: number | null = null;
  let bestScore = -1;
  for (const [cid, members] of byCluster.entries()) {
    if (members.length < 8 || members.length > 24) continue;
    const tiers = new Set(members.map((m) => m.mastery_level));
    const studied = members.filter((m) => m.mastery_level !== 'new').length;
    const score = tiers.size * 100 + Math.min(20, studied) * 3 + members.length;
    if (score > bestScore) {
      bestScore = score;
      bestId = cid;
    }
  }
  if (bestId !== null) return bestId;
  const largest = [...byCluster.entries()].sort((a, b) => b[1].length - a[1].length)[0];
  return largest ? largest[0] : null;
}

let lastLoadedDeckId: number | null = null;

watch(
  () => knowledgeStore.graph,
  (g) => {
    if (!g || !g.nodes.length) {
      selectedClusterId.value = null;
      return;
    }
    if (g.deck_id === lastLoadedDeckId) {
      return;
    }
    lastLoadedDeckId = g.deck_id;
    const showcase = pickShowcaseCluster(g);
    if (showcase !== null) {
      selectedClusterId.value = showcase;
      viewScope.value = 'cluster';
    } else {
      selectedClusterId.value = null;
      viewScope.value = 'full';
    }
  }
);

async function onDeckChange() {
  selectedNode.value = null;
  selectedClusterId.value = null;
  if (!activeDeckId.value) {
    knowledgeStore.reset();
    return;
  }
  router.push(`/decks/${activeDeckId.value}/network`);
}

function openDeckNetwork(deckId: number) {
  selectedNode.value = null;
  selectedClusterId.value = null;
  router.push(`/decks/${deckId}/network`);
}

function backToNetworkHub() {
  activeDeckId.value = 0;
  selectedNode.value = null;
  selectedClusterId.value = null;
  knowledgeStore.reset();
  router.push('/knowledge');
}

function formatNetworkName(fullName: string): { parent: string; title: string } {
  const parts = String(fullName || '').split('::').filter(Boolean);
  if (parts.length <= 1) {
    return { parent: '', title: fullName };
  }
  return {
    parent: parts.slice(0, -1).join(' › '),
    title: parts[parts.length - 1],
  };
}

function toggleCluster(clusterId: number) {
  selectedNode.value = null;
  if (viewScope.value === 'cluster' && selectedClusterId.value === clusterId) {
    viewScope.value = 'full';
    selectedClusterId.value = null;
  } else {
    selectedClusterId.value = clusterId;
    viewScope.value = 'cluster';
  }
}

function toggleViewScope() {
  if (viewScope.value === 'cluster') {
    viewScope.value = 'full';
    selectedClusterId.value = null;
  } else if (knowledgeStore.graph) {
    const cid = pickShowcaseCluster(knowledgeStore.graph);
    if (cid !== null) {
      selectedClusterId.value = cid;
      viewScope.value = 'cluster';
    }
  }
}

async function focusRecommendation(step: AiStep) {
  if (viewScope.value === 'cluster' && selectedClusterId.value !== step.clusterId) {
    selectedClusterId.value = step.clusterId;
    await nextTick();
  }
  graphRef.value?.focusPair(step.from.id, step.to.id);
}

async function fetchBuiltDeckIds() {
  isLoadingBuiltList.value = true;
  try {
    const res = await api.get('/knowledge-network/built-decks');
    const ids = Array.isArray(res.data?.deck_ids) ? res.data.deck_ids : [];
    builtDeckIds.value = new Set(ids.map((id: number) => Number(id)));
    builtNetworks.value = Array.isArray(res.data?.networks) ? res.data.networks : [];
  } catch {
    builtDeckIds.value = new Set();
    builtNetworks.value = [];
  } finally {
    isLoadingBuiltList.value = false;
  }
}

async function handleBuild() {
  if (!activeDeckId.value) return;
  await knowledgeStore.buildNetwork(activeDeckId.value);
  if (knowledgeStore.error) {
    toastStore.error(knowledgeStore.error);
  } else {
    await fetchBuiltDeckIds();
    toastStore.success('Đã xây dựng Mạng tri thức AI!');
  }
}

watch(
  () => route.params.id,
  async (newId) => {
    selectedNode.value = null;
    selectedClusterId.value = null;
    lastLoadedDeckId = null;
    if (newId) {
      activeDeckId.value = Number(newId);
      await knowledgeStore.loadDeck(activeDeckId.value);
    } else {
      activeDeckId.value = 0;
      knowledgeStore.reset();
      await fetchBuiltDeckIds();
    }
  }
);

onMounted(async () => {
  await Promise.all([deckStore.fetchDecks(), fetchBuiltDeckIds()]);
  if (activeDeckId.value) {
    await knowledgeStore.loadDeck(activeDeckId.value);
  } else {
    knowledgeStore.reset();
  }
});

onBeforeUnmount(() => {
  knowledgeStore.stopPolling();
});
</script>

<style scoped>
.mini-card-scene {
  perspective: 1000px;
}

.mini-card-inner {
  transform-style: preserve-3d;
  transition: transform 0.45s cubic-bezier(0.22, 1, 0.36, 1);
}

.mini-card-inner.is-flipped {
  transform: rotateY(180deg);
}

.mini-card-face {
  backface-visibility: hidden;
  -webkit-backface-visibility: hidden;
}

.mini-card-back {
  transform: rotateY(180deg);
}
</style>
