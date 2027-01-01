"use client";

import React from "react";

type Alignment = "left" | "center" | "right" | undefined;

type ListItem = {
  content: string;
  children: ListBlock[];
};

type ListBlock = {
  type: "ul" | "ol";
  start?: number;
  items: ListItem[];
};

const SAFE_LINK_RE = /^(https?:\/\/|mailto:)/i;
const TABLE_SEP_RE = /^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$/;
const SINGLE_COL_TABLE_SEP_RE = /^\|\s*:?-{3,}:?\s*\|$/;
const HEADING_RE = /^(#{1,6})\s+(.*)$/;
const HR_RE = /^\s*(?:-{3,}|\*{3,}|_{3,})\s*$/;
const FENCE_RE = /^(\s*)```([A-Za-z0-9_+-]*)\s*$/;
const LIST_ITEM_RE = /^(\s*)([-*•]|\d+\.)\s+(.*)$/;
const BLOCKQUOTE_RE = /^\s*>\s?(.*)$/;

function isTableSeparator(line: string): boolean {
  const trimmed = line.trim();
  return TABLE_SEP_RE.test(trimmed) || SINGLE_COL_TABLE_SEP_RE.test(trimmed);
}

function splitTableRow(line: string): string[] {
  let trimmed = line.trim();
  if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
  if (trimmed.endsWith("|")) trimmed = trimmed.slice(0, -1);

  const cells: string[] = [];
  let current = "";
  let inCode = false;

  for (let i = 0; i < trimmed.length; i += 1) {
    const ch = trimmed[i];
    if (ch === "\\" && i + 1 < trimmed.length && trimmed[i + 1] === "|") {
      current += "|";
      i += 1;
      continue;
    }
    if (ch === "`") {
      inCode = !inCode;
      current += ch;
      continue;
    }
    if (ch === "|" && !inCode) {
      cells.push(current.trim());
      current = "";
      continue;
    }
    current += ch;
  }
  cells.push(current.trim());
  return cells;
}

function parseAlignments(separatorLine: string): Alignment[] {
  return splitTableRow(separatorLine).map((cell) => {
    const left = cell.startsWith(":");
    const right = cell.endsWith(":");
    if (left && right) return "center";
    if (right) return "right";
    if (left) return "left";
    return undefined;
  });
}

