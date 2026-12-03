export type { Article, ArticleStatus, ArticleListResponse, ArticleListFilters, Entry, Origin, SavedWord, Sense, VocabularyCard, WordLookup } from './types/article'
export type { TokenUsageSummary, TokenUsageRecord, OperationUsage, DailyUsage } from './types/usage'
export { formatDate, formatDateShort, formatDateTime, formatBytes, formatNumber, formatArticleCount, formatArticleMeta } from './utils/formatters'
export { getCefrCategory, getCefrLabel, type CefrCategory } from './utils/cefr'
export { extractAgentName, formatOperationName, getOperationLabel, formatTokens, formatCost } from './utils/tokenUsage'
export { parseErrorResponse } from './utils/errorHandling'
export { calculatePagination, type PaginationInput, type PaginationResult } from './utils/pagination'

export const opadColors = {
  bg: '#100f0e',
  card: '#171614',
  cardHover: '#1f1d1a',
  cardBorder: '#2d2a25',
  accent: '#c75b3f',
  warn: '#b08a4a',
  danger: '#a8392e',
  text: '#d9d3c7',
  textDim: '#8b8478',
  strong: '#efeae0',
  btnText: '#faf7f1',
  good: '#6f8f7d',
  weak: '#b08a4a',
  vocab: '#c75b3f',
  system: '#c75b3f',
} as const;