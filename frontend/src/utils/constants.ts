import type { ExplanationMode, PdfSummaryType, SupportedLanguage, UtilityAction } from '../types/chat';

export interface ModeOption {
  id: ExplanationMode;
  label: string;
  shortLabel: string;
  description: string;
}

export const EXPLANATION_MODES: ModeOption[] = [
  {
    id: 'simple',
    label: 'Simple Mode',
    shortLabel: 'Simple',
    description: 'Easy English, short sentences & familiar words',
  },
  {
    id: 'detailed',
    label: 'Detailed Mode',
    shortLabel: 'Detailed',
    description: 'Definitions, background, mechanics & applications',
  },
  {
    id: 'examples',
    label: 'Examples Mode',
    shortLabel: 'Examples',
    description: 'Practical real-world scenarios & use cases',
  },
  {
    id: 'analogy',
    label: 'Analogy Mode',
    shortLabel: 'Analogy',
    description: 'Compare hard topics to everyday situations',
  },
  {
    id: 'step_by_step',
    label: 'Step-by-Step',
    shortLabel: 'Steps',
    description: 'Clear numbered steps from start to finish',
  },
  {
    id: 'summary',
    label: 'Summary Mode',
    shortLabel: 'Summary',
    description: 'Main idea, key points & final takeaway',
  },
];

export const SUPPORTED_LANGUAGES: { id: SupportedLanguage; nativeLabel: string }[] = [
  { id: 'English', nativeLabel: 'English' },
  { id: 'Kannada', nativeLabel: 'ಕನ್ನಡ' },
  { id: 'Hindi', nativeLabel: 'हिन्दी' },
  { id: 'Tamil', nativeLabel: 'தமிழ்' },
  { id: 'Telugu', nativeLabel: 'తెలుగు' },
];

export const SUGGESTED_PROMPTS: string[] = [
  'Explain artificial intelligence in simple words.',
  'How does the internet work?',
  'Explain blockchain with an example.',
  'What is cloud computing?',
  'How does machine learning work?',
  'Explain how an API works.',
];

export const UTILITY_TOOLS: {
  action: UtilityAction;
  label: string;
  placeholder: string;
  prefix: string;
}[] = [
  {
    action: 'summarize',
    label: 'Summarize Text',
    placeholder: 'Paste a long article or paragraph to summarize...',
    prefix: 'Summarize the following text clearly:\n\n',
  },
  {
    action: 'simplify',
    label: 'Simplify Text',
    placeholder: 'Paste complex or technical text to simplify...',
    prefix: 'Simplify the following text into easy-to-understand language:\n\n',
  },
  {
    action: 'key_points',
    label: 'Key Points',
    placeholder: 'Paste text or name a topic to extract key bullet points...',
    prefix: 'Extract the key points from this:\n\n',
  },
  {
    action: 'more_examples',
    label: 'Example Generator',
    placeholder: 'Enter any topic to generate practical real-world examples...',
    prefix: 'Generate practical real-world examples for: ',
  },
];

export const PDF_SUMMARY_TABS: {
  id: PdfSummaryType;
  label: string;
  description: string;
}[] = [
  { id: 'complete_report', label: 'Complete Report', description: 'All sections, terms, figures & Q&A' },
  { id: 'simple', label: 'Simple Summary', description: 'Beginner-friendly overview' },
  { id: 'detailed', label: 'Detailed Summary', description: 'Structured headings & depth' },
  { id: 'key_points', label: 'Key Points', description: 'Scannable bullet takeaways' },
  { id: 'chapter_wise', label: 'Chapter-wise', description: 'Section-by-section breakdown' },
  { id: 'important_questions', label: 'Questions & Answers', description: 'Important study Q&A' },
  { id: 'important_terms', label: 'Important Terms', description: 'Glossary in simple words' },
];

export const MAX_PDF_BYTES = 20 * 1024 * 1024;

