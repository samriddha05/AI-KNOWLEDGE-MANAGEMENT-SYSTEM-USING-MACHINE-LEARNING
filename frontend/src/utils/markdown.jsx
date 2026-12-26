import React from 'react';

/**
 * Lightweight, XSS-safe Markdown + interactive [N] citation renderer.
 * Supports fenced code blocks, headings, bullet/numbered lists, bold, italic, inline code, and [N] citations.
 */
function renderInline(text, citations, onSelectCitation, keyPrefix) {
  // Split by inline code (`...`), bold (**...**), italic (*...*), or citations ([1])
  const tokenRegex = /(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[\d+\])/g;
  const parts = text.split(tokenRegex);

  return parts.map((part, idx) => {
    const key = `${keyPrefix}-${idx}`;
    if (!part) return null;

    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={key} className="md-inline-code">
          {part.slice(1, -1)}
        </code>
      );
    }

    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={key}>{part.slice(2, -2)}</strong>;
    }

    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return <em key={key}>{part.slice(1, -1)}</em>;
    }

    const citMatch = part.match(/^\[(\d+)\]$/);
    if (citMatch) {
      const citationIdx = parseInt(citMatch[1], 10);
      const citation = citations?.find((c) => c.index === citationIdx);
      return (
        <button
          key={key}
          type="button"
          className="citation-pill"
          onClick={() =>
            onSelectCitation(
              citation || {
                index: citationIdx,
                document_title: 'Source Reference',
                snippet: 'Source snippet unavailable for this citation index.',
                score: 0,
              }
            )
          }
          title={
            citation
              ? `Inspect [${citationIdx}] ${citation.document_title}`
              : `Inspect citation [${citationIdx}]`
          }
        >
          [{citationIdx}]
        </button>
      );
    }

    return <React.Fragment key={key}>{part}</React.Fragment>;
  });
}

export function renderMarkdownWithCitations(content, citations = [], onSelectCitation) {
  if (!content) return null;

  // Split out fenced code blocks first
  const segments = content.split(/(```[\s\S]*?```)/g);
  const elements = [];

  segments.forEach((segment, segIdx) => {
    if (!segment) return;

    if (segment.startsWith('```') && segment.endsWith('```')) {
      const inner = segment.slice(3, -3);
      const firstNewline = inner.indexOf('\n');
      const lang = firstNewline !== -1 ? inner.slice(0, firstNewline).trim() : '';
      const code = firstNewline !== -1 ? inner.slice(firstNewline + 1) : inner;

      elements.push(
        <pre key={`code-${segIdx}`} className="md-code-block">
          {lang && <div className="md-code-lang">{lang}</div>}
          <code>{code}</code>
        </pre>
      );
      return;
    }

    const lines = segment.split(/\r?\n/);
    let listItems = [];
    let listType = null;

    const flushList = (keySuffix) => {
      if (listItems.length === 0) return;
      const Tag = listType === 'ol' ? 'ol' : 'ul';
      elements.push(
        <Tag key={`list-${segIdx}-${keySuffix}`} className="md-list">
          {listItems.map((item, idx) => (
            <li key={idx}>{renderInline(item, citations, onSelectCitation, `li-${segIdx}-${keySuffix}-${idx}`)}</li>
          ))}
        </Tag>
      );
      listItems = [];
      listType = null;
    };

    lines.forEach((line, lineIdx) => {
      const trimmed = line.trim();
      if (!trimmed) {
        flushList(lineIdx);
        return;
      }

      const headingMatch = trimmed.match(/^(#{1,3})\s+(.*)$/);
      if (headingMatch) {
        flushList(lineIdx);
        const level = headingMatch[1].length;
        const HeadingTag = level === 1 ? 'h3' : level === 2 ? 'h4' : 'h5';
        elements.push(
          <HeadingTag key={`h-${segIdx}-${lineIdx}`} className="md-heading">
            {renderInline(headingMatch[2], citations, onSelectCitation, `h-${segIdx}-${lineIdx}`)}
          </HeadingTag>
        );
        return;
      }

      const ulMatch = trimmed.match(/^(?:•|-|\*)\s+(.*)$/);
      if (ulMatch) {
        if (listType && listType !== 'ul') flushList(lineIdx);
        listType = 'ul';
        listItems.push(ulMatch[1]);
        return;
      }

      const olMatch = trimmed.match(/^\d+\.\s+(.*)$/);
      if (olMatch) {
        if (listType && listType !== 'ol') flushList(lineIdx);
        listType = 'ol';
        listItems.push(olMatch[1]);
        return;
      }

      flushList(lineIdx);
      elements.push(
        <p key={`p-${segIdx}-${lineIdx}`} className="md-paragraph">
          {renderInline(trimmed, citations, onSelectCitation, `p-${segIdx}-${lineIdx}`)}
        </p>
      );
    });

    flushList('end');
  });

  return elements;
}
