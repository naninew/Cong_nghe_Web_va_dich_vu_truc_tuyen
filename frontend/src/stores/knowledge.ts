import { defineStore } from 'pinia';
import { ref } from 'vue';
import api from '../api/client';
import type { KnAnalysis, KnEligibility, KnGraph, KnJobStatus } from '../types';

export const useKnowledgeStore = defineStore('knowledge', () => {
  const graph = ref<KnGraph | null>(null);
  const analysis = ref<KnAnalysis | null>(null);
  const eligibility = ref<KnEligibility | null>(null);
  const job = ref<KnJobStatus | null>(null);

  const isLoadingGraph = ref(false);
  const isLoadingAnalysis = ref(false);
  const isBuilding = ref(false);
  const error = ref('');

  let pollTimer: any = null;

  async function fetchEligibility(deckId: number) {
    try {
      const res = await api.get(`/knowledge-network/decks/${deckId}/eligibility`);
      eligibility.value = res.data;
      return res.data as KnEligibility;
    } catch (err: any) {
      error.value = err.response?.data?.detail || 'Không thể kiểm tra bộ thẻ.';
      return null;
    }
  }

  async function fetchGraph(deckId: number) {
    isLoadingGraph.value = true;
    error.value = '';
    try {
      const res = await api.get(`/knowledge-network/decks/${deckId}/graph`);
      graph.value = res.data;
      return res.data as KnGraph;
    } catch (err: any) {
      error.value = err.response?.data?.detail || 'Không thể tải mạng tri thức.';
      graph.value = null;
      return null;
    } finally {
      isLoadingGraph.value = false;
    }
  }

  async function fetchAnalysis(deckId: number) {
    isLoadingAnalysis.value = true;
    try {
      const res = await api.get(`/knowledge-network/decks/${deckId}/analysis`);
      analysis.value = res.data;
      return res.data as KnAnalysis;
    } catch (err: any) {
      error.value = err.response?.data?.detail || 'Không thể phân tích mạng tri thức.';
      analysis.value = null;
      return null;
    } finally {
      isLoadingAnalysis.value = false;
    }
  }

  /**
   * Start a build job and poll it until it completes or fails.
   */
  async function buildNetwork(deckId: number) {
    isBuilding.value = true;
    error.value = '';
    job.value = null;

    try {
      const res = await api.post(`/knowledge-network/decks/${deckId}/build`);
      const jobId = res.data.job_id;
      await pollJob(jobId, deckId);
    } catch (err: any) {
      error.value =
        err.response?.data?.detail ||
        'Không thể khởi động xây dựng mạng tri thức. Hãy kiểm tra mô hình embedding.';
      isBuilding.value = false;
    }
  }

  async function pollJob(jobId: string, deckId: number) {
    return new Promise<void>((resolve) => {
      const tick = async () => {
        try {
          const res = await api.get(`/knowledge-network/jobs/${jobId}`);
          job.value = res.data;

          if (res.data.status === 'completed') {
            clearInterval(pollTimer);
            pollTimer = null;
            isBuilding.value = false;
            await Promise.all([fetchGraph(deckId), fetchAnalysis(deckId)]);
            resolve();
          } else if (res.data.status === 'failed') {
            clearInterval(pollTimer);
            pollTimer = null;
            isBuilding.value = false;
            error.value = res.data.error_message || 'Xây dựng mạng tri thức thất bại.';
            resolve();
          }
        } catch (err: any) {
          clearInterval(pollTimer);
          pollTimer = null;
          isBuilding.value = false;
          error.value = err.response?.data?.detail || 'Lỗi khi theo dõi tiến trình.';
          resolve();
        }
      };

      if (pollTimer) clearInterval(pollTimer);
      pollTimer = setInterval(tick, 1000);
      tick();
    });
  }

  function stopPolling() {
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
    isBuilding.value = false;
  }

  function reset() {
    stopPolling();
    graph.value = null;
    analysis.value = null;
    eligibility.value = null;
    job.value = null;
    error.value = '';
  }

  return {
    graph,
    analysis,
    eligibility,
    job,
    isLoadingGraph,
    isLoadingAnalysis,
    isBuilding,
    error,
    fetchEligibility,
    fetchGraph,
    fetchAnalysis,
    buildNetwork,
    stopPolling,
    reset,
  };
});
