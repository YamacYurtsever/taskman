import type { MouseEvent, ReactNode } from 'react';

const CHECKBOX_LINE = /^(\s*)-\s\[([ xX])\]\s(.*)$/;
// "---", "***" or "___" (three or more, optionally spaced) alone on a line.
const SEPARATOR_LINE = /^\s*([-*_])(\s*\1){2,}\s*$/;
const BULLET_LINE = /^(\s*)[-*]\s+(.*)$/;
const HEADER_LINE = /^(#{1,3})\s+(.*)$/;
const LINK_TOKEN = /\[([^\]]+)\]\(([^)]+)\)|https?:\/\/[^\s]+/g;
// A table is a "| a | b |" header row followed by a "|---|:--:|" divider row.
const TABLE_ROW = /^\s*\|.*\|\s*$/;
const TABLE_DIVIDER = /^\s*\|(\s*:?-+:?\s*\|)+\s*$/;
const HEADING_TAGS = ['h2', 'h3', 'h4'] as const;

const checkboxProgress = (text: string): { done: number; total: number } | null => {
  let done = 0;
  let total = 0;

  for (const line of text.split('\n')) {
    const match = line.match(CHECKBOX_LINE);
    if (!match) continue;
    total += 1;
    if (match[2].toLowerCase() === 'x') done += 1;
  }

  return total > 0 ? { done, total } : null;
};

const slugify = (text: string) =>
  text.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');

const scrollToAnchor = (id: string) => {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
};

// Pulls out headers at a given `#` depth (default 1, the top-level "section" headers)
// so nav UI can be generated straight from the same headers renderMarkdown renders,
// instead of maintaining a separate hand-authored nav list that could drift out of sync.
const extractHeadings = (text: string, level = 1): { id: string; label: string }[] =>
  text
    .split('\n')
    .map(line => line.match(HEADER_LINE))
    .filter((match): match is RegExpMatchArray => !!match && match[1].length === level)
    .map(match => ({ id: slugify(match[2]), label: match[2] }));

const renderLineWithLinks = (line: string, lineIdx: number, linkClassName?: string): ReactNode[] => {
  LINK_TOKEN.lastIndex = 0;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  const lineNodes: ReactNode[] = [];

  while ((match = LINK_TOKEN.exec(line)) !== null) {
    if (match.index > lastIndex) {
      lineNodes.push(line.slice(lastIndex, match.index));
    }

    const isReference = match[1] !== undefined;
    const label = isReference ? match[1] : match[0];
    const target = isReference ? match[2] : match[0];
    const isAnchor = target.startsWith('#');

    lineNodes.push(
      <a
        key={`${lineIdx}-${match.index}`}
        href={target}
        className={linkClassName}
        target={isAnchor ? undefined : '_blank'}
        rel={isAnchor ? undefined : 'noopener noreferrer'}
        onClick={(e: MouseEvent) => {
          e.stopPropagation();
          if (!isAnchor) return;
          e.preventDefault();
          scrollToAnchor(target.slice(1));
        }}
      >
        {label}
      </a>,
    );
    lastIndex = match.index + match[0].length;
  }

  if (lastIndex < line.length) lineNodes.push(line.slice(lastIndex));
  return lineNodes.length > 0 ? lineNodes : [line];
};

type RenderMarkdownOptions = {
  linkClassName?: string;
  checkboxLineClassName?: string;
  bulletLineClassName?: string;
  tableClassName?: string;
  onToggleCheckbox?: (lineIdx: number) => void;
};

const splitCells = (row: string): string[] =>
  row.trim().replace(/^\||\|$/g, '').split('|').map(cell => cell.trim());

