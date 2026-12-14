export interface User {
  id: string;
  username?: string | null;
  email?: string | null;
  display_name: string;
  avatar_url?: string;
  role: string;
  xp: number;
  streak_days: number;
  daily_goal?: number;
  preferred_scheduler?: 'fsrs' | 'sm2';
}

export interface DeckCounts {
  new: number;
  learning: number;
  due: number;
}

export interface DeckGoalSummary {
  new_per_day: number;
  reviews_per_day: number;
  new_done_today: number;
  review_done_today: number;
  extra_new_today: number;
  fsrs_enabled: boolean;
  is_custom_config: boolean;
}

export interface DeckTree {
  id: number;
  name: string;
  description?: string;
  is_collapsed: boolean;
  total_cards: number;
  counts: DeckCounts;
  raw_counts?: DeckCounts;
  daily_goal?: DeckGoalSummary;
  children: DeckTree[];
}

export interface DeckConfig {
  id?: number | null;
  name: string;
  new_per_day: number;
  reviews_per_day: number;
  learning_steps: number[];
  relearning_steps: number[];
  graduating_interval: number;
  easy_interval: number;
  starting_ease: number;
  fsrs_enabled: boolean;
  fsrs_params?: number[] | null;
  desired_retention: number;
  leech_threshold: number;
  leech_action: 'tag' | 'suspend';
}

export interface CardRenderedView {
  front_html: string;
  back_html: string;
  css: string;
}

export interface QuizOption {
  key: string;
  label: string;
  image_url?: string | null;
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
  card_format?: 'standard' | 'mcq';
  mcq_options?: QuizOption[];
  mcq_correct_key?: string | null;
  mcq_explanation?: string;
  extra_fields?: Array<{ name: string; value: string }>;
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
  ai_reason?: {
    related_card_id: number;
    related_label: string;
    similarity: number;
  } | null;
}

export interface CardBrowseItem {
  id: number;
  deck_id: number;
  deck_name: string;
  note_id: number;
  notetype_name: string;
  ord: number;
  type: number;
  queue: number;
  state_key: string;
  state_label: string;
  due: number;
  ivl: number;
  factor: number;
  reps: number;
  lapses: number;
  field_order: string[];
  fields: Record<string, string>;
  field_previews: Record<string, string>;
  tags: string[];
}

export interface CardBrowseResponse {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  common_fields: string[];
  items: CardBrowseItem[];
}

export interface StudyQueue {
  card: CardDetail | null;
  remaining_counts: {
    new: number;
    learning: number;
    due: number;
  };
  raw_new_available: number;
  filter_mode: string;
}

export interface QuizQuestion {
  question_id: string;
  card_id: number;
  prompt: string;
  context_hint?: string;
  image_url?: string | null;
  direction?: string;
  options: QuizOption[];
  is_native_mcq?: boolean;
}

export interface QuizAnswerResult {
  is_correct: boolean;
  correct_key: string;
  points_earned: number;
  xp_gained: number;
  combo_xp: number;
  current_combo: number;
  explanation: string;
  xp_breakdown?: string | null;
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

export interface DailyActivityPoint {
  date: string;
  iso_date: string;
  success: number;
  fail: number;
  total: number;
}

export interface StatsOverview {
  user: {
    name: string;
    username?: string | null;
    email?: string | null;
    avatar_url?: string;
    streak_days: number;
    xp: number;
    preferred_scheduler?: 'fsrs' | 'sm2';
  };
  daily_goal: {
    completed: number;
    target: number;
  };
  due_count: number;
  weak_cards_count: number;
  study_time_today_seconds: number;
  total_cards: number;
  mature_cards: number;
  learning_cards: number;
  new_cards: number;
  retention_rate: number | null;
  daily_activity_14d?: DailyActivityPoint[];
}

// --- Knowledge Network (Mạng tri thức) ---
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