function renderInline(text: string, keyPrefix: string): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  const tokenRe =
    /(`[^`\n]+`|\*\*\*[^*\n]+\*\*\*|\*\*[^*\n]+\*\*|(?<!\w)__[^_\n]+__(?!\w)|~~[^~\n]+~~|\*[^*\s][^*\n]*?\*|\*[^*\s]\*|(?<!\w)_[^_\s][^_\n]*?_(?!\w)|\[[^\]]+\]\([^)\s]+\))/g;

  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let tokenIndex = 0;

  while ((match = tokenRe.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }

    const token = match[0];
    const key = `${keyPrefix}-${tokenIndex}`;
    tokenIndex += 1;

    if (token.startsWith("`") && token.endsWith("`")) {
      nodes.push(
        <code key={key} className="askllm-md-code">
          {token.slice(1, -1)}
        </code>
      );
    } else if (token.startsWith("***") && token.endsWith("***")) {
      nodes.push(
        <strong key={key}>
          <em>{renderInline(token.slice(3, -3), key)}</em>
        </strong>
      );
    } else if (
      (token.startsWith("**") && token.endsWith("**")) ||
      (token.startsWith("__") && token.endsWith("__"))
    ) {
      nodes.push(
        <strong key={key}>{renderInline(token.slice(2, -2), key)}</strong>
      );
    } else if (token.startsWith("~~") && token.endsWith("~~")) {
      nodes.push(<del key={key}>{renderInline(token.slice(2, -2), key)}</del>);
    } else if (
      (token.startsWith("*") && token.endsWith("*")) ||
      (token.startsWith("_") && token.endsWith("_"))
    ) {
      nodes.push(<em key={key}>{renderInline(token.slice(1, -1), key)}</em>);
    } else if (token.startsWith("[")) {
      const linkMatch = /^\[([^\]]+)\]\(([^)\s]+)\)$/.exec(token);
      if (linkMatch && SAFE_LINK_RE.test(linkMatch[2])) {
        nodes.push(
          <a
            key={key}
            className="askllm-md-link"
            href={linkMatch[2]}
            target="_blank"
            rel="noopener noreferrer"
          >
            {renderInline(linkMatch[1], key)}
          </a>
        );
      } else {
        nodes.push(token);
      }
    } else {
      nodes.push(token);
    }

    lastIndex = match.index + token.length;
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }

  return nodes;
}

function parseList(
  lines: string[],
  startIndex: number
): { block: ListBlock; nextIndex: number } {
  const firstMatch = LIST_ITEM_RE.exec(lines[startIndex])!;
  const baseIndent = firstMatch[1].replace(/\t/g, "  ").length;
  const firstOrdered = /^\d+\.$/.test(firstMatch[2]);
  const block: ListBlock = {
    type: firstOrdered ? "ol" : "ul",
    start: firstOrdered ? parseInt(firstMatch[2], 10) : undefined,
    items: [],
  };

  let i = startIndex;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      const nextLine = lines[i + 1];
      if (nextLine && LIST_ITEM_RE.test(nextLine)) {
        const nextIndent = LIST_ITEM_RE.exec(nextLine)![1].replace(/\t/g, "  ").length;
        if (nextIndent >= baseIndent) {
          i += 1;
          continue;
        }
      }
      break;
    }

    const match = LIST_ITEM_RE.exec(line);
    if (!match) {
      const rawIndent = line.match(/^\s*/)?.[0].replace(/\t/g, "  ").length ?? 0;
      if (rawIndent > baseIndent && block.items.length > 0) {
        block.items[block.items.length - 1].content += ` ${line.trim()}`;
        i += 1;
        continue;
      }
      break;
    }

    const indent = match[1].replace(/\t/g, "  ").length;
    const isOrdered = /^\d+\.$/.test(match[2]);
    const listType = isOrdered ? "ol" : "ul";

    if (indent < baseIndent) break;

    if (indent > baseIndent && block.items.length > 0) {
      const nested = parseList(lines, i);
      block.items[block.items.length - 1].children.push(nested.block);
      i = nested.nextIndex;
      continue;
    }

    if (listType !== block.type) break;

    block.items.push({ content: match[3].trim(), children: [] });
    i += 1;
  }

  return { block, nextIndex: i };
}

function renderList(block: ListBlock, key: string): React.ReactNode {
  const Tag = block.type;
  const props = block.type === "ol" && block.start && block.start !== 1 ? { start: block.start } : {};
  return (
    <Tag key={key} className={`askllm-md-list askllm-md-${block.type}`} {...props}>
      {block.items.map((item, idx) => (
        <li key={`${key}-li-${idx}`}>
          {renderInline(item.content, `${key}-li-${idx}`)}
          {item.children.map((child, childIdx) =>
            renderList(child, `${key}-li-${idx}-child-${childIdx}`)
          )}
        </li>
      ))}
    </Tag>
  );
}

function isBlockStart(lines: string[], index: number): boolean {
  const line = lines[index];
  if (!line.trim()) return true;
  if (FENCE_RE.test(line)) return true;
  if (HEADING_RE.test(line)) return true;
  if (HR_RE.test(line)) return true;
  if (LIST_ITEM_RE.test(line)) return true;
  if (BLOCKQUOTE_RE.test(line)) return true;
  if (
    line.includes("|") &&
    index + 1 < lines.length &&
    isTableSeparator(lines[index + 1])
  ) {
    return true;
  }
  return false;
}

export function MarkdownMessage({ content }: { content: string }) {
  const lines = content.replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    if (!line.trim()) {
      i += 1;
      continue;
    }

    // Fenced code block
    const fenceMatch = FENCE_RE.exec(line);
    if (fenceMatch) {
      const language = fenceMatch[2];
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) {
        codeLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1;
      blocks.push(
        <div key={`code-${blocks.length}`} className="askllm-md-codeblock">
          {language && <span className="askllm-md-code-lang">{language}</span>}
          <pre>
            <code>{codeLines.join("\n")}</code>
          </pre>
        </div>
      );
      continue;
    }

    // Horizontal rule
    if (HR_RE.test(line)) {
      blocks.push(<hr key={`hr-${blocks.length}`} className="askllm-md-hr" />);
      i += 1;
      continue;
    }

    // Heading
    const headingMatch = HEADING_RE.exec(line);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const text = headingMatch[2].trim();
      const key = `h-${blocks.length}`;
      if (level <= 2) {
        blocks.push(
          <h3 key={key} className="askllm-md-h2">
            {renderInline(text, key)}
          </h3>
        );
      } else if (level === 3) {
        blocks.push(
          <h4 key={key} className="askllm-md-h3">
            {renderInline(text, key)}
          </h4>
        );
      } else {
        blocks.push(
          <h5 key={key} className="askllm-md-h4">
            {renderInline(text, key)}
          </h5>
        );
      }
      i += 1;
      continue;
    }

    // Table
    if (
      line.includes("|") &&
      i + 1 < lines.length &&
      isTableSeparator(lines[i + 1])
    ) {
      const headers = splitTableRow(line);
      const alignments = parseAlignments(lines[i + 1]);
      const rows: string[][] = [];
      i += 2;
      while (i < lines.length && lines[i].trim() && lines[i].includes("|")) {
        rows.push(splitTableRow(lines[i]));
        i += 1;
      }
      const key = `table-${blocks.length}`;
      blocks.push(
        <div key={key} className="askllm-md-table-wrap">
          <table className="askllm-md-table">
            <thead>
              <tr>
                {headers.map((cell, cIdx) => (
                  <th
                    key={`${key}-th-${cIdx}`}
                    style={alignments[cIdx] ? { textAlign: alignments[cIdx] } : undefined}
                  >
                    {renderInline(cell, `${key}-th-${cIdx}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rIdx) => (
                <tr key={`${key}-tr-${rIdx}`}>
                  {headers.map((_, cIdx) => (
                    <td
                      key={`${key}-td-${rIdx}-${cIdx}`}
                      style={alignments[cIdx] ? { textAlign: alignments[cIdx] } : undefined}
                    >
                      {renderInline(row[cIdx] ?? "", `${key}-td-${rIdx}-${cIdx}`)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    // Blockquote
    if (BLOCKQUOTE_RE.test(line)) {
      const quoteLines: string[] = [];
      while (i < lines.length && BLOCKQUOTE_RE.test(lines[i])) {
        quoteLines.push(BLOCKQUOTE_RE.exec(lines[i])![1]);
        i += 1;
      }
      blocks.push(
        <blockquote key={`bq-${blocks.length}`} className="askllm-md-quote">
          <MarkdownMessage content={quoteLines.join("\n")} />
        </blockquote>
      );
      continue;
    }

    // List
    if (LIST_ITEM_RE.test(line)) {
      const { block, nextIndex } = parseList(lines, i);
      blocks.push(renderList(block, `list-${blocks.length}`));
      i = nextIndex;
      continue;
    }

    // Paragraph
    const paraLines: string[] = [line.trim()];
    i += 1;
    while (i < lines.length && !isBlockStart(lines, i)) {
      paraLines.push(lines[i].trim());
      i += 1;
    }
    const key = `p-${blocks.length}`;
    blocks.push(
      <p key={key} className="askllm-md-p">
        {paraLines.map((pLine, pIdx) => (
          <React.Fragment key={`${key}-l-${pIdx}`}>
            {pIdx > 0 && <br />}
            {renderInline(pLine, `${key}-l-${pIdx}`)}
          </React.Fragment>
        ))}
      </p>
    );
  }

  return <div className="askllm-md">{blocks}</div>;
}
