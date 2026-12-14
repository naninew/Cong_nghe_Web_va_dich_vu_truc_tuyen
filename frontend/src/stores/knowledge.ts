import { defineStore } from 'pinia';
import { ref, shallowRef } from 'vue';
import api from '../api/client';
import type { KnAnalysis, KnEligibility, KnGraph, KnJobStatus } from '../types';

export const useKnowledgeStore = defineStore('knowledge', () => {
  const graph = shallowRef<KnGraph | null>(null);
  const analysis = shallowRef<KnAnalysis | null>(null);
  const eligibility = ref<KnEligibility | null>(null);
  const job = ref<KnJobStatus | null>(null);

  const isLoadingGraph = ref(false);
  const isLoadingAnalysis = ref(false);
  const isBuilding = ref(false);
  const error = ref('');

  let pollTimer: any = null;

  /**
   * Guards against out-of-order responses.
   *
   * Every load gets a fresh token. A response is only applied when its token
   * is still the current one, so a slow request of a deck the user already
   * left can never overwrite the graph of the deck that is on screen.
   */
  let loadToken = 0;

  function isCurrent(token: number): boolean {
    return token === loadToken;
  }

  /**
   * Load everything the knowledge-network view needs for one deck.
   *
   * The store is shared across routes, so the previous deck's graph has to be
   * dropped before loading a new one - otherwise the view would keep drawing
   * the graph of the deck that was visited before (e.g. a parent deck showing
   * its child's network).
   */
  async function loadDeck(deckId: number) {
    // reset() invalidates the in-flight requests of the previous deck.
    reset();
    const token = ++loadToken;

    const eligibility = await fetchEligibility(deckId, token);
    if (!isCurrent(token)) return null;
    if (!eligibility || !eligibility.is_ready) {
      // The deck has never been built: the backend would return an empty
      // graph anyway. Keep the view on its empty state instead of showing a
      // stale network.
      return null;
    }

    await Promise.all([fetchGraph(deckId, token), fetchAnalysis(deckId, token)]);
    return eligibility;
  }

  async function fetchEligibility(deckId: number, token?: number) {
    try {
      const res = await api.get(`/knowledge-network/decks/${deckId}/eligibility`);
      if (token !== undefined && !isCurrent(token)) return null;
      eligibility.value = res.data;
      return res.data as KnEligibility;
    } catch (err: any) {
      if (token !== undefined && !isCurrent(token)) return null;
      error.value = err.response?.data?.detail || 'Không thể kiểm tra bộ thẻ.';
      return null;
    }
  }

  async function fetchGraph(deckId: number, token?: number) {
    isLoadingGraph.value = true;
    error.value = '';
    try {
      const res = await api.get(`/knowledge-network/decks/${deckId}/graph`);
      if (token !== undefined && !isCurrent(token)) return null;
      graph.value = res.data;
      return res.data as KnGraph;
    } catch (err: any) {
      if (token !== undefined && !isCurrent(token)) return null;
      error.value = err.response?.data?.detail || 'Không thể tải mạng tri thức.';
      graph.value = null;
      return null;
    } finally {
      if (token === undefined || isCurrent(token)) {
        isLoadingGraph.value = false;
      }
    }
  }

  async function fetchAnalysis(deckId: number, token?: number) {
    isLoadingAnalysis.value = true;
    try {
      const res = await api.get(`/knowledge-network/decks/${deckId}/analysis`);
      if (token !== undefined && !isCurrent(token)) return null;
      analysis.value = res.data;
      return res.data as KnAnalysis;
    } catch (err: any) {
      if (token !== undefined && !isCurrent(token)) return null;
      error.value = err.response?.data?.detail || 'Không thể phân tích mạng tri thức.';
      analysis.value = null;
      return null;
    } finally {
      if (token === undefined || isCurrent(token)) {
        isLoadingAnalysis.value = false;
      }
    }
  }

  /**
   * Start a build job and poll it until it completes or fails.
   */
  async function buildNetwork(deckId: number) {
    isBuilding.value = true;
    error.value = '';
    job.value = null;

    // The build runs in the background; the token makes sure its result is
    // only applied when the user is still on this deck.
    const token = loadToken;

    try {
      const res = await api.post(`/knowledge-network/decks/${deckId}/build`);
      const jobId = res.data.job_id;
      await pollJob(jobId, deckId, token);
    } catch (err: any) {
      error.value =
        err.response?.data?.detail ||
        'Không thể khởi động xây dựng mạng tri thức. Hãy kiểm tra mô hình embedding.';
      isBuilding.value = false;
    }
  }

  async function pollJob(jobId: string, deckId: number, token: number) {
    return new Promise<void>((resolve) => {
      const tick = async () => {
        try {
          const res = await api.get(`/knowledge-network/jobs/${jobId}`);
          job.value = res.data;

          if (res.data.status === 'completed') {
            clearInterval(pollTimer);
            pollTimer = null;
            isBuilding.value = false;
            if (isCurrent(token)) {
              await Promise.all([fetchGraph(deckId, token), fetchAnalysis(deckId, token)]);
            }
            resolve();
          } else if (res.data.status === 'failed') {
            clearInterval(pollTimer);
            pollTimer = null;
            isBuilding.value = false;
            if (isCurrent(token)) {
              error.value = res.data.error_message || 'Xây dựng mạng tri thức thất bại.';
            }
            resolve();
          }
        } catch (err: any) {
          clearInterval(pollTimer);
          pollTimer = null;
          isBuilding.value = false;
          if (isCurrent(token)) {
            error.value = err.response?.data?.detail || 'Lỗi khi theo dõi tiến trình.';
          }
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
    // Invalidate any in-flight request so its response cannot be applied to
    // the deck that is loaded next.
    loadToken++;
    stopPolling();
    graph.value = null;
    analysis.value = null;
    eligibility.value = null;
    job.value = null;
    error.value = '';
  }

  /**
   * The token of the load that is currently in progress.
   *
   * Callers that fire a request outside of ``loadDeck`` (e.g. the refresh
   * after a build) pass it along so their response is discarded when the
   * user has already moved on to another deck.
   */
  function currentToken(): number {
    return loadToken;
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
    loadDeck,
    buildNetwork,
    stopPolling,
    reset,
    currentToken,
  };
});
