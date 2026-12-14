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
          :to="`/study?deck_id=${activeDeckId}&mode=knowledge&filter_mode=new_only`"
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
      <div class="lg:col-span-8 h-[560px] lg:h-[640px] rounded-2xl border border-slate-200/80 bg-white p-3 shadow-xs">
        <KnowledgeGraph
          ref="graphRef"
          :graph="displayedGraph"
          :loading="knowledgeStore.isLoadingGraph"
          :selected-cluster-id="selectedClusterId"
          :is-cluster-focus="viewScope === 'cluster' && selectedClusterId !== null"
          :active-cluster-name="activeClusterLabel"
          :total-network-nodes="knowledgeStore.graph?.nodes.length || 0"
          @select-node="selectedNode = $event"
          @clear-cluster="selectedClusterId = null"
          @toggle-scope="toggleViewScope"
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
                  Từ: <strong class="text-slate-700">{{ step.from.label }}</strong>
                </span>
                <span class="shrink-0 rounded-full bg-indigo-100 px-2 py-0.5 font-bold text-primary">
                  {{ step.similarity.toFixed(2) }}
                </span>
              </div>
              <div class="flex items-center gap-1.5 text-xs font-bold text-slate-900">
                <span class="material-symbols-outlined text-[15px] text-primary shrink-0" aria-hidden="true">arrow_forward</span>
                <span class="truncate">{{ step.to.label }}</span>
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
                <span class="truncate">{{ cluster.representative }}</span>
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
  return cl ? `Cụm: ${cl.representative} (${count} thẻ)` : `Cụm (${count} thẻ)`;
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
    if (members.length < 15 || members.length > 65) continue;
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

watch(
  () => knowledgeStore.graph,
  (g) => {
    if (!g || !g.nodes.length) {
      selectedClusterId.value = null;
      return;
    }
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
  if (!activeDeckId.value) return;
  if (route.params.id) {
    router.replace(`/decks/${activeDeckId.value}/network`);
  }
  await knowledgeStore.loadDeck(activeDeckId.value);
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
  if (selectedClusterId.value !== step.clusterId || viewScope.value !== 'cluster') {
    selectedClusterId.value = step.clusterId;
    viewScope.value = 'cluster';
    await nextTick();
  }
  graphRef.value?.focusPair(step.from.id, step.to.id);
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
      selectedClusterId.value = null;
      await knowledgeStore.loadDeck(activeDeckId.value);
    }
  }
);

function findShowcaseDeckId(): number {
  const findChild = (rootName: string, childName: string) =>
    deckStore.decks
      .find((d) => d.name === rootName)
      ?.children.find((c) => c.name === childName)?.id;

  const preferred = [
    findChild('JLPT N3', 'Ngữ pháp'),
    findChild('JLPT N5', 'Ngữ pháp'),
    findChild('JLPT N4', 'Ngữ pháp'),
    deckStore.decks.find((d) => d.name === 'JLPT N3')?.id,
  ].filter((id): id is number => Boolean(id));

  for (const id of preferred) {
    if (builtDeckIds.value.has(id)) return id;
  }
  const firstBuilt = flatDecks.value.find((d) => builtDeckIds.value.has(d.id));
  return firstBuilt ? firstBuilt.id : flatDecks.value[0]?.id || 0;
}

onMounted(async () => {
  await Promise.all([deckStore.fetchDecks(), fetchBuiltDeckIds()]);
  if (!activeDeckId.value && flatDecks.value.length > 0) {
    activeDeckId.value = findShowcaseDeckId();
  }
  if (activeDeckId.value) {
    await knowledgeStore.loadDeck(activeDeckId.value);
  }
});

onBeforeUnmount(() => {
  knowledgeStore.stopPolling();
});
</script>
