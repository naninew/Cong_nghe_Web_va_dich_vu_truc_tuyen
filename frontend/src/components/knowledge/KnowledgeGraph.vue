<template>
  <div class="relative w-full h-full rounded-xl overflow-hidden border border-slate-200/80 bg-slate-50/70">
    <!-- Graph canvas -->
    <div ref="cyContainer" class="w-full h-full"></div>

    <!-- Top graph toolbar + active cluster chip -->
    <div v-if="hasData" class="absolute top-2.5 inset-x-2.5 flex items-start justify-between gap-2 z-10 pointer-events-none">
      <div class="flex flex-wrap items-center gap-1.5 pointer-events-auto">
        <button
          type="button"
          @click="zoomIn"
          class="hidden sm:inline-flex p-1.5 rounded-xl bg-white/95 border border-slate-200 text-slate-700 hover:bg-slate-50 shadow-xs cursor-pointer"
          title="Phóng to"
        >
          <span class="material-symbols-outlined text-base">add</span>
        </button>
        <button
          type="button"
          @click="zoomOut"
          class="hidden sm:inline-flex p-1.5 rounded-xl bg-white/95 border border-slate-200 text-slate-700 hover:bg-slate-50 shadow-xs cursor-pointer"
          title="Thu nhỏ"
        >
          <span class="material-symbols-outlined text-base">remove</span>
        </button>
        <button
          type="button"
          @click="fitGraph"
          class="px-2 sm:px-2.5 py-1.5 rounded-xl bg-white/95 border border-slate-200 text-[11px] font-bold text-slate-700 hover:bg-slate-50 shadow-xs flex items-center gap-1 cursor-pointer"
          title="Căn vừa màn hình"
        >
          <span class="material-symbols-outlined text-sm">fit_screen</span>
          <span>Căn khung</span>
        </button>
        <button
          type="button"
          @click="cycleLabelMode"
          class="px-2 sm:px-2.5 py-1.5 rounded-xl bg-white/95 border border-slate-200 text-[11px] font-bold text-slate-700 hover:bg-slate-50 shadow-xs cursor-pointer"
        >
          {{ labelButtonText }}
        </button>
        <button
          v-if="totalNetworkNodes > 75"
          type="button"
          @click="emit('toggle-scope')"
          class="px-2 sm:px-2.5 py-1.5 rounded-xl border text-[11px] font-bold shadow-xs cursor-pointer flex items-center gap-1 transition-colors"
          :class="
            isClusterFocus
              ? 'bg-indigo-50 border-indigo-200 text-primary hover:bg-indigo-100'
              : 'bg-white/95 border-slate-200 text-slate-700 hover:bg-slate-50'
          "
        >
          <span class="material-symbols-outlined text-sm">{{ isClusterFocus ? 'hub' : 'filter_center_focus' }}</span>
          <span>{{ isClusterFocus ? `Toàn mạng (${totalNetworkNodes})` : 'Xem cụm tiêu điểm' }}</span>
        </button>
        <button
          v-if="activeMasteryFilter !== null"
          type="button"
          @click="resetFilters"
          class="px-2 sm:px-2.5 py-1.5 rounded-xl bg-indigo-50 border border-indigo-200 text-[11px] font-bold text-primary hover:bg-indigo-100 shadow-xs cursor-pointer"
        >
          Bỏ lọc màu
        </button>
      </div>

      <!-- Active Cluster Chip (hidden on mobile when node selected, compact on mobile) -->
      <div
        v-if="activeClusterName && !selectedNode"
        class="pointer-events-auto hidden sm:inline-flex items-center gap-1.5 rounded-xl bg-white/95 border border-indigo-200 px-3 py-1.5 text-xs font-bold text-slate-800 shadow-xs shrink-0"
      >
        <span class="w-2 h-2 rounded-full bg-primary shrink-0"></span>
        <span class="max-w-[220px] truncate">{{ activeClusterName }}</span>
      </div>
    </div>

    <!-- Empty state -->
    <div
      v-if="!hasData && !loading"
      class="absolute inset-0 flex flex-col items-center justify-center gap-2 text-center px-6"
    >
      <span class="material-symbols-outlined text-4xl text-outline/50">hub</span>
      <p class="text-xs font-semibold text-on-surface-variant">Chưa có dữ liệu Mạng tri thức</p>
      <p class="text-[11px] text-outline max-w-xs">
        Bấm "Xây dựng mạng tri thức" để phân tích mối liên hệ ngữ nghĩa của các thẻ trong bộ thẻ này.
      </p>
    </div>

    <!-- Loading overlay -->
    <div
      v-if="loading"
      class="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-white/90"
    >
      <span class="material-symbols-outlined animate-spin text-3xl text-primary">progress_activity</span>
      <p class="text-xs font-semibold text-slate-600">Đang dựng đồ thị phân cụm...</p>
    </div>

    <!-- Interactive Legend (collapsible chip on mobile, expanded on sm+) -->
    <div v-if="hasData && !selectedNode" class="sm:hidden absolute bottom-2.5 left-2.5 z-10">
      <button
        type="button"
        @click="mobileLegendOpen = !mobileLegendOpen"
        class="inline-flex items-center gap-1.5 rounded-xl bg-white/95 border border-slate-200/80 px-2.5 py-1.5 text-[11px] font-bold text-slate-700 shadow-xs cursor-pointer"
      >
        <span class="w-2 h-2 rounded-full bg-emerald-500"></span>
        <span>Mức ghi nhớ</span>
        <span class="material-symbols-outlined text-[15px] text-slate-400">
          {{ mobileLegendOpen ? 'expand_more' : 'expand_less' }}
        </span>
      </button>
    </div>

    <div
      v-if="hasData"
      class="absolute left-2.5 sm:left-3 flex-col gap-1 px-2.5 py-2.5 rounded-xl bg-white/95 border border-slate-200/80 shadow-xs z-10"
      :class="mobileLegendOpen && !selectedNode ? 'bottom-12 flex sm:bottom-3' : 'hidden sm:flex sm:bottom-3'"
    >
      <span class="px-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">Mức ghi nhớ</span>
      <button
        v-for="item in legendItems"
        :key="item.key"
        type="button"
        @click="toggleMasteryFilter(item.key)"
        class="flex items-center justify-between gap-3 px-1.5 py-0.5 rounded-lg text-left transition-colors cursor-pointer"
        :class="activeMasteryFilter === item.key ? 'bg-indigo-50 ring-1 ring-indigo-200' : 'hover:bg-slate-50'"
      >
        <span class="flex items-center gap-2">
          <span class="w-2.5 h-2.5 rounded-full shrink-0" :style="{ background: item.color }"></span>
          <span class="text-[11px] font-medium text-slate-700">{{ item.label }}</span>
        </span>
        <span class="text-[10px] font-bold text-slate-400 tabular-nums">{{ masteryCounts[item.key] || 0 }}</span>
      </button>
    </div>

    <!-- Selected node panel (bottom sheet on mobile so graph stays visible, top-right on desktop) -->
    <div
      v-if="selectedNode"
      class="absolute bottom-2 inset-x-2 max-h-[40%] sm:bottom-auto sm:left-auto sm:top-3 sm:right-3 sm:w-64 sm:max-h-[calc(100%-1.5rem)] overflow-y-auto p-3 sm:p-3.5 rounded-xl bg-white/95 border border-slate-200 shadow-lg z-10"
    >
      <div class="flex items-start justify-between gap-2 pb-2 mb-2 border-b border-surface-container-high/40">
        <div class="min-w-0">
          <p class="text-xs font-bold text-on-surface truncate" :title="stripArrowMeaning(selectedNode.label)">
            {{ stripArrowMeaning(selectedNode.label) }}
          </p>
          <p class="text-[10px] text-outline mt-0.5">
            {{ masteryLabel(selectedNode.mastery_level) }} · Cụm #{{ selectedNode.cluster_id + 1 }} · {{ selectedNode.degree }} liên kết
          </p>
        </div>
        <button @click="clearSelection" class="text-outline hover:text-on-surface shrink-0">
          <span class="material-symbols-outlined text-base">close</span>
        </button>
      </div>

      <p class="text-[10px] font-bold uppercase tracking-wider text-outline mb-1.5">
        Thẻ liên quan nhất
      </p>
      <div v-if="relatedCards.length" class="flex flex-col gap-1">
        <div
          v-for="rel in relatedCards"
          :key="rel.id"
          @click="focusNode(rel.id)"
          class="flex items-center justify-between gap-2 px-2 py-1.5 rounded-xl bg-surface-container-low hover:bg-surface-container cursor-pointer transition-colors"
        >
          <span class="text-[11px] text-on-surface truncate">{{ stripArrowMeaning(rel.label) }}</span>
          <span
            class="text-[10px] font-bold px-1.5 py-0.5 rounded-full shrink-0"
            :style="{ background: masteryColor(rel.mastery_level) + '22', color: masteryColor(rel.mastery_level) }"
          >
            {{ rel.similarity.toFixed(2) }}
          </span>
        </div>
      </div>
      <p v-else class="text-[11px] text-outline italic">Thẻ này chưa có liên kết nào.</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import cytoscape from 'cytoscape';
