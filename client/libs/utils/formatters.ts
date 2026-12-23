/**
 * Date and time formatting utilities.
 */

import type { Article } from '../types/article'

/**
 * Format a date string using Intl.DateTimeFormat.
 *
 * @param dateString - ISO date string to format
 * @param locale - Locale string (default: 'en-US')
 * @param options - Intl.DateTimeFormatOptions (default: long format with time)
 * @returns Formatted date string, or original string if parsing fails
 *
 * @example
 * ```typescript
 * formatDate('2024-01-29T12:30:00Z')
 * // => "January 29, 2024, 12:30 PM"
 *
 * formatDate('2024-01-29T12:30:00Z', 'en-US', { month: 'short' })
 * // => "Jan 29, 2024, 12:30 PM"
 * ```
 */
export function formatDate(
  dateString: string,
  locale: string = 'en-US',
  options: Intl.DateTimeFormatOptions = {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  }
): string {
  try {
    const date = new Date(dateString)
    // Check if date is valid
    if (isNaN(date.getTime())) {
      return dateString
    }
    return new Intl.DateTimeFormat(locale, options).format(date)
  } catch {
    return dateString
  }
}

/**
 * Format a date string to short format (e.g., "Jan 29, 2024").
 *
 * @param dateString - ISO date string to format
 * @returns Short formatted date string
 */
export function formatDateShort(dateString: string): string {
  return formatDate(dateString, 'en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric'
  })
}

/**
 * Format a date string to include time (e.g., "Jan 29, 2024, 12:30 PM").
 *
 * @param dateString - ISO date string to format
 * @returns Formatted date string with time
 */
export function formatDateTime(dateString: string): string {
  return formatDate(dateString, 'en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  })
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(2)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function formatNumber(num: number): string {
  return num.toLocaleString()
}

export function formatArticleCount(total: number): string {
  return `${total} article${total === 1 ? '' : 's'} found`
}

/**
 * Join an article's language, level and word count for display.
 *
 * What the article does not have is left out: an article still being generated has no words yet.
 *
 * @example
 * ```typescript
 * formatArticleMeta(article)
 * // => "German · B1 · 412 words"
 * ```
 */
export function formatArticleMeta(article: Pick<Article, 'language' | 'level' | 'word_count'>): string {
  const parts = [article.language]
  if (article.level) parts.push(article.level)
  if (article.word_count != null) parts.push(`${article.word_count} words`)
  return parts.join(' · ')
}
