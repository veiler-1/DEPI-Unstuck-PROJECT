import React from 'react';

function renderInlineFormatting(line) {
  // Safely render **bold** spans without dangerouslySetInnerHTML
  const parts = line.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="formatted-desc-bold">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

/**
 * Renders scraped job descriptions faithfully as they appear on the original platform,
 * preserving every newline, blank paragraph gap, bullet point, and natural RTL/LTR direction.
 */
export function FormattedJobDescription({ text, className = 'detail-description-body' }) {
  if (!text) return null;

  const normalized = String(text).replace(/\r\n/g, '\n').replace(/\r/g, '\n').trim();
  if (!normalized) return null;

  const paragraphs = normalized.split(/\n{2,}/);

  return (
    <div className={`${className} formatted-desc-container`} dir="auto">
      {paragraphs.map((para, pIdx) => {
        const lines = para.split('\n');
        return (
          <div key={pIdx} className="formatted-desc-para" dir="auto">
            {lines.map((line, lIdx) => {
              const trimmed = line.trim();
              const isBullet = /^(?:[•\-–—*]|\d+[\.\)\-])\s+/.test(trimmed);
              return (
                <div
                  key={lIdx}
                  className={`formatted-desc-line ${isBullet ? 'is-bullet' : ''}`}
                  dir="auto"
                >
                  {trimmed ? renderInlineFormatting(line) : '\u00A0'}
                </div>
              );
            })}
          </div>
        );
      })}
    </div>
  );
}

export default FormattedJobDescription;