import type { KnGraph, KnNode, KnMasteryLevel } from '../../types';

const props = withDefaults(
  defineProps<{
    graph: KnGraph | null;
    loading?: boolean;
    selectedClusterId?: number | null;
    isClusterFocus?: boolean;
    activeClusterName?: string;
    totalNetworkNodes?: number;
  }>(),
  {
    loading: false,
    selectedClusterId: null,
    isClusterFocus: false,
    activeClusterName: '',
    totalNetworkNodes: 0,
  }
);

const emit = defineEmits<{
  (e: 'select-node', node: KnNode | null): void;
  (e: 'clear-cluster'): void;
  (e: 'toggle-scope'): void;
}>();

const cyContainer = ref<HTMLElement | null>(null);
const selectedNode = ref<KnNode | null>(null);
const labelMode = ref<'smart' | 'all' | 'off'>('smart');
const activeMasteryFilter = ref<KnMasteryLevel | null>(null);
const activeClusterId = ref<number | null>(null);
const mobileLegendOpen = ref(false);
let cy: cytoscape.Core | null = null;

const hasData = computed(() => !!props.graph && props.graph.nodes.length > 0);

const legendItems: Array<{ key: KnMasteryLevel; label: string; color: string }> = [
  { key: 'mastered', label: 'Đã nắm', color: '#10b981' },
  { key: 'strong', label: 'Khá vững', color: '#3b82f6' },
  { key: 'learning', label: 'Đang học', color: '#f59e0b' },
  { key: 'weak', label: 'Yếu (hay quên)', color: '#ef4444' },
  { key: 'new', label: 'Mới', color: '#94a3b8' },
];

