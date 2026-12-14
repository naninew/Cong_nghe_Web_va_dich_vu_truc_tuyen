<template>
  <div class="w-full max-w-7xl mx-auto px-4 sm:px-8 py-6 sm:py-8 space-y-5">
    <!-- Top Bar with Deck Switcher -->
    <div class="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-extrabold tracking-tight text-slate-900">Mạng tri thức AI</h1>
      </div>

      <div class="flex flex-wrap items-center gap-2.5">
        <div class="w-64 sm:w-72">
          <AppSelect
            v-model="activeDeckId"
            :options="deckSelectOptions"
            aria-label="Chọn bộ thẻ"
            @change="onDeckChange"
          />
        </div>

        <button
          v-if="activeDeckId"
          type="button"
          :disabled="knowledgeStore.isBuilding"
          class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white hover:bg-slate-50 px-3.5 py-2 text-sm font-semibold text-slate-700 disabled:opacity-60 cursor-pointer"
          @click="handleBuild"
        >
          <span class="material-symbols-outlined text-[18px] text-primary" aria-hidden="true">hub</span>
          <span>{{ knowledgeStore.isBuilding ? 'Đang phân tích AI...' : hasGraph ? 'Cập nhật mạng' : 'Tạo mạng AI' }}</span>
        </button>

        <router-link
          v-if="activeDeckId && hasGraph"
          :to="`/study?deck_id=${activeDeckId}&mode=knowledge`"
          class="inline-flex items-center gap-1.5 rounded-xl bg-primary hover:bg-indigo-700 px-4 py-2 text-sm font-bold text-white shadow-xs"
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
    <div v-else class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
      <div class="lg:col-span-8 h-[540px] lg:h-[620px] rounded-2xl border border-slate-200/80 bg-white p-3 shadow-xs">
        <KnowledgeGraph
          :graph="knowledgeStore.graph"
          :loading="knowledgeStore.isLoadingGraph"
          @select-node="selectedNode = $event"
        />
      </div>

      <aside class="lg:col-span-4 space-y-4">
        <!-- Selected Node Quick Card -->
        <div
          v-if="selectedNode"
          class="rounded-2xl border border-indigo-200 bg-indigo-50/50 p-4 space-y-2"
        >
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold uppercase tracking-wider text-primary">Thẻ đang chọn</span>
            <span class="rounded-full bg-white px-2 py-0.5 text-[11px] font-bold text-slate-600">
              Cụm #{{ selectedNode.cluster_id + 1 }}
            </span>
          </div>
          <p class="text-base font-extrabold text-slate-900">{{ selectedNode.label }}</p>
          <p class="text-xs text-slate-600">
            {{ selectedNode.degree }} liên kết · Ôn {{ selectedNode.reps }} lần
          </p>
        </div>

        <!-- Compact Analysis Summary -->
        <div class="rounded-2xl border border-slate-200/80 bg-white p-4 space-y-3 shadow-xs">
          <h2 class="text-sm font-bold text-slate-900">Phân tích cụm chủ đề</h2>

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

          <div v-if="knowledgeStore.analysis?.clusters?.length" class="space-y-2 pt-1 max-h-72 overflow-y-auto">
            <div
              v-for="cluster in knowledgeStore.analysis.clusters.slice(0, 8)"
              :key="cluster.id"
              class="rounded-xl border border-slate-100 bg-slate-50/60 px-3 py-2 text-xs"
            >
              <div class="flex items-center justify-between font-bold text-slate-800">
                <span class="truncate">{{ cluster.representative }}</span>
                <span class="text-primary shrink-0">{{ cluster.size }} thẻ</span>
              </div>
            </div>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import api from '../api/client';
import { useDeckStore } from '../stores/deck';
import { useKnowledgeStore } from '../stores/knowledge';
import { useToastStore } from '../stores/toast';
import type { DeckTree, KnNode } from '../types';
import AppSelect from '../components/common/AppSelect.vue';
import KnowledgeGraph from '../components/knowledge/KnowledgeGraph.vue';
import { buildDeckSelectOptions } from '../utils/deckOptions';

const route = useRoute();
const router = useRouter();
const deckStore = useDeckStore();
const knowledgeStore = useKnowledgeStore();
const toastStore = useToastStore();

const activeDeckId = ref<number>(route.params.id ? Number(route.params.id) : 0);
const selectedNode = ref<KnNode | null>(null);
const builtDeckIds = ref<Set<number>>(new Set());

const deckSelectOptions = computed(() =>
  buildDeckSelectOptions(deckStore.decks).map((opt) => {
    const idNum = Number(opt.value);
    const isBuilt = builtDeckIds.value.has(idNum);
    return {
      ...opt,
      value: idNum,
      badge: isBuilt ? `✓ Đã có mạng · ${opt.badge || ''}` : opt.badge,
    };
  })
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

const hasGraph = computed(() => Boolean(knowledgeStore.graph && knowledgeStore.graph.nodes.length > 0));

async function onDeckChange() {
  selectedNode.value = null;
  if (!activeDeckId.value) return;
  if (route.params.id) {
    router.replace(`/decks/${activeDeckId.value}/network`);
  }
  await knowledgeStore.loadDeck(activeDeckId.value);
}

async function fetchBuiltDeckIds() {
  try {
    const res = await api.get('/knowledge-network/built-decks');
    const ids = Array.isArray(res.data?.deck_ids) ? res.data.deck_ids : [];
    builtDeckIds.value = new Set(ids.map((id: number) => Number(id)));
  } catch {
    builtDeckIds.value = new Set();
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
    if (newId) {
      activeDeckId.value = Number(newId);
      selectedNode.value = null;
      await knowledgeStore.loadDeck(activeDeckId.value);
    }
  }
);

onMounted(async () => {
  await Promise.all([deckStore.fetchDecks(), fetchBuiltDeckIds()]);
  if (!activeDeckId.value && flatDecks.value.length > 0) {
    const firstBuilt = flatDecks.value.find((d) => builtDeckIds.value.has(d.id));
    activeDeckId.value = firstBuilt ? firstBuilt.id : flatDecks.value[0].id;
  }
  if (activeDeckId.value) {
    await knowledgeStore.loadDeck(activeDeckId.value);
  }
});

onBeforeUnmount(() => {
  knowledgeStore.stopPolling();
});
</script>
