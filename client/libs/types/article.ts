/**
 * Article-related type definitions.
 * 
 * These types match the FastAPI ArticleResponse and ArticleListResponse models.
 */

import type { components } from '../api-types/api.generated';

// Wrap generated types for backward compatibility
export type Article = components['schemas']['ArticleResponse'];
export type ArticleStatus = components['schemas']['ArticleStatus'];
export type User = components['schemas']['AuthResponse']['user'];
// The dictionary search response, sent back as it came to save the word
export type WordLookup = components['schemas']['WordLookup-Output'];
export type Entry = components['schemas']['Entry-Output'];
export type Sense = components['schemas']['Sense-Output'];
export type Origin = components['schemas']['Origin-Output'];
export type VocabularyCard = components['schemas']['VocabularyCardResponse'];
export type Occurrence = components['schemas']['Occurrence'];

export interface ArticleListResponse {
  articles: Article[]
  total: number
  skip: number
  limit: number
}

export interface ArticleListFilters {
  status?: ArticleStatus
  skip?: number
  limit?: number
}