const masteryCounts = computed(() => {
  const counts: Record<string, number> = { new: 0, learning: 0, weak: 0, strong: 0, mastered: 0 };
  for (const n of props.graph?.nodes || []) {
    counts[n.mastery_level] = (counts[n.mastery_level] || 0) + 1;
  }
  return counts;
});

const labelButtonText = computed(() => {
  if (labelMode.value === 'smart') return 'Nhãn: Thông minh';
  if (labelMode.value === 'all') return 'Nhãn: Tất cả';
  return 'Nhãn: Tắt';
});

const relatedCards = computed(() => {
  if (!props.graph || !selectedNode.value) return [];
  const node = selectedNode.value;
  const graph = props.graph;
  const nodeById = new Map<number, KnNode>(graph.nodes.map((n) => [n.id, n]));
  const related = graph.edges
    .filter((e) => e.source === node.id || e.target === node.id)
    .map((e) => {
      const otherId = e.source === node.id ? e.target : e.source;
      const other = nodeById.get(otherId);
      return other
        ? {
            id: other.id,
            label: other.label,
            mastery_level: other.mastery_level,
            similarity: e.similarity,
          }
        : null;
    })
    .filter(Boolean) as Array<{
    id: number;
    label: string;
    mastery_level: KnMasteryLevel;
    similarity: number;
  }>;

  return related.sort((a, b) => b.similarity - a.similarity);
});

