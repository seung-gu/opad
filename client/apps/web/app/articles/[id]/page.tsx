'use client'

import { useState, useEffect, useCallback } from 'react'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import MarkdownViewer from '@/components/MarkdownViewer'
import ArticleStatusBadge from '@/components/ArticleStatusBadge'
import VocabularyList from '@/components/VocabularyList'
import SiteHeader from '@/components/SiteHeader'
import {
  Article,
  VocabularyCard,
  TokenUsageRecord,
  extractAgentName,
  formatOperationName,
} from '@opad/libs'
import { fetchWithAuth } from '@/lib/api'
import { useVocabularyDelete } from '@/hooks/useVocabularyDelete'
import { formatDate } from '@opad/libs'
import { useStatusPolling } from '@/hooks/useStatusPolling'

/**
 * Aggregated usage data for display.
 */
interface AggregatedUsage {
  operation: string
  model: string
  prompt_tokens: number
  completion_tokens: number
  total_tokens: number
  estimated_cost: number
  agent_name?: string // Display name (e.g., "Article Search", "Article Selection")
}

/**
 * Token usage section component.
 * Displays loading, empty, or data states without nested ternaries.
 * Aggregates dictionary_search records into cumulative totals.
 */
function TokenUsageSection({
  loading,
  records,
}: Readonly<{
  loading: boolean
  records: TokenUsageRecord[]
}>) {
  if (loading) {
    return (
      <section className="border-t border-border-card pt-8">
        <h2 className="font-serif text-[19px] italic text-text-strong">Cost of this article</h2>
        <div className="mt-3 h-7 w-40 animate-pulse bg-card-hover" />
      </section>
    )
  }

  if (records.length === 0) {
    return (
      <section className="border-t border-border-card pt-8">
        <h2 className="font-serif text-[19px] italic text-text-strong">Cost of this article</h2>
        <p className="mt-2 text-[13px] text-text-dim">No usage data recorded.</p>
      </section>
    )
  }

  const totalTokens = records.reduce((sum, r) => sum + r.total_tokens, 0)
  const promptTokens = records.reduce((sum, r) => sum + r.prompt_tokens, 0)
  const completionTokens = records.reduce((sum, r) => sum + r.completion_tokens, 0)
  const totalCost = records.reduce((sum, r) => sum + r.estimated_cost, 0)

  // Aggregate dictionary_search only, keep article_generation records separate
  const aggregatedMap = new Map<string, AggregatedUsage>()
  for (const record of records) {
    const agentName = extractAgentName(record.metadata)
    // dictionary_search: aggregate by operation+model
    // article_generation: keep separate using record id
    const key =
      record.operation === 'dictionary_search'
        ? `op:dictionary_search:${record.model}`
        : `id:${record.id}`

    const existing = aggregatedMap.get(key)
    if (existing) {
      existing.prompt_tokens += record.prompt_tokens
      existing.completion_tokens += record.completion_tokens
      existing.total_tokens += record.total_tokens
      existing.estimated_cost += record.estimated_cost
    } else {
      aggregatedMap.set(key, {
        operation: record.operation,
        model: record.model,
        prompt_tokens: record.prompt_tokens,
        completion_tokens: record.completion_tokens,
        total_tokens: record.total_tokens,
        estimated_cost: record.estimated_cost,
        agent_name: agentName,
      })
    }
  }
  const aggregatedRecords = Array.from(aggregatedMap.values())

  return (
    <section className="border-t border-border-card pt-8">
      <h2 className="font-serif text-[19px] italic text-text-strong">Cost of this article</h2>

      <div className="mt-3 flex flex-wrap gap-x-12 gap-y-3">
        <div>
          <div className="font-serif text-[28px] leading-none tabular-nums text-text-strong">
            {totalTokens.toLocaleString()}
          </div>
          <div className="mt-1 text-[12px] text-text-dim">
            tokens ({promptTokens.toLocaleString()} in + {completionTokens.toLocaleString()} out)
          </div>
        </div>
        <div>
          <div className="font-serif text-[28px] leading-none tabular-nums text-text-strong">
            ${totalCost.toFixed(4)}
          </div>
          <div className="mt-1 text-[12px] text-text-dim">estimated cost</div>
        </div>
      </div>

      {/* Uncontrolled <details> to avoid scroll jumps on re-render */}
      <details className="mt-5">
        <summary className="cursor-pointer text-[13px] text-accent hover:opacity-80">
          Breakdown ({aggregatedRecords.length}{' '}
          {aggregatedRecords.length === 1 ? 'operation' : 'operations'})
        </summary>
        <ul className="mt-3">
          {aggregatedRecords.map((record, idx) => (
            <li
              key={`${record.operation}-${record.model}-${record.agent_name || 'default'}-${idx}`}
              className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 border-t border-border-card py-2.5 text-[13px]"
            >
              <span className="text-foreground">
                {formatOperationName(record.operation, record.agent_name)}
              </span>
              <span className="flex items-baseline gap-5 text-text-dim">
                <span className="text-[12px]">{record.model}</span>
                <span className="tabular-nums">{record.total_tokens.toLocaleString()}</span>
                <span className="tabular-nums">${record.estimated_cost.toFixed(4)}</span>
              </span>
            </li>
          ))}
        </ul>
      </details>
    </section>
  )
}

