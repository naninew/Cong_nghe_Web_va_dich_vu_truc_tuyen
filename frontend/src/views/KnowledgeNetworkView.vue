<template>
  <div class="w-full max-w-7xl mx-auto px-4 sm:px-8 py-8 flex flex-col gap-5 pb-24 lg:pb-8">
    <!-- Header -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div class="flex items-center gap-3">
        <router-link
          to="/library"
          class="p-2 rounded-xl bg-surface-container-lowest border border-outline-variant/25 text-outline hover:text-on-surface hover:bg-surface-container transition-colors"
          title="Quay lại Thư viện"
        >
          <span class="material-symbols-outlined text-lg">arrow_back</span>
        </router-link>
        <div>
          <h1 class="text-2xl font-extrabold text-on-surface tracking-tight flex items-center gap-2">
            <span class="material-symbols-outlined text-primary">hub</span>
            Mạng tri thức
          </h1>
          <p class="text-xs text-on-surface-variant mt-0.5">
            {{ deckName }} · trực quan hóa mối quan hệ ngữ nghĩa giữa các thẻ bài
          </p>
        </div>
      </div>

      <div class="flex items-center gap-3">
        <button
          v-if="!knowledgeStore.isBuilding && canBuild"
          @click="handleBuild"
          class="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-primary text-on-primary text-xs font-bold shadow-[0_3px_0_0_#1a0f91] active:translate-y-[2px] active:shadow-none hover:bg-primary-container transition-all"
        >
          <span class="material-symbols-outlined text-base">account_tree</span>
          <span>{{ knowledgeStore.graph ? 'Xây Dựng Lại' : 'Xây Dựng Mạng Tri Thức' }}</span>
        </button>
        <button
          v-else-if="knowledgeStore.isBuilding"
          disabled
          class="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-surface-container-low text-on-surface-variant text-xs font-bold cursor-not-allowed"
        >
          <span class="material-symbols-outlined animate-spin text-base">progress_activity</span>
          <span>Đang xây dựng...</span>
        </button>
        <button
          v-else
          disabled
          class="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-surface-container-low text-on-surface-variant text-xs font-bold cursor-not-allowed"
          title="Bộ thẻ này quá lớn. Hãy dựng mạng cho từng bộ thẻ con."
        >
          <span class="material-symbols-outlined text-base">hourglass_top</span>
          <span>Chưa đủ điều kiện — Hãy dựng cho bộ thẻ con</span>
        </button>
      </div>
    </div>

    <!-- Image warning -->
    <div
      v-if="knowledgeStore.eligibility?.has_images"
      class="flex items-start gap-3 p-4 rounded-2xl bg-amber-50 border border-amber-300 text-amber-900"
    >
      <span class="material-symbols-outlined text-xl shrink-0">warning</span>
      <div class="text-xs leading-relaxed">
        <p class="font-bold">Bộ thẻ này có thẻ chứa hình ảnh.</p>
        <p class="mt-1">
          Mô hình BGE-M3 chỉ hiểu nội dung chữ, nên các thẻ mà nghĩa được gói trong hình sẽ
          không được phân tích đầy đủ. Mạng tri thức vẫn dựng được nhưng độ chính xác
          của các liên kết liên quan có thể thấp hơn.
        </p>
      </div>
    </div>

    <!-- Deck too large to build in one go -->
    <div
      v-if="isTooLarge"
      class="flex items-start gap-3 p-4 rounded-2xl bg-orange-50 border border-orange-300 text-orange-900"
    >
      <span class="material-symbols-outlined text-xl shrink-0">hourglass_top</span>
      <div class="text-xs leading-relaxed">
        <p class="font-bold">Bộ thẻ này quá lớn để dựng mạng trong một lần.</p>
        <p class="mt-1">
          Có <strong>{{ knowledgeStore.eligibility?.total_cards?.toLocaleString() }}</strong> thẻ
          (bao gồm cả bộ thẻ con), vượt quá giới hạn an toàn. Hãy mở từng bộ thẻ con
          và dựng mạng riêng cho từng bộ - kết quả sẽ chính xác hơn và nhanh hơn nhiều.
        </p>
      </div>
    </div>

    <!-- Build progress -->
    <div v-if="knowledgeStore.isBuilding" class="flex flex-col gap-2 p-4 rounded-2xl bg-surface-container-lowest border border-outline-variant/25">
      <div class="flex items-center justify-between text-xs font-semibold text-on-surface">
        <span>{{ knowledgeStore.job?.stage || 'Đang xử lý...' }}</span>
        <span>{{ knowledgeStore.job?.progress_percent || 0 }}%</span>
      </div>
      <div class="w-full h-2 rounded-full bg-surface-container-high overflow-hidden">
        <div
          class="h-full bg-primary rounded-full transition-all duration-300"
          :style="{ width: `${knowledgeStore.job?.progress_percent || 0}%` }"
        ></div>
      </div>
      <p class="text-[11px] text-outline">
        {{ knowledgeStore.job?.processed_cards || 0 }}/{{ knowledgeStore.job?.total_cards || 0 }} thẻ đã xử lý
      </p>
    </div>

    <!-- Error -->
    <div
      v-if="knowledgeStore.error"
      class="flex items-start gap-3 p-4 rounded-2xl bg-red-50 border border-red-300 text-red-800"
    >
      <span class="material-symbols-outlined text-xl shrink-0">error</span>
      <p class="text-xs font-semibold leading-relaxed">{{ knowledgeStore.error }}</p>
    </div>

    <!-- Stats row -->
    <div v-if="knowledgeStore.graph" class="grid grid-cols-2 sm:grid-cols-4 gap-3">
      <div class="p-4 rounded-2xl bg-surface-container-lowest border border-outline-variant/25">
        <p class="text-[10px] font-bold uppercase tracking-wider text-outline">Thẻ trong mạng</p>
        <p class="text-2xl font-extrabold text-on-surface mt-1">
          {{ knowledgeStore.graph.stats.total_nodes }}
        </p>
      </div>
      <div class="p-4 rounded-2xl bg-surface-container-lowest border border-outline-variant/25">
        <p class="text-[10px] font-bold uppercase tracking-wider text-outline">Liên kết</p>
        <p class="text-2xl font-extrabold text-on-surface mt-1">
          {{ knowledgeStore.graph.stats.total_edges }}
        </p>
      </div>
      <div class="p-4 rounded-2xl bg-surface-container-lowest border border-outline-variant/25">
        <p class="text-[10px] font-bold uppercase tracking-wider text-outline">Cụm kiến thức</p>
        <p class="text-2xl font-extrabold text-on-surface mt-1">
          {{ knowledgeStore.graph.stats.total_clusters }}
        </p>
      </div>
      <div class="p-4 rounded-2xl bg-surface-container-lowest border border-outline-variant/25">
        <p class="text-[10px] font-bold uppercase tracking-wider text-outline">Ngưỡng tương đồng</p>
        <p class="text-2xl font-extrabold text-on-surface mt-1">
          {{ knowledgeStore.graph.stats.threshold }}
        </p>
      </div>
    </div>

    <!-- Main grid: graph + analysis -->
    <div class="grid grid-cols-1 lg:grid-cols-3 gap-5">
      <!-- Graph -->
      <div class="lg:col-span-2 h-[520px]">
        <KnowledgeGraph
          :graph="knowledgeStore.graph"
          :loading="knowledgeStore.isLoadingGraph"
        />
      </div>

      <!-- Analysis panels -->
      <div class="flex flex-col gap-4 lg:max-h-[520px] lg:overflow-y-auto pr-1">
        <!-- Clusters -->
        <section class="p-4 rounded-2xl bg-surface-container-lowest border border-outline-variant/25">
          <h2 class="text-xs font-bold text-on-surface flex items-center gap-2 mb-3">
            <span class="material-symbols-outlined text-base text-primary">category</span>
            Cụm Kiến Thức
          </h2>
          <div v-if="knowledgeStore.analysis?.clusters?.length" class="flex flex-col gap-2">
            <div
              v-for="cluster in knowledgeStore.analysis.clusters"
              :key="cluster.id"
              class="p-3 rounded-xl bg-surface-container-low"
            >
              <div class="flex items-center justify-between gap-2">
                <p class="text-xs font-bold text-on-surface truncate">
                  {{ cluster.representative || `Cụm #${cluster.id}` }}
                </p>
                <span class="text-[10px] font-bold px-2 py-0.5 rounded-full bg-primary-fixed text-on-primary-fixed shrink-0">
                  {{ cluster.size }} thẻ
                </span>
              </div>
              <p class="text-[10px] text-outline mt-1">
                Độ tương đồng trung bình: {{ cluster.avg_similarity }}
              </p>
              <div class="flex flex-wrap gap-1 mt-2">
                <span
                  v-for="m in cluster.members.slice(0, 8)"
                  :key="m.id"
                  class="text-[10px] px-1.5 py-0.5 rounded-md bg-surface-container-lowest border border-outline-variant/20 text-on-surface-variant truncate max-w-[110px]"
                >
                  {{ m.label }}
                </span>
                <span
                  v-if="cluster.members.length > 8"
                  class="text-[10px] px-1.5 py-0.5 rounded-md bg-surface-container-lowest border border-outline-variant/20 text-outline"
                >
                  +{{ cluster.members.length - 8 }}
                </span>
              </div>
            </div>
          </div>
          <p v-else class="text-[11px] text-outline italic">Chưa có dữ liệu cụm.</p>
        </section>

        <!-- Isolated -->
        <section class="p-4 rounded-2xl bg-surface-container-lowest border border-outline-variant/25">
          <h2 class="text-xs font-bold text-on-surface flex items-center gap-2 mb-3">
            <span class="material-symbols-outlined text-base text-amber-600">scatter_plot</span>
            Kiến Thức Rời Rạc
          </h2>
          <p class="text-[11px] text-on-surface-variant mb-2">
            Các thẻ chưa có liên kết nào với phần còn lại của bộ thẻ.
          </p>
          <div v-if="knowledgeStore.analysis?.isolated?.length" class="flex flex-col gap-1.5">
            <div
              v-for="node in knowledgeStore.analysis.isolated"
              :key="node.id"
              class="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-surface-container-low"
            >
              <span class="text-[11px] text-on-surface truncate">{{ node.label }}</span>
              <span class="text-[10px] text-outline shrink-0">{{ masteryLabel(node.mastery_level) }}</span>
            </div>
          </div>
          <p v-else class="text-[11px] text-outline italic">Tất cả thẻ đều đã có liên kết.</p>
        </section>

        <!-- Weak hubs -->
        <section class="p-4 rounded-2xl bg-surface-container-lowest border border-outline-variant/25">
          <h2 class="text-xs font-bold text-on-surface flex items-center gap-2 mb-3">
            <span class="material-symbols-outlined text-base text-red-600">hub</span>
            Nút Trung Tâm Chưa Nắm Vững
          </h2>
          <p class="text-[11px] text-on-surface-variant mb-2">
            Thẻ có nhiều liên kết nhưng bạn chưa nắm vững - nên ưu tiên học.
          </p>
          <div v-if="knowledgeStore.analysis?.weak_hub?.length" class="flex flex-col gap-1.5">
            <div
              v-for="node in knowledgeStore.analysis.weak_hub"
              :key="node.id"
              class="flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg bg-surface-container-low"
            >
              <span class="text-[11px] text-on-surface truncate">{{ node.label }}</span>
              <span class="text-[10px] font-bold text-red-600 shrink-0">
                {{ node.degree }} liên kết
              </span>
            </div>
          </div>
          <p v-else class="text-[11px] text-outline italic">Không có nút trung tâm nào chưa nắm vững.</p>
        </section>
      </div>
    </div>

    <!-- Back to study -->
    <div class="flex justify-center">
      <router-link
        :to="`/study?deck_id=${deckId}`"
        class="px-5 py-2.5 rounded-xl bg-secondary text-white text-xs font-bold shadow-[0_3px_0_0_#00452e] active:translate-y-[2px] active:shadow-none hover:bg-secondary/90 transition-all flex items-center gap-2"
      >
        <span class="material-symbols-outlined text-base">play_arrow</span>
        <span>Học Bộ Thẻ Này</span>
      </router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, watch } from 'vue';