function masteryColor(level: KnMasteryLevel): string {
  switch (level) {
    case 'new': return '#94a3b8';
    case 'learning': return '#f59e0b';
    case 'weak': return '#ef4444';
    case 'strong': return '#3b82f6';
    case 'mastered': return '#10b981';
    default: return '#94a3b8';
  }
}

function masteryLabel(level: KnMasteryLevel): string {
  switch (level) {
    case 'new': return 'Thẻ mới';
    case 'learning': return 'Đang học';
    case 'weak': return 'Yếu';
    case 'strong': return 'Khá vững';
    case 'mastered': return 'Đã nắm';
    default: return level;
  }
}

function computeSeededPositions(nodes: KnNode[]): Map<string, { x: number; y: number }> {
  // Pack semantic clusters cleanly into a dense 2D spiral around (0, 0) (no giant hollow ring!)
  const byCluster = new Map<number, KnNode[]>();
  for (const n of nodes) {
    const cid = n.cluster_id ?? 0;
    if (!byCluster.has(cid)) byCluster.set(cid, []);
    byCluster.get(cid)!.push(n);
  }
  const clusterIds = Array.from(byCluster.keys()).sort((a, b) => {
    const diff = (byCluster.get(b)?.length || 0) - (byCluster.get(a)?.length || 0);
    return diff !== 0 ? diff : a - b;
  });

  const mainClusters = clusterIds.filter((cid) => (byCluster.get(cid)?.length || 0) > 1);
  const singletons = clusterIds.filter((cid) => (byCluster.get(cid)?.length || 0) <= 1);
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));
  const positions = new Map<string, { x: number; y: number }>();

  const placed: Array<{ x: number; y: number; r: number }> = [];
  let maxY = 0;

  mainClusters.forEach((cid, cIdx) => {
    const members = byCluster.get(cid)!;
    const localRadius = Math.max(36, Math.sqrt(members.length) * 26);

    let cx = 0;
    let cyPos = 0;
    if (cIdx > 0) {
      const baseAngle = cIdx * goldenAngle;
      let dist = localRadius + 55;
      for (let step = 0; step < 240; step++) {
        const ang = baseAngle + step * 0.22;
        const candX = Math.cos(ang) * dist * 1.25;
        const candY = Math.sin(ang) * dist * 0.92;
        const collides = placed.some(
          (p) => Math.hypot(candX - p.x, candY - p.y) < p.r + localRadius + 36
        );
        if (!collides) {
          cx = candX;
          cyPos = candY;
          break;
        }
        dist += 16;
      }
    }
    placed.push({ x: cx, y: cyPos, r: localRadius });
    maxY = Math.max(maxY, cyPos + localRadius);

    members.forEach((m, mIdx) => {
      const mAngle = mIdx * goldenAngle;
      const r = localRadius * Math.sqrt((mIdx + 0.5) / Math.max(1, members.length));
      positions.set(String(m.id), {
        x: cx + Math.cos(mAngle) * r,
        y: cyPos + Math.sin(mAngle) * r,
      });
    });
  });

  // Pack singleton nodes cleanly into a compact horizontal grid right below the main clusters
  if (singletons.length > 0) {
    const cols = Math.max(8, Math.ceil(Math.sqrt(singletons.length * 2.4)));
    const spacing = 34;
    const startX = -((cols - 1) * spacing) / 2;
    const startY = placed.length > 0 ? maxY + 64 : -((Math.ceil(singletons.length / cols) - 1) * spacing) / 2;

    singletons.forEach((cid, idx) => {
      const m = byCluster.get(cid)![0];
      const row = Math.floor(idx / cols);
      const col = idx % cols;
      positions.set(String(m.id), {
        x: startX + col * spacing,
        y: startY + row * spacing,
      });
    });
  }
  return positions;
}

function stripArrowMeaning(raw: string): string {
  const trimmed = (raw || '').trim();
  const arrowIdx = trimmed.indexOf('=>');
  return arrowIdx !== -1 ? trimmed.slice(0, arrowIdx).trim() || trimmed : trimmed;
}

