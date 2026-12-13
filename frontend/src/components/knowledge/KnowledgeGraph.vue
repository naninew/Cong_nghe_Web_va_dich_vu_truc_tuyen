<template>
  <div class="relative w-full h-full rounded-2xl overflow-hidden border border-outline-variant/25 bg-surface-container-lowest">
    <!-- Graph canvas -->
    <div ref="cyContainer" class="w-full h-full"></div>

    <!-- Top-left graph toolbar -->
    <div v-if="hasData" class="absolute top-3 left-3 flex items-center gap-1.5 z-10">
      <button
        type="button"
        @click="zoomIn"
        class="p-1.5 rounded-lg bg-surface-container-lowest/90 border border-outline-variant/25 text-on-surface hover:bg-surface-container shadow-sm"
        title="Phóng to"
      >
        <span class="material-symbols-outlined text-base">add</span>
      </button>
      <button
        type="button"
        @click="zoomOut"
        class="p-1.5 rounded-lg bg-surface-container-lowest/90 border border-outline-variant/25 text-on-surface hover:bg-surface-container shadow-sm"
        title="Thu nhỏ"
      >
        <span class="material-symbols-outlined text-base">remove</span>
      </button>
      <button
        type="button"
        @click="fitGraph"
        class="px-2.5 py-1.5 rounded-lg bg-surface-container-lowest/90 border border-outline-variant/25 text-[11px] font-bold text-on-surface hover:bg-surface-container shadow-sm flex items-center gap-1"
        title="Căn vừa màn hình"
      >
        <span class="material-symbols-outlined text-sm">fit_screen</span>
        <span>Căn khung</span>
      </button>
      <button
        type="button"
        @click="toggleLabels"
        class="px-2.5 py-1.5 rounded-lg bg-surface-container-lowest/90 border border-outline-variant/25 text-[11px] font-bold text-on-surface hover:bg-surface-container shadow-sm"
      >
        {{ showLabels ? 'Ẩn nhãn' : 'Hiện nhãn' }}
      </button>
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
      class="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-surface-container-lowest/85 backdrop-blur-sm"
    >
      <span class="material-symbols-outlined animate-spin text-3xl text-primary">progress_activity</span>
      <p class="text-xs font-semibold text-on-surface-variant">Đang dựng đồ thị phân cụm...</p>
    </div>

    <!-- Legend -->
    <div
      v-if="hasData"
      class="absolute bottom-3 left-3 flex flex-col gap-1.5 px-3 py-2.5 rounded-xl bg-surface-container-lowest/90 border border-outline-variant/20 backdrop-blur-sm pointer-events-none"
    >
      <span class="text-[10px] font-bold uppercase tracking-wider text-outline">Mức ghi nhớ</span>
      <div class="flex items-center gap-2">
        <span class="w-2.5 h-2.5 rounded-full" style="background:#94a3b8"></span>
        <span class="text-[11px] text-on-surface-variant">Mới</span>
      </div>
      <div class="flex items-center gap-2">
        <span class="w-2.5 h-2.5 rounded-full" style="background:#f59e0b"></span>
        <span class="text-[11px] text-on-surface-variant">Đang học</span>
      </div>
      <div class="flex items-center gap-2">
        <span class="w-2.5 h-2.5 rounded-full" style="background:#ef4444"></span>
        <span class="text-[11px] text-on-surface-variant">Yếu (nhiều lần quên)</span>
      </div>
      <div class="flex items-center gap-2">
        <span class="w-2.5 h-2.5 rounded-full" style="background:#3b82f6"></span>
        <span class="text-[11px] text-on-surface-variant">Khá vững</span>
      </div>
      <div class="flex items-center gap-2">
        <span class="w-2.5 h-2.5 rounded-full" style="background:#10b981"></span>
        <span class="text-[11px] text-on-surface-variant">Đã nắm</span>
      </div>
    </div>

    <!-- Selected node panel -->
    <div
      v-if="selectedNode"
      class="absolute top-3 right-3 w-64 max-h-[calc(100%-1.5rem)] overflow-y-auto p-3.5 rounded-xl bg-surface-container-lowest/95 border border-outline-variant/25 backdrop-blur-sm shadow-lg"
    >
      <div class="flex items-start justify-between gap-2 pb-2 mb-2 border-b border-surface-container-high/40">
        <div class="min-w-0">
          <p class="text-xs font-bold text-on-surface truncate" :title="selectedNode.label">
            {{ selectedNode.label }}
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
          class="flex items-center justify-between gap-2 px-2 py-1.5 rounded-lg bg-surface-container-low hover:bg-surface-container cursor-pointer transition-colors"
        >
          <span class="text-[11px] text-on-surface truncate">{{ rel.label }}</span>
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
  }>(),
  {
    loading: false,
  }
);

const emit = defineEmits<{
  (e: 'select-node', node: KnNode | null): void;
}>();

const cyContainer = ref<HTMLElement | null>(null);
const selectedNode = ref<KnNode | null>(null);
const showLabels = ref(true);
let cy: cytoscape.Core | null = null;

const hasData = computed(() => !!props.graph && props.graph.nodes.length > 0);

