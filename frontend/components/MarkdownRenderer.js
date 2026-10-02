'use client'

import React from 'react'

/**
 * A lightweight, zero-dependency Markdown renderer for React/Next.js.
 * Compiles bold text (**text**), bulleted lists (- / *), numbered lists (1.), and paragraphs.
 */
export function MarkdownRenderer({ content }) {
  if (!content) return null

  const lines = content.split('\n')
  const elements = []
  let currentList = null // { type: 'ul' | 'ol', items: [] }

  const pushCurrentList = () => {
    if (currentList) {
      const Tag = currentList.type
      const key = `list-${elements.length}`
      elements.push(
        <Tag key={key} className={currentList.type === 'ol' ? 'list-decimal pl-5 my-2 space-y-1 text-inherit' : 'list-disc pl-5 my-2 space-y-1 text-inherit'}>
          {currentList.items.map((item, idx) => (
            <li key={idx} className="leading-relaxed">
              {renderTextWithBold(item)}
            </li>
          ))}
        </Tag>
      )
      currentList = null
    }
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const trimmed = line.trim()

    // Match bullet lists (e.g. - item, * item, • item)
    const bulletMatch = line.match(/^(\s*)[-*•]\s+(.*)/)
    // Match ordered lists (e.g. 1. item, 1) item)
    const orderMatch = line.match(/^(\s*)\d+[\).]\s+(.*)/)

    if (bulletMatch) {
      if (currentList && currentList.type !== 'ul') {
        pushCurrentList()
      }
      if (!currentList) {
        currentList = { type: 'ul', items: [] }
      }
      currentList.items.push(bulletMatch[2])
    } else if (orderMatch) {
      if (currentList && currentList.type !== 'ol') {
        pushCurrentList()
      }
      if (!currentList) {
        currentList = { type: 'ol', items: [] }
      }
      currentList.items.push(orderMatch[2])
    } else {
      pushCurrentList()
      if (trimmed) {
        elements.push(
          <p key={`p-${elements.length}`} className="my-1 leading-relaxed">
            {renderTextWithBold(line)}
          </p>
        )
      } else {
        // Empty line serves as a spacing block
        elements.push(<div key={`spacer-${elements.length}`} className="h-1.5" />)
      }
    }
  }

  pushCurrentList()

  return <div className="markdown-renderer select-text text-inherit">{elements}</div>
}

function renderTextWithBold(text) {
  if (!text) return ''

  // Split by bold markdown markers
  const parts = text.split(/(\*\*.*?\*\*)/g)

  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={index} className="font-bold text-foreground">
          {part.slice(2, -2)}
        </strong>
      )
    }
    return part
  })
}