function compactNodeLabel(raw: string): string {
  const clean = stripArrowMeaning(raw);
  if (clean.length <= 22) return clean;
  return `${clean.slice(0, 21).trimEnd()}…`;
}

function applyLabelVisibility() {
  if (!cy) return;
  const mode = labelMode.value;
  const isCompactScope = (props.graph?.nodes.length || 0) <= 75;
  cy.batch(() => {
    const nodes = cy!.nodes();
    nodes.removeClass('labels-off labels-all');
    if (mode === 'off') {
      nodes.addClass('labels-off');
    } else if (mode === 'all' || isCompactScope) {
      nodes.addClass('labels-all');
    }
  });
}

function highlightNeighborhood(nodeId: string) {
  if (!cy) return;
  const target = cy.getElementById(nodeId);
  if (!target || target.empty()) return;
  cy.elements().addClass('dimmed').removeClass('highlighted');
  const hood = target.closedNeighborhood();
  hood.removeClass('dimmed').addClass('highlighted');
  applyLabelVisibility();
}

function clearHighlight() {
  if (!cy) return;
  cy.elements().removeClass('dimmed highlighted');
  applyLabelVisibility();
}

function clearSelection() {
  selectedNode.value = null;
  activeClusterId.value = null;
  activeMasteryFilter.value = null;
  clearHighlight();
  emit('select-node', null);
  emit('clear-cluster');
}

function resetFilters() {
  clearSelection();
  fitGraph();
}

function toggleMasteryFilter(level: KnMasteryLevel) {
  if (!cy) return;
  selectedNode.value = null;
  activeClusterId.value = null;
  emit('select-node', null);
  emit('clear-cluster');

  if (activeMasteryFilter.value === level) {
    activeMasteryFilter.value = null;
    clearHighlight();
    return;
  }
  activeMasteryFilter.value = level;
  cy.elements().addClass('dimmed').removeClass('highlighted');
  const matching = cy.nodes().filter((n) => n.data('mastery') === level);
  matching.removeClass('dimmed').addClass('highlighted');
  matching.connectedEdges().forEach((e) => {
    if (!e.source().hasClass('dimmed') && !e.target().hasClass('dimmed')) {
      e.removeClass('dimmed');
    }
  });
  applyLabelVisibility();
}

function focusCluster(clusterId: number | null) {
  if (!cy) return;
  selectedNode.value = null;
  activeMasteryFilter.value = null;
  emit('select-node', null);

  if (clusterId === null || activeClusterId.value === clusterId) {
    activeClusterId.value = null;
    clearHighlight();
    fitGraph();
    return;
  }
  activeClusterId.value = clusterId;
  cy.elements().addClass('dimmed').removeClass('highlighted');
  const clusterNodes = cy.nodes().filter((n) => Number(n.data('cluster')) === clusterId);
  clusterNodes.removeClass('dimmed').addClass('highlighted');
  clusterNodes.edgesWith(clusterNodes).removeClass('dimmed').addClass('highlighted');
  applyLabelVisibility();
  if (!clusterNodes.empty()) {
    cy.animate({ fit: { eles: clusterNodes, padding: 64 }, duration: 360 });
  }
}

function focusNode(id: number) {
  const node = props.graph?.nodes.find((n) => n.id === id) || null;
  if (!node || !cy) return;
  selectedNode.value = node;
  highlightNeighborhood(String(id));
  const ele = cy.getElementById(String(id));
  if (!ele.empty()) {
    cy.animate({ center: { eles: ele }, duration: 280 });
  }
}