const renderMarkdown = (text: string, options: RenderMarkdownOptions = {}): ReactNode[] => {
  const { linkClassName, checkboxLineClassName, bulletLineClassName, tableClassName, onToggleCheckbox } = options;
  const nodes: ReactNode[] = [];
  let prevWasHeader = false;
  const lines = text.split('\n');
  let skipUntil = -1;

  lines.forEach((line, lineIdx) => {
    if (lineIdx <= skipUntil) return;

    // Headings already carry their own block-level break + bottom margin, so the
    // line right after one shouldn't also get a manual <br> — but this needs to
    // apply uniformly (including when that next line is itself another heading),
    // otherwise a blank line between two headings loses its only source of gap.
    if (lineIdx > 0 && !prevWasHeader) nodes.push(<br key={`br-${lineIdx}`} />);

    const headerMatch = line.match(HEADER_LINE);
    if (headerMatch) {
      const [, hashes, headerText] = headerMatch;
      const Tag = HEADING_TAGS[hashes.length - 1];
      nodes.push(
        <Tag key={`line-${lineIdx}`} id={slugify(headerText)}>
          {renderLineWithLinks(headerText, lineIdx, linkClassName)}
        </Tag>,
      );
      prevWasHeader = true;
      return;
    }

    // Checked before bullets, since "* * *" would otherwise match as a bullet. Like
    // headings, a rule is a block, so the next line needs no manual <br> of its own.
    if (SEPARATOR_LINE.test(line)) {
      nodes.push(<hr key={`line-${lineIdx}`} />);
      prevWasHeader = true;
      return;
    }

    // Tables are blocks too (no <br> after them). The header and divider must have
    // the same number of cells; body rows run until the first non-table line.
    if (TABLE_ROW.test(line) && TABLE_DIVIDER.test(lines[lineIdx + 1] ?? '')) {
      const head = splitCells(line);
      const aligns = splitCells(lines[lineIdx + 1]).map(c =>
        c.endsWith(':') ? (c.startsWith(':') ? 'center' : 'right') : c.startsWith(':') ? 'left' : undefined,
      );
      if (head.length === aligns.length) {
        let end = lineIdx + 1;
        while (TABLE_ROW.test(lines[end + 1] ?? '')) end += 1;
        const cell = (Cell: 'th' | 'td', text: string, i: number, key: string) => (
          <Cell key={key} style={{ textAlign: aligns[i] }}>
            {renderLineWithLinks(text, lineIdx, linkClassName)}
          </Cell>
        );
        nodes.push(
          <table key={`line-${lineIdx}`} className={tableClassName}>
            <thead>
              <tr>{head.map((text, i) => cell('th', text, i, `h${i}`))}</tr>
            </thead>
            <tbody>
              {lines.slice(lineIdx + 2, end + 1).map((row, r) => (
                <tr key={r}>{head.map((_, i) => cell('td', splitCells(row)[i] ?? '', i, `c${i}`))}</tr>
              ))}
            </tbody>
          </table>,
        );
        skipUntil = end;
        prevWasHeader = true;
        return;
      }
    }

    prevWasHeader = false;

    const checkboxMatch = line.match(CHECKBOX_LINE);
    if (checkboxMatch) {
      const [, indent, mark, rest] = checkboxMatch;
      nodes.push(
        <label
          key={`line-${lineIdx}`}
          className={checkboxLineClassName}
          style={indent ? { marginLeft: `${indent.length * 0.6}em` } : undefined}
        >
          <input
            type="checkbox"
            checked={mark.toLowerCase() === 'x'}
            onChange={() => onToggleCheckbox?.(lineIdx)}
            onClick={e => e.stopPropagation()}
          />
          <span>{renderLineWithLinks(rest, lineIdx, linkClassName)}</span>
        </label>,
      );
      return;
    }

    // Checked after checkboxes, since "- [ ] x" would otherwise match as a plain bullet.
    const bulletMatch = line.match(BULLET_LINE);
    if (bulletMatch) {
      const [, indent, rest] = bulletMatch;
      nodes.push(
        <span
          key={`line-${lineIdx}`}
          className={bulletLineClassName}
          style={indent ? { marginLeft: `${indent.length * 0.6}em` } : undefined}
        >
          <span>{renderLineWithLinks(rest, lineIdx, linkClassName)}</span>
        </span>,
      );
      return;
    }

    nodes.push(...renderLineWithLinks(line, lineIdx, linkClassName));
  });

  return nodes;
};

export type { RenderMarkdownOptions };
export { CHECKBOX_LINE, checkboxProgress, extractHeadings, renderMarkdown, scrollToAnchor };
