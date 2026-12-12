export interface User {
  id: string;
  username?: string | null;
  email: string;
  display_name: string;
  avatar_url?: string | null;
  role: string;
  xp: number;
  streak_days: number;
  daily_goal?: number;
  last_study_date?: string | null;
  created_at?: string;
}

export interface CaptchaChallenge {
  captcha_token: string;
  image_base64: string;
  expires_in: number;
  enabled: boolean;
}

export interface LoginPayload {
  identifier: string;
  password: string;
  captcha_token?: string;
  captcha_code?: string;
}

export interface RegisterPayload {
  username: string;
  email: string;
  password: string;
  display_name?: string;
  captcha_token?: string;
  captcha_code?: string;
}

export interface AuthTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface UserUpdatePayload {
  username?: string;
  display_name?: string;
  avatar_url?: string;
  daily_goal?: number;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
}

export interface DeckCounts {
  new: number;
  learning: number;
  due: number;
}

export interface DeckTree {
  id: number;
  name: string;
  description?: string;
  is_collapsed: boolean;
  total_cards: number;
  counts: DeckCounts;
  children: DeckTree[];
}

export interface CardRenderedView {
  front_html: string;
  back_html: string;
  css: string;
}

export interface CleanCardView {
  term: string;
  phonetic?: string;
  meaning: string;
  examples: string[];
  audio_url?: string | null;
  image_url?: string | null;
  level_tag?: string;
  notes?: string;
}

export interface CardDetail {
  id: number;
  deck_id: number;
  deck_name: string;
  note_id: number;
  ord: number;
  type: number;
  queue: number;
  due: number;
  ivl: number;
  factor: number;
  reps: number;
  lapses: number;
  fields: Record<string, string>;
  tags: string[];
  rendered: CardRenderedView;
  clean_data?: CleanCardView | null;
  next_intervals: {
    again: string;
    hard: string;
    good: string;
    easy: string;
  };
}

export interface CardBrowseItem {
  id: number;
  deck_id: number;
  deck_name: string;
  note_id: number;
  ord: number;
  type: number;
  queue: number;
  state_label: string;
  due: number;
  ivl: number;
  factor: number;
  reps: number;
  lapses: number;
  fields: Record<string, string>;
  tags: string[];
}

export interface CardBrowseResponse {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: CardBrowseItem[];
}

export interface StudyQueue {
  card: CardDetail | null;
  remaining_counts: {
    new: number;
    learning: number;
    due: number;
  };
}

export interface QuizOption {
  key: string;
  label: string;
}

export interface QuizQuestion {
  question_id: string;
  card_id: number;
  prompt: string;
  context_hint?: string;
  audio_file?: string;
  direction?: string;
  options: QuizOption[];
}

export interface QuizAnswerResult {
  is_correct: boolean;
  correct_key: string;
  points_earned: number;
  combo_xp: number;
  current_combo: number;
  explanation: string;
  srs_updated: boolean;
  srs_grade: string;
}

export interface QuizFinalResult {
  session_id: string;
  score: number;
  xp_earned: number;
  total_questions: number;
  correct_count: number;
  accuracy_percent: number;
  duration_seconds: number;
  srs_sync?: boolean;
}

export interface StatsOverview {
  user: {
    name: string;
    email: string;
    avatar_url?: string;
    streak_days: number;
    xp: number;
  };
  daily_goal: {
    completed: number;
    target: number;
  };
  due_count: number;
  total_cards: number;
  mature_cards: number;
  learning_cards: number;
  new_cards: number;
  retention_rate: number | null;
}

// --- Knowledge Network ---
export type KnMasteryLevel = 'new' | 'learning' | 'weak' | 'strong' | 'mastered';

export interface KnNode {
  id: number;
  deck_id: number;
  note_id: number;
  label: string;
  term: string;
  mastery_level: KnMasteryLevel;
  degree: number;
  cluster_id: number;
  reps: number;
  lapses: number;
  ivl: number;
  queue: number;
}

export interface KnEdge {
  source: number;
  target: number;
  similarity: number;
  cluster_id: number;
}

export interface KnCluster {
  id: number;
  size: number;
  avg_similarity: number;
}

export interface KnClusterDetail {
  id: number;
  size: number;
  avg_similarity: number;
  representative: string;
  members: Array<{ id: number; label: string; mastery_level: KnMasteryLevel }>;
}

export interface KnGraphStats {
  total_nodes: number;
  total_edges: number;
  total_clusters: number;
  threshold: number;
  top_k: number;
}

export interface KnGraph {
  deck_id: number;
  nodes: KnNode[];
  edges: KnEdge[];
  clusters: KnCluster[];
  stats: KnGraphStats;
}

export interface KnAnalysis {
  deck_id: number;
  clusters: KnClusterDetail[];
  isolated: Array<{
    id: number;
    label: string;
    mastery_level: KnMasteryLevel;
    cluster_id: number;
  }>;
  weak_hub: Array<{
    id: number;
    label: string;
    degree: number;
    mastery_level: KnMasteryLevel;
    lapses: number;
    cluster_id: number;
  }>;
  summary: {
    total_nodes: number;
    total_edges: number;
    isolated_count: number;
    weak_hub_count: number;
    cluster_count: number;
    largest_cluster: number;
  };
}

export interface KnEligibility {
  deck_id: number;
  total_cards: number;
  embedded_cards: number;
  /** True when this exact deck already has a knowledge network of its own. */
  has_network: boolean;
  has_images: boolean;
  has_text: boolean;
  is_ready: boolean;
  threshold: number;
  top_k: number;
}

export interface KnJobStatus {
  job_id: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress_percent: number;
  stage: string;
  total_cards: number;
  processed_cards: number;
  embedded_cards: number;
  edges_created: number;
  error_message: string | null;
}