function focusPair(fromId: number, toId: number) {
  if (!cy) return;
  const toNode = props.graph?.nodes.find((n) => n.id === toId) || null;
  selectedNode.value = toNode;
  activeMasteryFilter.value = null;

  cy.elements().addClass('dimmed').removeClass('highlighted');
  const fromEle = cy.getElementById(String(fromId));
  const toEle = cy.getElementById(String(toId));
  const pairEles = fromEle.union(toEle);
  if (pairEles.empty()) return;

  pairEles.removeClass('dimmed').addClass('highlighted');
  const betweenEdges = fromEle.edgesWith(toEle);
  if (!betweenEdges.empty()) {
    betweenEdges.removeClass('dimmed').addClass('highlighted');
  } else {
    // Also light up shared neighborhood if direct pruned edge wasn't rendered
    toEle.closedNeighborhood().removeClass('dimmed').addClass('highlighted');
  }
  emit('select-node', toNode);
  applyLabelVisibility();
  cy.fit(pairEles, 100);
  if (cy.zoom() > 1.1) {
    cy.zoom({ level: 1.1, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
    cy.center(pairEles);
  }
}

defineExpose({ focusNode, focusPair, clearSelection });

function zoomIn() {
  if (cy) cy.zoom({ level: cy.zoom() * 1.25, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
}

function zoomOut() {
  if (cy) cy.zoom({ level: cy.zoom() * 0.8, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
}

function computeCollisionFreeLayout(
  nodes: KnNode[],
  edges: Array<{ source: number; target: number; similarity: number }>
): Map<string, { x: number; y: number }> {
  const n = nodes.length;
  const rx = Math.max(360, Math.sqrt(n) * 112);
  const ry = Math.max(230, rx * 0.66);
  const goldenAngle = Math.PI * (3 - Math.sqrt(5));

  // Place studied / high-degree nodes closer to center, new nodes toward outer ellipse
  const ordered = [...nodes].sort((a, b) => {
    const aActive = a.mastery_level === 'new' ? 0 : 1;
    const bActive = b.mastery_level === 'new' ? 0 : 1;
    if (aActive !== bActive) return bActive - aActive;
    return (b.degree || 0) - (a.degree || 0);
  });

  const posMap = new Map<number, { x: number; y: number }>();
  ordered.forEach((node, idx) => {
    const t = Math.sqrt((idx + 0.6) / Math.max(1, n));
    const angle = idx * goldenAngle;
    posMap.set(node.id, {
      x: Math.cos(angle) * rx * t,
      y: Math.sin(angle) * ry * t,
    });
  });

  // Relax along edges while strictly enforcing non-overlapping label boxes
  const minW = 164;
  const minH = 74;
  const nodeIds = ordered.map((node) => node.id);

  for (let iter = 0; iter < 160; iter++) {
    // 1. Gentle spring attraction along edges
    for (const e of edges) {
      const p1 = posMap.get(e.source);
      const p2 = posMap.get(e.target);
      if (!p1 || !p2) continue;
      const dx = p2.x - p1.x;
      const dy = p2.y - p1.y;
      const dist = Math.hypot(dx, dy) || 1;
      const desired = 195;
      if (dist > desired) {
        const pull = ((dist - desired) / dist) * 0.035;
        p1.x += dx * pull;
        p1.y += dy * pull;
        p2.x -= dx * pull;
        p2.y -= dy * pull;
      }
    }

    // 2. Hard bounding-box separation so neither circles nor label pills ever overlap
    for (let i = 0; i < nodeIds.length; i++) {
      const p1 = posMap.get(nodeIds[i])!;
      for (let j = i + 1; j < nodeIds.length; j++) {
        const p2 = posMap.get(nodeIds[j])!;
        const dx = p2.x - p1.x;
        const dy = p2.y - p1.y;
        const overlapX = minW - Math.abs(dx);
        const overlapY = minH - Math.abs(dy);
        if (overlapX > 0 && overlapY > 0) {
          if (overlapX * 0.55 < overlapY) {
            const push = (overlapX * 0.52) * (dx >= 0 ? 1 : -1);
            p1.x -= push;
            p2.x += push;
          } else {
            const push = (overlapY * 0.52) * (dy >= 0 ? 1 : -1);
            p1.y -= push;
            p2.y += push;
          }
        }
      }
    }
  }

  const out = new Map<string, { x: number; y: number }>();
  for (const [id, p] of posMap.entries()) {
    out.set(String(id), p);
  }
  return out;
}

function fitGraph() {
  if (!cy) return;
  cy.fit(undefined, 48);
  if ((props.graph?.nodes.length || 0) <= 75 && cy.zoom() > 1.05) {
    cy.zoom({ level: 1.05, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
    cy.center();
  }
}

function cycleLabelMode() {
  if (labelMode.value === 'smart') labelMode.value = 'all';
  else if (labelMode.value === 'all') labelMode.value = 'off';
  else labelMode.value = 'smart';
  applyLabelVisibility();
}

function renderGraph(graph: KnGraph) {
  if (!cyContainer.value) return;
  if (cy) {
    cy.destroy();
    cy = null;
  }
  selectedNode.value = null;
  activeClusterId.value = null;
  activeMasteryFilter.value = null;

  // Pick highest-degree node in each multi-node cluster as its clean representative hub label
  const hubByCluster = new Map<number, KnNode>();
  const clusterSizes = new Map<number, number>();
  for (const node of graph.nodes) {
    clusterSizes.set(node.cluster_id, (clusterSizes.get(node.cluster_id) || 0) + 1);
    const curr = hubByCluster.get(node.cluster_id);
    if (!curr || (node.degree || 0) > (curr.degree || 0)) {
      hubByCluster.set(node.cluster_id, node);
    }
  }
  const hubIds = new Set<number>();
  for (const [cid, hub] of hubByCluster.entries()) {
    if ((clusterSizes.get(cid) || 0) >= 3) hubIds.add(hub.id);
  }

  const isFocusedScope = graph.nodes.length <= 75;
  const maxEdgesPerNode = isFocusedScope ? 3 : 2;
  const sortedEdges = [...graph.edges].sort((a, b) => b.similarity - a.similarity);
  const edgeDegree = new Map<number, number>();
  const displayEdges = sortedEdges.filter((edge) => {
    const dS = edgeDegree.get(edge.source) || 0;
    const dT = edgeDegree.get(edge.target) || 0;
    if (dS >= maxEdgesPerNode && dT >= maxEdgesPerNode) return false;
    edgeDegree.set(edge.source, dS + 1);
    edgeDegree.set(edge.target, dT + 1);
    return true;
  });

  const seeded = isFocusedScope
    ? computeCollisionFreeLayout(graph.nodes, displayEdges)
    : computeSeededPositions(graph.nodes);
  const elements: cytoscape.ElementDefinition[] = [];

  for (const node of graph.nodes) {
    const baseSize = isFocusedScope ? 14 : 10;
    const scale = isFocusedScope ? 2.0 : 2.5;
    const size = Math.round(baseSize + Math.min(8, Math.sqrt(node.degree || 0) * scale));
    elements.push({
      group: 'nodes',
      data: {
        id: String(node.id),
        label: compactNodeLabel(node.label),
        fullLabel: node.label,
        mastery: node.mastery_level,
        cluster: node.cluster_id,
        degree: node.degree,
        nodeSize: size,
      },
      classes: hubIds.has(node.id) ? 'cluster-hub' : '',
      position: seeded.get(String(node.id)) || { x: 0, y: 0 },
    });
  }

  for (const edge of displayEdges) {
    elements.push({
      group: 'edges',
      data: {
        id: `e-${edge.source}-${edge.target}`,
        source: String(edge.source),
        target: String(edge.target),
        similarity: edge.similarity,
        simLabel: edge.similarity.toFixed(2),
      },
    });
  }

  cy = cytoscape({
    container: cyContainer.value,
    elements,
    minZoom: 0.05,
    maxZoom: 3.5,
    pixelRatio: 1,
    textureOnViewport: true,
    hideEdgesOnViewport: !isFocusedScope,
    motionBlur: false,
    layout: {
      name: 'preset',
      fit: true,
      padding: isFocusedScope ? 56 : 42,
    } as any,
    style: [
      {
        selector: 'node',
        style: {
          'background-color': '#94a3b8',
          'label': 'data(label)',
          'color': '#0f172a',
          'font-size': isFocusedScope ? '10.5px' : '9.5px',
          'font-weight': 600,
          'text-valign': 'bottom',
          'text-margin-y': 5,
          'text-max-width': '118px',
          'text-wrap': 'ellipsis',
          'text-outline-color': '#f8fafc',
          'text-outline-width': 2.5,
          'min-zoomed-font-size': isFocusedScope ? 0 : 12,
          'width': 'data(nodeSize)',
          'height': 'data(nodeSize)',
          'border-width': 2,
          'border-color': '#ffffff',
          'overlay-opacity': 0,
        },
      },
      {
        selector: 'node.labels-all',
        style: {
          'min-zoomed-font-size': 0,
          'text-opacity': 1,
        },
      },
      {
        selector: 'node.labels-off',
        style: {
          'text-opacity': 0,
        },
      },
      {
        selector: 'node.cluster-hub',
        style: {
          'font-size': '11px',
          'font-weight': 700,
          'min-zoomed-font-size': 0,
          'border-width': 2.5,
          'border-color': '#e0e7ff',
          'z-index': 15,
        },
      },
      {
        selector: 'edge',
        style: {
          'width': isFocusedScope ? 1.4 : 1,
          'line-color': isFocusedScope ? '#94a3b8' : '#cbd5e1',
          'curve-style': 'straight',
          'opacity': isFocusedScope ? 0.45 : 0.32,
        },
      },
      {
        selector: '.dimmed',
        style: {
          'opacity': 0.12,
        },
      },
      {
        selector: 'edge.highlighted',
        style: {
          'line-color': '#4f46e5',
          'opacity': 0.92,
          'width': 2.4,
          'label': 'data(simLabel)',
          'font-size': '9px',
          'font-weight': 700,
          'color': '#3730a3',
          'text-outline-color': '#eef2ff',
          'text-outline-width': 2.5,
          'z-index': 20,
        },
      },
      {
        selector: 'node.highlighted, node.hovered',
        style: {
          'opacity': 1,
          'text-opacity': 1,
          'min-zoomed-font-size': 0,
          'border-width': 2.5,
          'border-color': '#1e1b4b',
          'z-index': 25,
        },
      },
      {
        selector: 'node:selected',
        style: {
          'opacity': 1,
          'text-opacity': 1,
          'min-zoomed-font-size': 0,
          'border-width': 3.5,
          'border-color': '#4338ca',
          'z-index': 30,
        },
      },
    ],
  });

  cy.nodes().forEach((node) => {
    const level = node.data('mastery') as KnMasteryLevel;
    node.style('background-color', masteryColor(level));
  });

  if (isFocusedScope && cy.zoom() > 1.05) {
    cy.zoom({ level: 1.05, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
    cy.center();
  }

  applyLabelVisibility();

  cy.on('mouseover', 'node', (event) => {
    event.target.addClass('hovered');
    if (cyContainer.value) cyContainer.value.style.cursor = 'pointer';
  });
  cy.on('mouseout', 'node', (event) => {
    event.target.removeClass('hovered');
    if (cyContainer.value) cyContainer.value.style.cursor = 'grab';
  });

  cy.on('tap', 'node', (event) => {
    const id = Number(event.target.id());
    const node = props.graph?.nodes.find((n) => n.id === id) || null;
    selectedNode.value = node;
    activeClusterId.value = null;
    activeMasteryFilter.value = null;
    highlightNeighborhood(String(id));
    emit('select-node', node);
    emit('clear-cluster');
  });

  cy.on('tap', (event) => {
    if (event.target === cy) {
      clearSelection();
    }
  });
}

watch(
  () => props.selectedClusterId,
  () => {
    // Subgraph switching is driven by displayedGraph prop from parent view
  }
);

onMounted(() => {
  if (props.graph && props.graph.nodes.length) renderGraph(props.graph);
});

watch(
  () => props.graph,
  (graph) => {
    if (graph && graph.nodes.length) {
      renderGraph(graph);
      return;
    }
    if (cy) {
      cy.destroy();
      cy = null;
    }
  },
  { immediate: true }
);

onBeforeUnmount(() => {
  if (cy) {
    cy.destroy();
    cy = null;
  }
});
</script>