import { useRoute } from 'vue-router';
import { useKnowledgeStore } from '../stores/knowledge';
import { useDeckStore } from '../stores/deck';
import KnowledgeGraph from '../components/knowledge/KnowledgeGraph.vue';
import type { KnMasteryLevel } from '../types';

const route = useRoute();
const knowledgeStore = useKnowledgeStore();
const deckStore = useDeckStore();

const deckId = computed(() => Number(route.params.id));

const deckName = computed(() => {
  const find = (nodes: any[]): any => {
    for (const n of nodes) {
      if (n.id === deckId.value) return n;
      const child = find(n.children || []);
      if (child) return child;
    }
    return null;
  };
  return find(deckStore.decks as any[] as any[])?.name || `Bộ thẻ #${deckId.value}`;
});

function masteryLabel(level: KnMasteryLevel): string {
  switch (level) {
    case 'new':
      return 'Mới';
    case 'learning':
      return 'Đang học';
    case 'weak':
      return 'Yếu';
    case 'strong':
      return 'Khá vững';
    case 'mastered':
      return 'Đã nắm';
    default:
      return level;
  }
}

// Same limit as the backend (KN_MAX_BUILD_CARDS).
const MAX_BUILD_CARDS = 5000;

const isTooLarge = computed(
  () => (knowledgeStore.eligibility?.total_cards ?? 0) > MAX_BUILD_CARDS
);

const canBuild = computed(() => !isTooLarge.value);

async function handleBuild() {
  // The token makes sure the refresh below is discarded when the user has
  // already navigated to another deck while the build was running.
  const token = knowledgeStore.currentToken();
  await knowledgeStore.buildNetwork(deckId.value);
  // Refresh the eligibility so the "too large" banner and the build button
  // reflect the new state of the deck.
  await knowledgeStore.fetchEligibility(deckId.value, token);
}

onMounted(async () => {
  if (!deckStore.decks.length) {
    await deckStore.fetchDecks();
  }
  await knowledgeStore.loadDeck(deckId.value);
});

// The router reuses this component when only the deck id changes, so
// onMounted is not called again. Without this watcher the page would keep
// showing the network of the previously visited deck.
watch(
  deckId,
  async (id) => {
    await knowledgeStore.loadDeck(id);
  }
);

onUnmounted(() => {
  // Leaving the page (including via the browser's back button) must discard
  // the in-flight requests: their responses would otherwise be applied to the
  // next deck the user opens.
  knowledgeStore.reset();
});
</script>
