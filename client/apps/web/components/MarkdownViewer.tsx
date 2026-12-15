'use client'

import { useState, useEffect, useRef, useCallback } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { split } from 'sentence-splitter'
import { SavedWord, WordLookup } from '@opad/libs'
import { fetchWithAuth } from '@/lib/api'

// Data attribute constants to avoid duplication
const DATA_ATTR = {
  WORD: 'data-word',
  SPAN_ID: 'data-span-id',
  PROCESSED: 'data-processed',
} as const

// CSS class constants
const CSS_CLASS = {
  VOCAB_SAVED: 'vocab-saved',
  VOCAB_WORD: 'vocab-word',
  USER_CLICKABLE: 'user-clickable',
} as const

const BUTTON_STYLE =
  'margin-left: 6px; padding: 1px 4px; font-size: 0.7rem; color: var(--bg); border: none; border-radius: 3px; cursor: pointer; min-width: 20px; height: 20px; display: inline-flex; align-items: center; justify-content: center;'

const NOT_FOUND = 'Definition not found'
const DICTIONARY_API_URL = 'https://freedictionaryapi.com'

function sourceLink(href: string, text: string): HTMLAnchorElement {
  const link = document.createElement('a')
  link.href = href
  link.target = '_blank'
  link.rel = 'noopener noreferrer'
  link.textContent = text
  return link
}

// Cache key (module-level pure function, no component state dependency)
const wordSentenceKey = (w: string, s: string) => `${w.toLowerCase()}:${s.toLowerCase()}`

// What the lookup found for the sentence, as a saved word keeps it: the entry, its sense, and the
// subsense when one was picked
function foundIn(
  lookup: WordLookup,
): Pick<SavedWord, 'lemma' | 'entry' | 'sense' | 'subsense' | 'origin'> {
  const entry = lookup.word.entries[lookup.index.entry]
  const sense = entry.senses[lookup.index.sense]
  const subsense = lookup.index.subsense == null ? null : sense.subsenses[lookup.index.subsense]
  return {
    lemma: lookup.word.lemma,
    entry,
    sense: sense.definition,
    subsense: subsense?.definition,
    origin: lookup.word.origin,
  }
}

interface MarkdownViewerProps {
  content: string
  language?: string // Target language for dictionary API lookups
  dark?: boolean // If true, use dark mode styles (for dark backgrounds)
  articleId?: string // Article ID for vocabulary
  words?: SavedWord[] // The words saved from this article
  onAddVocabulary?: (word: SavedWord) => void // Callback with the word as it was saved
  onTokenUsageUpdate?: () => void // Callback to refresh token usage after dictionary search
  clickable?: boolean // If false, words are not clickable (default: true)
}

