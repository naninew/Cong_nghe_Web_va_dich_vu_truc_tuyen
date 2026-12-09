<template>
  <div class="relative w-full h-full rounded-2xl overflow-hidden border border-outline-variant/25 bg-surface-container-lowest">
    <!-- Graph canvas -->
    <div ref="cyContainer" class="w-full h-full"></div>

    <!-- Empty state -->
    <div
      v-if="!hasData && !loading"
      class="absolute inset-0 flex flex-col items-center justify-center gap-2 text-center px-6"
    >
      <span class="material-symbols-outlined text-4xl text-outline/50">hub</span>
      <p class="text-xs font-semibold text-on-surface-variant">Chưa có dữ liệu mạng tri thức</p>
      <p class="text-[11px] text-outline max-w-xs">
        Bấm "Xây dựng mạng tri thức" để phân tích toàn bộ thẻ trong bộ thẻ này.
      </p>
    </div>

    <!-- Loading overlay -->
    <div
      v-if="loading"
      class="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-surface-container-lowest/85 backdrop-blur-sm"
    >
      <span class="material-symbols-outlined animate-spin text-3xl text-primary">progress_activity</span>
      <p class="text-xs font-semibold text-on-surface-variant">Đang dựng đồ thị...</p>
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
            {{ masteryLabel(selectedNode.mastery_level) }} · {{ selectedNode.degree }} liên kết
          </p>
        </div>
        <button @click="selectedNode = null" class="text-outline hover:text-on-surface shrink-0">
          <span class="material-symbols-outlined text-base">close</span>
        </button>
      </div>

      <p class="text-[10px] font-bold uppercase tracking-wider text-outline mb-1.5">
        Thẻ liên quan
      </p>
      <div v-if="relatedCards.length" class="flex flex-col gap-1">
        <div
          v-for="rel in relatedCards"
          :key="rel.id"
          class="flex items-center justify-between gap-2 px-2 py-1.5 rounded-lg bg-surface-container-low"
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
    case 'new':
      return '#94a3b8';
    case 'learning':
      return '#f59e0b';
    case 'weak':
      return '#ef4444';
    case 'strong':
      return '#3b82f6';
    case 'mastered':
      return '#10b981';
    default:
      return '#94a3b8';
  }
}

function masteryLabel(level: KnMasteryLevel): string {
  switch (level) {
    case 'new':
      return 'Thẻ mới';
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

/**
 * Build the cytoscape instance from the graph payload.
 */
function renderGraph(graph: KnGraph) {
  if (!cyContainer.value) return;

  if (cy) {
    cy.destroy();
    cy = null;
  }

  const elements: cytoscape.ElementDefinition[] = [];

  for (const node of graph.nodes) {
    elements.push({
      group: 'nodes',
      data: {
        id: String(node.id),
        label: node.label,
        mastery: node.mastery_level,
        cluster: node.cluster_id,
        degree: node.degree,
      },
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
    layout: {
      name: 'cose',
      animate: false,
      nodeRepulsion: 6000,
      idealEdgeLength: 90,
      edgeElasticity: 0.45,
      gravity: 0.25,
      numIter: 1000,
    },
    style: [
      {
        selector: 'node',
        style: {
          'background-color': '#94a3b8',
          'label': 'data(label)',
          'color': '#334155',
          'font-size': '8px',
          'text-valign': 'bottom',
          'text-margin-y': 4,
          'text-max-width': '80px',
          'text-wrap': 'ellipsis',
          'width': 'mapData(degree, 0, 10, 16, 46)',
          'height': 'mapData(degree, 0, 10, 16, 46)',
          'border-width': 2,
          'border-color': '#ffffff',
          'overlay-opacity': 0,
        },
      },
      {
        selector: 'edge',
        style: {
          'width': 'mapData(similarity, 0.7, 1, 1, 4)',
          'line-color': '#cbd5e1',
          'target-arrow-color': '#cbd5e1',
          'target-arrow-shape': 'triangle',
          'curve-style': 'bezier',
          'opacity': 0.75,
        },
      },
      {
        selector: 'node:selected',
        style: {
          'border-width': 3,
          'border-color': '#1a0f91',
          'overlay-opacity': 0.1,
        },
      },
      {
        selector: 'node:active',
        style: {
          'overlay-opacity': 0.2,
        },
      },
    ],
  });

  // Colour each node by its mastery level.
  cy.nodes().forEach((node) => {
    const level = node.data('mastery') as KnMasteryLevel;
    node.style('background-color', masteryColor(level));
  });

  cy.on('tap', 'node', (event) => {
    const id = Number(event.target.id());
    const node = props.graph?.nodes.find((n) => n.id === id) || null;
    selectedNode.value = node;
    emit('select-node', node);
  });

  cy.on('tap', (event) => {
    if (event.target === cy) {
      selectedNode.value = null;
      emit('select-node', null);
    }
  });

  cy.on('mouseover', 'node', (event) => {
    event.target.style('border-color', '#1a0f91');
  });

  cy.on('mouseout', 'node', (event) => {
    event.target.style('border-color', '#ffffff');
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
    // The graph became empty (e.g. the deck has no network yet): the old
    // Cytoscape instance would still be drawn on the canvas, so it has to be
    // destroyed explicitly.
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