/**
 * Article detail page.
 *
 * Displays:
 * - Article metadata
 * - Article content (markdown)
 * - Status badge
 * - Progress bar (when status is 'running')
 * - Back to list link
 */
export default function ArticleDetailPage() {
  const params = useParams()
  const articleId = params.id as string
  const { deleteOccurrence } = useVocabularyDelete()

  const [article, setArticle] = useState<Article | null>(null)
  const [content, setContent] = useState<string>('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [currentJobId, setCurrentJobId] = useState<string | null>(null)
  // Cards of the words saved from this article, each with all its occurrences
  const [cards, setCards] = useState<VocabularyCard[]>([])
  const [tokenUsage, setTokenUsage] = useState<TokenUsageRecord[]>([])
  const [tokenUsageLoading, setTokenUsageLoading] = useState(false)

  // Reload article data (used by status polling on completion)
  const reloadArticleData = useCallback(async () => {
    try {
      const metadataResponse = await fetchWithAuth(`/api/articles/${articleId}`)
      if (metadataResponse.ok) {
        const articleData: Article = await metadataResponse.json()
        setArticle(articleData)
        if (articleData.job_id) {
          setCurrentJobId(articleData.job_id)
        } else {
          setCurrentJobId(null)
        }
      }

      const contentResponse = await fetchWithAuth(`/api/articles/${articleId}/content`)
      if (contentResponse.ok) {
        const contentText = await contentResponse.text()
        setContent(contentText)
      }
    } catch (error_) {
      console.error('Error reloading article:', error_)
    }
  }, [articleId])

  // Use status polling hook
  const { progress } = useStatusPolling({
    jobId: currentJobId,
    enabled: article?.status === 'running',
    onComplete: () => {
      setCurrentJobId(null)
      reloadArticleData()
    },
    onError: () => {
      setCurrentJobId(null)
      reloadArticleData()
    },
  })

  // Load article metadata and content
  useEffect(() => {
    const fetchArticle = async () => {
      try {
        setLoading(true)
        setError(null)

        // Fetch article metadata via Next.js API route
        const metadataResponse = await fetchWithAuth(`/api/articles/${articleId}`)
        if (metadataResponse.ok) {
          const articleData: Article = await metadataResponse.json()
          setArticle(articleData)
          // Set job_id for polling (same as main page)
          if (articleData.job_id) {
            setCurrentJobId(articleData.job_id)
          }
        } else if (metadataResponse.status === 404) {
          throw new Error('Article not found')
        }

        // Fetch article content
        const contentResponse = await fetchWithAuth(`/api/articles/${articleId}/content`)

        if (!contentResponse.ok) {
          if (contentResponse.status === 404) {
            setContent('## Article content is loading...')
            return
          }
          throw new Error('Failed to load article content')
        }

        const contentText = await contentResponse.text()
        setContent(contentText)

        // Load vocabularies for this article
        try {
          const vocabResponse = await fetchWithAuth(`/api/articles/${articleId}/vocabularies`)
          if (vocabResponse.ok) {
            const vocabData = await vocabResponse.json()
            setCards(vocabData)
          }
        } catch (error_) {
          console.error('Error fetching vocabularies:', error_)
        }
      } catch (error_: unknown) {
        const message = error_ instanceof Error ? error_.message : 'Failed to load article'
        setError(message)
        console.error('Error fetching article:', error_)
      } finally {
        setLoading(false)
      }
    }

    if (articleId) {
      fetchArticle()
    }
  }, [articleId])

  // Drop a removed occurrence; a card left with none is gone on the server too
  const removeOccurrenceById = useCallback((occurrenceId: string) => {
    setCards((prev) =>
      prev
        .map((card) => ({
          ...card,
          occurrences: card.occurrences.filter((o) => o.id !== occurrenceId),
        }))
        .filter((card) => card.occurrences.length > 0),
    )
  }, [])

  // Listen for vocabulary removal events
  useEffect(() => {
    const handleVocabularyRemoved = (event: CustomEvent) => {
      removeOccurrenceById(event.detail)
    }

    globalThis.addEventListener('vocabulary-removed', handleVocabularyRemoved as EventListener)
    return () => {
      globalThis.removeEventListener('vocabulary-removed', handleVocabularyRemoved as EventListener)
    }
  }, [removeOccurrenceById])

  // Fetch token usage function (reusable)
  // isRefresh: true when refreshing existing data (skip loading state to preserve UI)
  const fetchTokenUsage = useCallback(
    async (isRefresh = false) => {
      if (article?.status !== 'completed') return

      if (!isRefresh) {
        setTokenUsageLoading(true)
      }
      try {
        const response = await fetchWithAuth(`/api/usage/articles/${articleId}`)
        if (response.ok) {
          const usageData = await response.json()
          setTokenUsage(usageData)
        }
      } catch (error_) {
        console.error('Error fetching token usage:', error_)
        // Silent fail - token usage is not critical
      } finally {
        if (!isRefresh) {
          setTokenUsageLoading(false)
        }
      }
    },
    [article?.status, articleId],
  )

  // Fetch token usage when article is completed
  useEffect(() => {
    fetchTokenUsage()
  }, [fetchTokenUsage])

  // Handle vocabulary addition: the saved card replaces the one held, or is added
  const handleAddVocabulary = (card: VocabularyCard) => {
    setCards((prev) => [...prev.filter((c) => c.id !== card.id), card])
  }

  // Handle removal of one occurrence from the list under the article
  const handleDeleteVocabulary = async (occurrenceId: string) => {
    try {
      await deleteOccurrence(occurrenceId)
      removeOccurrenceById(occurrenceId)
    } catch (error_) {
      console.error('Failed to delete vocabulary:', error_)
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-background">
        <SiteHeader title="One story a day" />
        <main className="mx-auto max-w-3xl px-6 pt-12">
          <div className="animate-pulse space-y-4">
            <div className="h-4 w-48 bg-card-hover" />
            <div className="h-10 w-3/4 bg-card-hover" />
            <div className="h-4 w-full bg-card-hover" />
            <div className="h-4 w-5/6 bg-card-hover" />
          </div>
        </main>
      </div>
    )
  }

  if (error || !article) {
    return (
      <div className="min-h-screen bg-background">
        <SiteHeader title="One story a day" />
        <main className="mx-auto max-w-3xl px-6 pt-12">
          <div className="border-l-2 border-accent-danger pl-4">
            <p className="text-[12px] font-medium text-accent-danger">Error</p>
            <p className="mt-0.5 text-[15px] text-foreground">{error || 'Article not found'}</p>
            <Link href="/articles" className="mt-2 inline-block text-[13px] text-accent">
              All articles
            </Link>
          </div>
        </main>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-background">
      <SiteHeader title="One story a day" />

      <main className="mx-auto max-w-3xl px-6">
        <article className="pb-12 pt-10">
          <Link
            href="/articles"
            className="text-[13px] text-text-dim transition-colors hover:text-accent"
          >
            All articles
          </Link>

          <p className="mt-8 font-serif text-[14px] italic text-text-dim">
            {article.language} · Level {article.level} · {article.length} words ·{' '}
            {formatDate(article.created_at)}
            {article.status !== 'completed' && (
              <>
                {' · '}
                <ArticleStatusBadge status={article.status} className="not-italic" />
              </>
            )}
          </p>
          <h1 className="mt-2 max-w-[20ch] font-serif text-[34px] font-normal leading-[1.1] tracking-[-0.015em] text-text-strong sm:text-[44px]">
            {article.topic || 'Untitled Article'}
          </h1>

          {article.status === 'running' && currentJobId && (
            <div className="mt-8">
              <div className="flex items-baseline justify-between text-[13px]">
                <span className="font-serif italic text-foreground">
                  {progress.message || 'Generating'}&hellip;
                </span>
                <span className="tabular-nums text-text-dim">{progress.progress}%</span>
              </div>
              <div className="mt-2 h-px w-full bg-border-card">
                <div
                  className="h-px bg-accent transition-all duration-300"
                  style={{ width: `${progress.progress}%` }}
                />
              </div>
              {progress.error && (
                <p className="mt-2 text-[13px] text-accent-danger">{progress.error}</p>
              )}
            </div>
          )}

          {content ? (
            <>
              <p className="mt-6 max-w-[66ch] border-l-2 border-border-card pl-4 text-[13px] leading-relaxed text-text-dim">
                Click any word to look it up. Words you save are marked in the text and collected
                below.
              </p>
              <div className="mt-8">
                {/*
                 * Key prop pattern forces component remount on content change.
                 * Pattern: ${articleId}-${content.length}
                 * - Prevents React hydration mismatches
                 * - Resets data-processed attribute (MarkdownViewer.tsx:456)
                 * - Clears stale event listeners
                 * See: docs/ARCHITECTURE.md "React Component Remounting Pattern"
                 */}
                <MarkdownViewer
                  key={`${articleId}-${content.length}`}
                  content={content}
                  language={article?.language}
                  articleId={articleId}
                  cards={cards}
                  onAddVocabulary={handleAddVocabulary}
                  onTokenUsageUpdate={() => fetchTokenUsage(true)}
                />
              </div>
            </>
          ) : (
            <p className="mt-8 text-[14px] text-text-dim">
              {article.status === 'running'
                ? 'The article is being generated. This page updates on its own.'
                : 'Article content is not available.'}
            </p>
          )}
        </article>

        <div className="space-y-12 pb-4">
          <VocabularyList cards={cards} articleId={articleId} onDelete={handleDeleteVocabulary} />

          {article.status === 'completed' && (
            <TokenUsageSection loading={tokenUsageLoading} records={tokenUsage} />
          )}
        </div>

        <footer className="mt-14 border-t border-border-card py-6 text-[12px] text-text-dim">
          One story a day
        </footer>
      </main>
    </div>
  )
}