const relatedCards = computed(() => {
  if (!props.graph || !selectedNode.value) return [];
  const node = selectedNode.value;
  const graph = props.graph;
  const related = graph.edges
    .filter((e) => e.source === node.id || e.target === node.id)
    .map((e) => {
      const otherId = e.source === node.id ? e.target : e.source;
      const other = graph.nodes.find((n) => n.id === otherId);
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
  // Place each semantic cluster around a wide outer ring so clusters spread out cleanly
  const byCluster = new Map<number, KnNode[]>();
  for (const n of nodes) {
    const cid = n.cluster_id ?? 0;
    if (!byCluster.has(cid)) byCluster.set(cid, []);
    byCluster.get(cid)!.push(n);
  }
  const clusterIds = Array.from(byCluster.keys()).sort((a, b) => a - b);
  const numClusters = Math.max(1, clusterIds.length);
  const ringRadius = Math.max(320, numClusters * 55);

  const positions = new Map<string, { x: number; y: number }>();
  clusterIds.forEach((cid, cIdx) => {
    const members = byCluster.get(cid)!;
    const angle = (2 * Math.PI * cIdx) / numClusters;
    const cx = numClusters === 1 ? 0 : Math.cos(angle) * ringRadius;
    const cyPos = numClusters === 1 ? 0 : Math.sin(angle) * ringRadius;
    const localRadius = Math.max(40, Math.sqrt(members.length) * 38);

    members.forEach((m, mIdx) => {
      const mAngle = (2 * Math.PI * mIdx) / Math.max(1, members.length);
      const r = localRadius * (0.4 + 0.6 * ((mIdx % 3) / 2));
      positions.set(String(m.id), {
        x: cx + Math.cos(mAngle) * r,
        y: cyPos + Math.sin(mAngle) * r,
      });
    });
  });
  return positions;
}

function highlightNeighborhood(nodeId: string) {
  if (!cy) return;
  const target = cy.getElementById(nodeId);
  if (!target || target.empty()) return;
  cy.elements().addClass('dimmed');
  const hood = target.closedNeighborhood();
  hood.removeClass('dimmed').addClass('highlighted');
}

function clearHighlight() {
  if (!cy) return;
  cy.elements().removeClass('dimmed highlighted');
}

function clearSelection() {
  selectedNode.value = null;
  clearHighlight();
  emit('select-node', null);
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

function zoomIn() {
  if (cy) cy.zoom({ level: cy.zoom() * 1.25, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
}

function zoomOut() {
  if (cy) cy.zoom({ level: cy.zoom() * 0.8, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
}

function fitGraph() {
  if (cy) cy.fit(undefined, 36);
}

function toggleLabels() {
  showLabels.value = !showLabels.value;
  if (cy) {
    cy.nodes().style('text-opacity', showLabels.value ? 1 : 0);
  }
}

function renderGraph(graph: KnGraph) {
  if (!cyContainer.value) return;
  if (cy) {
    cy.destroy();
    cy = null;
  }

  const seeded = computeSeededPositions(graph.nodes);
  const elements: cytoscape.ElementDefinition[] = [];

  for (const node of graph.nodes) {
    const size = Math.round(14 + Math.min(14, Math.sqrt(node.degree || 0) * 4.5));
    elements.push({
      group: 'nodes',
      data: {
        id: String(node.id),
        label: node.label,
        mastery: node.mastery_level,
        cluster: node.cluster_id,
        degree: node.degree,
        nodeSize: size,
      },
      position: seeded.get(String(node.id)) || { x: 0, y: 0 },
    });
  }

  for (const edge of graph.edges) {
    elements.push({
      group: 'edges',
      data: {
        id: `e-${edge.source}-${edge.target}`,
        source: String(edge.source),
        target: String(edge.target),
        similarity: edge.similarity,
      },
    });
  }

  cy = cytoscape({
    container: cyContainer.value,
    elements,
    minZoom: 0.15,
    maxZoom: 3.5,
    layout: {
      name: 'cose',
      animate: false,
      randomize: false,
      nodeRepulsion: 240000,
      idealEdgeLength: 140,
      edgeElasticity: 0.25,
      gravity: 0.08,
      nodeOverlap: 32,
      componentSpacing: 130,
      numIter: 800,
      padding: 40,
    } as any,
    style: [
      {
        selector: 'node',
        style: {
          'background-color': '#94a3b8',
          'label': 'data(label)',
          'color': '#1e293b',
          'font-size': '9px',
          'font-weight': 600,
          'text-valign': 'bottom',
          'text-margin-y': 5,
          'text-max-width': '90px',
          'text-wrap': 'ellipsis',
          'text-background-color': '#ffffff',
          'text-background-opacity': 0.78,
          'text-background-padding': '2px',
          'text-background-shape': 'roundrectangle',
          'width': 'data(nodeSize)',
          'height': 'data(nodeSize)',
          'border-width': 2,
          'border-color': '#ffffff',
          'overlay-opacity': 0,
        },
      },
      {
        selector: 'edge',
        style: {
          'width': 'mapData(similarity, 0.7, 1, 0.8, 2.2)',
          'line-color': '#94a3b8',
          'curve-style': 'bezier',
          'opacity': 0.24,
        },
      },
      {
        selector: '.dimmed',
        style: {
          'opacity': 0.15,
        },
      },
      {
        selector: 'edge.highlighted',
        style: {
          'line-color': '#3b82f6',
          'opacity': 0.85,
          'width': 2.2,
        },
      },
      {
        selector: 'node.highlighted',
        style: {
          'opacity': 1,
          'border-width': 2.5,
          'border-color': '#1a0f91',
        },
      },
      {
        selector: 'node:selected',
        style: {
          'border-width': 3,
          'border-color': '#1a0f91',
        },
      },
    ],
  });

  cy.nodes().forEach((node) => {
    const level = node.data('mastery') as KnMasteryLevel;
    node.style('background-color', masteryColor(level));
  });

  cy.on('tap', 'node', (event) => {
    const id = Number(event.target.id());
    const node = props.graph?.nodes.find((n) => n.id === id) || null;
    selectedNode.value = node;
    highlightNeighborhood(String(id));
    emit('select-node', node);
  });

  cy.on('tap', (event) => {
    if (event.target === cy) {
      clearSelection();
    }
  });
}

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
