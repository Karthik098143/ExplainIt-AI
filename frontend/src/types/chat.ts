export type ExplanationMode =
  | 'simple'
  | 'detailed'
  | 'examples'
  | 'analogy'
  | 'step_by_step'
  | 'summary';

export type SupportedLanguage =
  | 'English'
  | 'Kannada'
  | 'Hindi'
  | 'Tamil'
  | 'Telugu';

export type UtilityAction =
  | 'summarize'
  | 'simplify'
  | 'key_points'
  | 'more_examples'
  | 'explain_further';

export type FeedbackRating = 'helpful' | 'not_helpful';

export type ThemeMode = 'dark' | 'light';

export interface Message {
  id: number;
  conversation_id: number;
  role: 'user' | 'assistant';
  content: string;
  mode: ExplanationMode;
  language: SupportedLanguage;
  follow_ups: string[];
  feedback_rating: FeedbackRating | null;
  created_at: string;
}

export interface Conversation {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  preview: string | null;
}

export interface ConversationMessagesResponse {
  conversation: Conversation;
  messages: Message[];
}

export interface ChatRequestPayload {
  conversation_id?: number | null;
  message: string;
  mode: ExplanationMode;
  language: SupportedLanguage;
  action?: UtilityAction | null;
  regenerate?: boolean;
  target_message_id?: number | null;
  include_follow_ups?: boolean;
}

export interface ChatResponsePayload {
  conversation: Conversation;
  user_message: Message;
  assistant_message: Message;
  follow_up_questions: string[];
  model_used: string;
}

export interface HealthStatus {
  status: string;
  app_name: string;
  version: string;
  provider: string;
  database_connected: boolean;
  ai_configured: boolean;
  model: string;
  modes: string[];
  languages: string[];
}

export interface ToastItem {
  id: string;
  type: 'success' | 'error' | 'info';
  message: string;
}

export interface UserSettings {
  defaultMode: ExplanationMode;
  defaultLanguage: SupportedLanguage;
  includeFollowUps: boolean;
  compactMessages: boolean;
}

export type PdfSummaryType =
  | 'complete_report'
  | 'simple'
  | 'detailed'
  | 'key_points'
  | 'chapter_wise'
  | 'important_questions'
  | 'important_terms';

export interface DocumentChapter {
  title: string;
  page: number;
}

export interface PageExtractionDetail {
  page_number: number;
  status: 'extracted' | 'ocr_processed' | 'ocr_required' | 'empty' | 'error';
  char_count: number;
  section_title: string | null;
  error_detail: string | null;
}

export interface ExtractionReport {
  total_pages: number;
  pages_extracted: number;
  pages_ocr_processed: number;
  pages_requiring_ocr: number[];
  pages_failed: number[];
  pages_empty: number[];
  total_extracted_chars: number;
  total_chunks: number;
  ocr_engine: string | null;
  warnings: string[];
  page_details: PageExtractionDetail[];
}

export interface SummaryStats {
  total_pages: number;
  total_chunks: number;
  chunks_summarized: number;
  pages_covered: number[];
  page_range_text: string;
  hierarchical_used: boolean;
  batches_processed: number;
}

export interface PdfDocument {
  id: number;
  conversation_id: number;
  original_filename: string;
  file_size: number;
  page_count: number;
  status: string;
  is_scanned: boolean;
  error_message: string | null;
  chapters: DocumentChapter[];
  summaries: Record<string, string>;
  summary_stats: Record<string, SummaryStats>;
  extraction_report: ExtractionReport | null;
  chunk_count: number;
  created_at: string;
}

export interface DocumentUploadResponse {
  document: PdfDocument;
  conversation: Conversation;
}

export interface DocumentSummaryResponse {
  document_id: number;
  summary_type: PdfSummaryType;
  language: SupportedLanguage;
  content: string;
  cached: boolean;
  model_used: string;
  summary_stats: SummaryStats | null;
}

export interface DocumentSourceExcerpt {
  page_start: number;
  page_end: number;
  section_title: string | null;
  snippet: string;
}

export interface DocumentAskResponse {
  conversation: Conversation;
  user_message: Message;
  assistant_message: Message;
  sources: DocumentSourceExcerpt[];
  follow_up_questions: string[];
  model_used: string;
}