export default function MarkdownViewer({
  content,
  language,
  dark = false,
  articleId,
  words = [],
  onAddVocabulary,
  onTokenUsageUpdate,
  clickable = true,
}: MarkdownViewerProps) {
  const [openSpanIds, setOpenSpanIds] = useState<Set<string>>(new Set()) // Track which specific spans are open
  // Search responses by "word:sentence", also under each related word of the same sentence.
  // null: the search found nothing
  const [lookups, setLookups] = useState<Record<string, WordLookup | null>>({})
  const [loadingWords, setLoadingWords] = useState<Set<string>>(new Set())
  const containerRef = useRef<HTMLDivElement>(null)
  const spanIdCounterRef = useRef<number>(0) // Counter for generating unique span IDs
  const loadingWordsRef = useRef<Set<string>>(new Set()) // Synchronous loading state tracking
  // The saved word by each span it highlights: the span it was saved at and those of its related words
  const [savedBySpan, setSavedBySpan] = useState<Map<string, SavedWord>>(new Map())

  // Helper: Save the looked-up word at the place it occurred
  const handleAddVocabularyClick = useCallback(
    async (lookup: WordLookup, word: string, sentence: string, spanId: string) => {
      try {
        const response = await fetchWithAuth('/api/dictionary/vocabularies', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            lookup,
            article_id: articleId,
            form: word,
            sentence,
            span_id: spanId,
          }),
        })

        if (response.ok) {
          const saved: SavedWord = await response.json()
          onAddVocabulary?.(saved)
        }
      } catch (error) {
        console.error('Failed to add vocabulary:', error)
      }
    },
    [articleId, onAddVocabulary],
  )

  // Helper: Remove the saved word
  const handleRemoveVocabularyClick = useCallback(async (wordId: string) => {
    try {
      const response = await fetchWithAuth(`/api/dictionary/vocabulary/${wordId}`, {
        method: 'DELETE',
      })

      if (response.ok) {
        globalThis.dispatchEvent(new CustomEvent('vocabulary-removed', { detail: wordId }))
      }
    } catch (error) {
      console.error('Failed to remove vocabulary:', error)
    }
  }, [])

  /** Calculate the character offset of a target node within a parent's textContent. */
  const getTextOffset = (parent: Node, target: Node): number => {
    let offset = 0
    const walker = document.createTreeWalker(parent, NodeFilter.SHOW_TEXT)
    let node: Text | null
    while ((node = walker.nextNode() as Text | null)) {
      if (target.contains(node)) {
        return offset
      }
      offset += (node.textContent || '').length
    }
    return -1
  }

  // Extract sentence containing the clicked word
  const extractSentence = (wordSpan: HTMLElement): string => {
    // If parent.innerText equals word, it's likely an inline element, go up one more level
    let parent = wordSpan.parentElement
    const word = wordSpan.textContent || ''

    if (parent && parent.innerText === word) {
      parent = parent.parentElement
    }

    if (!parent) {
      return containerRef.current?.textContent || ''
    }

    // Temporarily remove definition popups to get clean textContent
    // (definitions inserted by previous clicks contaminate parent.textContent)
    const defs = Array.from(parent.querySelectorAll('.word-definition'))
    const defInfo = defs.map((d) => ({ el: d, next: d.nextSibling }))
    defs.forEach((d) => d.remove())

    let text = ''
    let spanOffset = -1
    try {
      text = parent.textContent || ''
      spanOffset = getTextOffset(parent, wordSpan)
    } finally {
      // Restore in reverse order so earlier nextSibling references remain valid
      for (let i = defInfo.length - 1; i >= 0; i--) {
        parent!.insertBefore(defInfo[i].el, defInfo[i].next)
      }
    }

    try {
      // Use sentence-splitter to split text into sentences with range info
      const result = split(text)
      const sentences = result.filter((node) => node.type === 'Sentence')

      // Find the sentence whose range contains the span's offset
      if (spanOffset >= 0) {
        const found = sentences.find(
          (node) => spanOffset >= node.range[0] && spanOffset < node.range[1],
        )
        if (found) {
          return found.raw.replace(/\s+/g, ' ').trim()
        }
      }

      // Fallback: first sentence containing the word (includes-based, may be inaccurate for duplicate words)
      if (spanOffset === -1) {
        console.warn(
          '[extractSentence] getTextOffset returned -1, falling back to includes-based matching',
        )
      }
      const fallback = sentences.find((node) => node.raw.toLowerCase().includes(word.toLowerCase()))
      return fallback ? fallback.raw.replace(/\s+/g, ' ').trim() : text.replace(/\s+/g, ' ').trim()
    } catch (error) {
      // Fallback to simple split if sentence-splitter fails
      console.warn('sentence-splitter failed, using fallback:', error)
      const normalized = text.replace(/\s+/g, ' ').trim()
      const sentences = normalized.split(/([.!?]\s*)/).filter((s) => s.trim())
      const found = sentences.find((s) => s.toLowerCase().includes(word.toLowerCase()))
      return found ? found.trim() : normalized
    }
  }

  // Look up the word in its sentence: the whole word and the meaning picked for the sentence
  const fetchLookup = async (word: string, sentence: string): Promise<WordLookup | null> => {
    if (!language) {
      return null
    }

    try {
      const response = await fetchWithAuth('/api/dictionary/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          sentence: sentence,
          word: word,
          language: language,
          article_id: articleId,
        }),
      })

      if (!response.ok) {
        const errorText = await response.text()
        console.error('[Dictionary] LLM API error:', response.status, errorText)
        return null
      }

      const data = await response.json()

      if (data.error) {
        console.error('[Dictionary] LLM API returned error:', data.error)
        return null
      }

      // Refresh token usage after successful dictionary search
      onTokenUsageUpdate?.()
      return data as WordLookup
    } catch (err) {
      console.error('[Dictionary] LLM error:', err)
      return null
    }
  }

  const handleWordClick = useCallback(
    async (spanId: string, word: string) => {
      // Extract sentence context early (needed for cache key lookups)
      const spanElement = containerRef.current?.querySelector(
        `[data-span-id="${spanId}"]`,
      ) as HTMLElement
      const sentence = spanElement ? extractSentence(spanElement) : ''
      const key = wordSentenceKey(word, sentence)

      // An open span shows nothing once the word saved there is removed, if it was never looked up:
      // a click then opens it again
      const saved = savedBySpan.has(spanId)
      const shown = saved || lookups[key] !== undefined || loadingWordsRef.current.has(key)
      const isOpening = !openSpanIds.has(spanId) || !shown
      setOpenSpanIds((prev) => {
        const next = new Set(prev)
        if (isOpening) {
          next.add(spanId)
        } else {
          next.delete(spanId)
        }
        return next
      })

      // If closing, no need to fetch. A word saved at this place is shown as it was saved,
      // without looking it up again
      if (!isOpening || saved) {
        return
      }

      // Already looked up in this sentence, also when it was clicked as a related word
      if (lookups[key]) {
        return
      }

      // If already loading this word in this sentence, don't fetch again
      if (loadingWordsRef.current.has(key)) {
        return
      }

      // Mark as loading immediately (synchronous)
      loadingWordsRef.current.add(key)
      setLoadingWords((prev) => new Set(prev).add(key))

      const lookup = await fetchLookup(word, sentence)

      loadingWordsRef.current.delete(key)
      setLoadingWords((prev) => {
        const next = new Set(prev)
        next.delete(key)
        return next
      })

      setLookups((prev) => {
        const next = { ...prev, [key]: lookup }
        // The other parts of the word in this sentence (a separable verb's prefix) share the lookup
        if (lookup) {
          for (const relatedWord of lookup.related_words ?? []) {
            next[wordSentenceKey(relatedWord, sentence)] = lookup
          }
        }
        return next
      })
    },
    [language, openSpanIds, lookups, loadingWords, savedBySpan],
  )

  // Store handleWordClick ref for event delegation (avoid stale closure)
  const handleWordClickRef = useRef(handleWordClick)
  useEffect(() => {
    handleWordClickRef.current = handleWordClick
  }, [handleWordClick])

  // Make all words clickable (only if clickable prop is true)
  useEffect(() => {
    if (!containerRef.current || !clickable) return

    /**
     * Skip if already processed (component remounts on content change via key prop).
     *
     * Parent components use key={`${articleId}-${content.length}`} to force remount
     * when content changes, ensuring this processing logic runs with clean DOM state.
     *
     * See: client/apps/web/app/articles/[id]/page.tsx:266
     */
    if (containerRef.current.getAttribute(DATA_ATTR.PROCESSED) === 'true') {
      return
    }

    const processNode = (node: Node) => {
      if (node.nodeType === Node.TEXT_NODE && node.textContent) {
        const text = node.textContent
        const parent = node.parentNode

        // Skip if already processed or in code blocks
        if (!parent || parent.nodeName === 'CODE' || parent.nodeName === 'PRE') return
        if (parent instanceof HTMLElement && parent.classList.contains('vocab-word')) return

        const fragment = document.createDocumentFragment()

        // Helper: make words in text clickable (skip whitespace-only and punctuation-only)
        // Note: hyphen (-) is NOT included so "long-standing" stays as one word
        // Punctuation: basic + curly quotes (U+201C-201D, U+2018-2019) + dashes (U+2013-2014)
        const punctuationPattern =
          /(\s+|[.,;:!?()[\]{}]+|[\u201C\u201D\u2018\u2019]+|[\u2013\u2014]+)/
        const parts = text.split(punctuationPattern)

        parts.forEach((part) => {
          if (!part) return

          // If it's whitespace, punctuation, or standalone hyphen, just add as text
          if (
            /^(\s+|[.,;:!?()[\]{}]+|[\u201C\u201D\u2018\u2019]+|[\u2013\u2014]+|-+)$/.test(part)
          ) {
            fragment.appendChild(document.createTextNode(part))
            return
          }

          // Make word clickable (already filtered whitespace/punctuation above)
          const spanId = `vocab-${spanIdCounterRef.current++}`
          const wordSpan = document.createElement('span')
          wordSpan.textContent = part
          wordSpan.setAttribute(DATA_ATTR.WORD, part)
          wordSpan.setAttribute(DATA_ATTR.SPAN_ID, spanId)
          if ((parent as HTMLElement).tagName === 'P') {
            wordSpan.className = 'vocab-word user-clickable'
          }
          fragment.appendChild(wordSpan)
        })

        if (fragment.childNodes.length > 0) {
          parent.replaceChild(fragment, node)
        }
      } else {
        // Recursively process child nodes
        const children = Array.from(node.childNodes)
        children.forEach((child) => {
          if (child.nodeName !== 'SCRIPT' && child.nodeName !== 'STYLE') {
            processNode(child)
          }
        })
      }
    }

    processNode(containerRef.current)
    containerRef.current.setAttribute(DATA_ATTR.PROCESSED, 'true')
  }, [content, clickable, articleId, onAddVocabulary])

  // Event delegation for word clicks (avoids stale closure issues)
  useEffect(() => {
    const container = containerRef.current
    if (!container || !clickable) return

    const handleClick = (e: MouseEvent) => {
      const target = e.target as HTMLElement
      if (target.classList.contains('vocab-word') && target.classList.contains('user-clickable')) {
        e.preventDefault() // Prevent any default browser behavior
        e.stopPropagation()
        const spanId = target.getAttribute(DATA_ATTR.SPAN_ID)
        const word = target.getAttribute(DATA_ATTR.WORD)
        if (spanId && word) {
          handleWordClickRef.current(spanId, word)
        }
      }
    }

    container.addEventListener('click', handleClick)
    return () => {
      container.removeEventListener('click', handleClick)
    }
  }, [clickable])

  // Vocabulary highlighting: highlight vocabularies based on span_id and related_words
  useEffect(() => {
    if (!containerRef.current) return

    // Remove all vocab-saved classes first
    containerRef.current.querySelectorAll('.vocab-saved').forEach((el) => {
      el.classList.remove(CSS_CLASS.VOCAB_SAVED)
    })

    const highlighted = new Map<string, SavedWord>()
    const highlight = (span: HTMLElement, saved: SavedWord) => {
      span.classList.add(CSS_CLASS.VOCAB_SAVED)
      const highlightedId = span.getAttribute(DATA_ATTR.SPAN_ID)
      if (!highlightedId) return
      // The word saved at a span is the one shown there, also when the span is a related word of another
      if (highlightedId === saved.span_id || !highlighted.has(highlightedId)) {
        highlighted.set(highlightedId, saved)
      }
    }

    // Process each word saved from this article
    words.forEach((v) => {
      if (!v.span_id) return

      const spanId = v.span_id

      // Find the clicked word's span by span_id
      const clickedSpan = containerRef.current!.querySelector(
        `[data-span-id="${spanId}"]`,
      ) as HTMLElement
      if (!clickedSpan) return

      // Always highlight the clicked word itself
      highlight(clickedSpan, v)

      // If related_words exist, also highlight surrounding related words
      if (!v.related_words || v.related_words.length === 0) return

      // Get all vocab-word spans in container, in DOM order
      const allSpans = Array.from(
        containerRef.current!.querySelectorAll('.vocab-word'),
      ) as HTMLElement[]

      // Find clicked span index
      const clickedIndex = allSpans.findIndex(
        (span) => span.getAttribute(DATA_ATTR.SPAN_ID) === spanId,
      )
      if (clickedIndex === -1) return

      // Find clicked word's index in related_words array
      const clickedWord = clickedSpan.getAttribute(DATA_ATTR.WORD)
      if (!clickedWord) return

      const clickedWordIndex = v.related_words.findIndex(
        (w) => w.toLowerCase() === clickedWord.toLowerCase(),
      )
      if (clickedWordIndex === -1) return

      // Find words to the left (before clicked word in related_words)
      // Search backwards from clickedIndex
      for (let i = clickedWordIndex - 1; i >= 0; i--) {
        const targetWord = v.related_words[i]
        let found = false

        // Search backwards from clickedIndex
        for (let j = clickedIndex - 1; j >= 0; j--) {
          const span = allSpans[j]
          const word = span.getAttribute(DATA_ATTR.WORD)

          if (word && word.toLowerCase() === targetWord.toLowerCase()) {
            highlight(span, v)
            found = true
            break
          }
        }

        if (!found) break // If we can't find a word, stop searching
      }

      // Find words to the right (after clicked word in related_words)
      // Search forwards from clickedIndex
      for (let i = clickedWordIndex + 1; i < v.related_words.length; i++) {
        const targetWord = v.related_words[i]
        let found = false

        // Search forwards from clickedIndex
        for (let j = clickedIndex + 1; j < allSpans.length; j++) {
          const span = allSpans[j]
          const word = span.getAttribute(DATA_ATTR.WORD)

          if (word && word.toLowerCase() === targetWord.toLowerCase()) {
            highlight(span, v)
            found = true
            break
          }
        }

        if (!found) break // If we can't find a word, stop searching
      }
    })
    setSavedBySpan(highlighted)
  }, [words])

  // Update definition visibility when openSpanIds change
  useEffect(() => {
    if (!containerRef.current) return

    // Remove definitions for spans that are no longer open
    containerRef.current.querySelectorAll('.word-definition').forEach((defSpan) => {
      const prevSpan = defSpan.previousElementSibling as HTMLElement
      if (prevSpan && prevSpan.classList.contains('vocab-word')) {
        const spanId = prevSpan.getAttribute(DATA_ATTR.SPAN_ID)
        if (spanId && !openSpanIds.has(spanId)) {
          const afterDef = defSpan.nextSibling
          defSpan.remove()
          if (afterDef) {
            prevSpan.parentNode?.insertBefore(afterDef, prevSpan.nextSibling)
          }
        }
      }
    })

    // Add definitions for open spans
    openSpanIds.forEach((spanId) => {
      const span = containerRef.current!.querySelector(`[data-span-id="${spanId}"]`) as HTMLElement
      if (!span) return

      const word = span.getAttribute(DATA_ATTR.WORD)
      if (!word) return

      // Remove existing definition FIRST (before extractSentence, to avoid
      // definition text contaminating parent.textContent and corrupting cache keys)
      const existingDef = span.nextElementSibling
      if (existingDef && existingDef.classList.contains('word-definition')) {
        const afterDef = existingDef.nextSibling
        existingDef.remove()
        if (afterDef) {
          span.parentNode?.insertBefore(afterDef, span.nextSibling)
        }
      }

      const sentence = extractSentence(span)
      const loadKey = wordSentenceKey(word, sentence)
      const lookup = lookups[loadKey]
      const isLoading = loadingWords.has(loadKey) || loadingWordsRef.current.has(loadKey)
      // The word saved at this place is shown as it was saved; else what the lookup found
      const saved = savedBySpan.get(spanId)
      const found = saved ?? (lookup ? foundIn(lookup) : null)

      // Only show if saved, loading or looked up
      if (saved || isLoading || lookup !== undefined) {
        const afterWord = span.nextSibling
        const defSpan = document.createElement('span')
        defSpan.className = 'word-definition'

        // Use DOM methods instead of innerHTML to prevent XSS
        const strong = document.createElement('strong')
        defSpan.appendChild(strong)

        if (!found) {
          strong.textContent = word
          defSpan.appendChild(document.createTextNode(': '))
          if (isLoading) {
            const em = document.createElement('em')
            em.textContent = 'Loading...'
            defSpan.appendChild(em)
          } else {
            defSpan.appendChild(document.createTextNode(NOT_FOUND))
          }
        } else {
          const articles = found.entry.genders.map((gender) => gender.article).join('/')
          strong.textContent = articles ? `${articles} ${found.lemma}` : found.lemma
          defSpan.appendChild(document.createTextNode(': ' + (found.subsense ?? found.sense)))

          if (articleId && onAddVocabulary) {
            const button = document.createElement('button')
            button.className = saved ? 'vocab-btn vocab-remove' : 'vocab-btn vocab-add'
            button.setAttribute(
              'style',
              `${BUTTON_STYLE} background: ${saved ? 'var(--danger)' : 'var(--vocab)'};`,
            )
            button.title = saved ? 'Remove from vocabulary' : 'Add to vocabulary'
            button.textContent = saved ? '−' : '+'
            button.addEventListener('click', (e) => {
              e.stopPropagation()
              if (saved) {
                handleRemoveVocabularyClick(saved.id)
              } else if (lookup) {
                handleAddVocabularyClick(lookup, word, sentence, spanId)
              }
            })
            defSpan.appendChild(button)
          }

          // Wiktionary's license and the dictionary API ask for the source to be shown wherever its text is
          const origin = found.origin
          if (origin.source === 'api' && origin.url) {
            const source = document.createElement('span')
            source.className = 'word-source'
            source.appendChild(document.createTextNode('From '))
            source.appendChild(sourceLink(origin.url, 'Wiktionary'))
            source.appendChild(document.createTextNode(' via '))
            source.appendChild(sourceLink(DICTIONARY_API_URL, 'FreeDictionaryAPI.com'))
            if (origin.license && origin.license_url) {
              source.appendChild(document.createTextNode(' · '))
              source.appendChild(sourceLink(origin.license_url, origin.license))
            }
            defSpan.appendChild(source)
          }
        }

        span.parentNode?.insertBefore(defSpan, afterWord)

        if (afterWord) {
          span.parentNode?.insertBefore(afterWord, defSpan.nextSibling)
        }
      }
    })
  }, [
    openSpanIds,
    lookups,
    loadingWords,
    articleId,
    onAddVocabulary,
    savedBySpan,
    handleAddVocabularyClick,
    handleRemoveVocabularyClick,
  ])

  const className = dark
    ? 'prose prose-invert max-w-none font-serif text-foreground prose-headings:font-serif prose-headings:font-medium prose-headings:text-text-strong prose-p:text-[19px] prose-p:leading-[1.75] prose-p:text-foreground prose-strong:text-text-strong prose-li:text-[19px] prose-li:leading-[1.75] prose-li:text-foreground prose-a:text-accent prose-a:no-underline prose-code:font-mono prose-code:text-accent prose-pre:bg-card-hover prose-blockquote:italic prose-blockquote:text-text-dim prose-blockquote:border-border-card'
    : 'prose max-w-none font-serif prose-headings:font-serif prose-headings:font-medium prose-headings:text-text-strong prose-p:text-[19px] prose-p:leading-[1.75] prose-p:text-foreground prose-strong:text-text-strong prose-li:text-[19px] prose-li:leading-[1.75] prose-li:text-foreground prose-a:text-accent prose-a:no-underline prose-code:font-mono prose-code:text-accent prose-pre:bg-card-hover prose-blockquote:italic prose-blockquote:text-text-dim prose-blockquote:border-border-card'

  return (
    <div className={className} ref={containerRef}>
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
    </div>
  )
}
