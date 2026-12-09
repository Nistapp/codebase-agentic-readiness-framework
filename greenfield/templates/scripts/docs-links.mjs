#!/usr/bin/env node
// SPDX-License-Identifier: MIT-0
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

/**
 * Blocking check of the relative links in Markdown. It needs no network and no dependency.
 *
 *   node scripts/docs-links.mjs [FILE...]
 *
 * With no file it reads every `.md` file under the working directory, except `node_modules/`,
 * `dist/`, `coverage/`, `.git/` and `artefacts/`.
 *
 * Each inline link `[text](target)` and each reference definition `[label]: target` is read. A
 * footnote definition (`[^1]: text`) is not a link.
 * An external link (one with a scheme such as `https:` or `mailto:`, or starting with `//`) is
 * skipped: the network is flaky, so a dead external link never fails this check.
 *
 * Rules:
 *   LNK001  the file or folder a relative link names does not exist.
 *   LNK002  the anchor (`#part`) names no heading and no `id` or `name` attribute of the
 *           Markdown page it points at. Headings (`# Title`, or a line underlined with `===` or
 *           `---`) get GitHub's anchors.
 *
 * Fenced code, inline code spans and HTML comments are skipped. Each finding is printed as
 * `path:line: CODE message`, and the last line is `Summary: N broken links in M files`.
 * The exit code is 1 when a link is broken, and 0 otherwise.
 */

export const SKIPPED_DIRS = ['node_modules', 'dist', 'coverage', '.git', 'artefacts'];

const FENCE = /^\s*(```|~~~)/;
const CODE_SPAN = /(`+)[\s\S]*?\1/g;
const COMMENT = /<!--[\s\S]*?-->/g;
const INLINE_LINK = /!?\[[^\]]*\]\(\s*<?([^\s)>]*)>?[^)]*\)/g;
const REFERENCE = /^\s{0,3}\[(?!\^)[^\]]+\]:\s*<?([^\s>]+)>?/;
const SCHEME = /^[A-Za-z][A-Za-z0-9+.-]*:/;
const HEADING = /^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$/;
const SETEXT = /^\s{0,3}(?:=+|-+)\s*$/;
const HTML_ANCHOR = /<[a-zA-Z][^>]*\s(?:id|name)\s*=\s*["']([^"']+)["']/g;

/**
 * @typedef {{ path: string, line: number, code: string, message: string }} Issue
 */

/**
 * Format one issue as `path:line: CODE message`.
 *
 * @param {Issue} issue
 * @returns {string}
 */
export function formatIssue(issue) {
  return `${issue.path}:${issue.line}: ${issue.code} ${issue.message}`;
}

/**
 * GitHub's anchor for a heading text: lower case, markup and punctuation removed, each space a
 * hyphen.
 *
 * @param {string} text
 * @returns {string}
 */
export function slug(text) {
  return text
    .replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/<[^>]+>/g, '')
    .replaceAll('`', '')
    .toLowerCase()
    .replace(/[^\p{L}\p{M}\p{N}_ -]/gu, '')
    .replaceAll(' ', '-');
}

/**
 * The lines of a Markdown text, with fenced code and HTML comments blanked, so line numbers stay.
 *
 * @param {string} content
 * @returns {string[]}
 */
function proseLines(content) {
  const blank = (comment) => comment.replace(/[^\n]/g, ' ');
  const lines = content.replace(COMMENT, blank).split(/\r\n|\r|\n/);
  let inFence = false;
  return lines.map((line) => {
    if (FENCE.test(line)) {
      inFence = !inFence;
      return '';
    }
    return inFence ? '' : line;
  });
}

/**
 * Every anchor a Markdown page offers: its heading anchors, with GitHub's `-1`, `-2` suffix for a
 * repeated heading, and each `id` or `name` attribute. A heading is an ATX line (`# Title`) or a
 * setext one: the lines of a paragraph, underlined with a line of only `=` or only `-`.
 *
 * @param {string} content
 * @returns {Set<string>}
 */
export function anchors(content) {
  const found = new Set();
  const seen = new Map();
  const add = (text) => {
    const base = slug(text);
    const count = seen.get(base) ?? 0;
    seen.set(base, count + 1);
    found.add(count === 0 ? base : `${base}-${count}`);
  };
  let paragraph = [];
  for (const line of proseLines(content)) {
    const heading = HEADING.exec(line);
    if (heading) {
      add(heading[1]);
      paragraph = [];
    } else if (SETEXT.test(line)) {
      if (paragraph.length > 0) add(paragraph.join(' '));
      paragraph = [];
    } else if (line.trim() === '') {
      paragraph = [];
    } else {
      paragraph.push(line.trim());
    }
    for (const match of line.matchAll(HTML_ANCHOR)) found.add(match[1]);
  }
  return found;
}

/**
 * Each link target in a Markdown text, with its line, outside fenced code, code spans and
 * comments.
 *
 * @param {string} content
 * @returns {{ line: number, target: string }[]}
 */
export function links(content) {
  const found = [];
  const lines = proseLines(content);
  for (let index = 0; index < lines.length; index++) {
    const line = lines[index].replace(CODE_SPAN, (span) => ' '.repeat(span.length));
    const reference = REFERENCE.exec(line);
    if (reference) found.push({ line: index + 1, target: reference[1] });
    for (const match of line.matchAll(INLINE_LINK)) {
      found.push({ line: index + 1, target: match[1] });
    }
  }
  return found;
}

/** True for a link this check leaves alone: external, or empty. */
function isExternal(target) {
  return target === '' || SCHEME.test(target) || target.startsWith('//');
}

function decode(part) {
  try {
    return decodeURIComponent(part);
  } catch {
    return part;
  }
}

/**
 * The broken relative links of one file.
 *
 * @param {string} filePath  the path shown in each issue
 * @param {string} content   the file's text
 * @param {string} absolute  the file's absolute path
 * @param {string} root      the folder a link that starts with `/` is read from
 * @returns {Issue[]}
 */
export function checkFile(filePath, content, absolute, root) {
  /** @type {Issue[]} */
  const issues = [];
  const issue = (line, code, message) => ({ path: filePath, line, code, message });
  const own = anchors(content);
  for (const { line, target } of links(content)) {
    if (isExternal(target)) continue;
    const hash = target.indexOf('#');
    const pathPart = decode((hash === -1 ? target : target.slice(0, hash)).split('?')[0]);
    const anchor = hash === -1 ? '' : decode(target.slice(hash + 1));
    let resolved = absolute;
    if (pathPart !== '') {
      const base = pathPart.startsWith('/') ? root : path.dirname(absolute);
      resolved = path.join(base, pathPart);
      if (!existsSync(resolved)) {
        issues.push(issue(line, 'LNK001', `no such file: ${target}`));
        continue;
      }
    }
    if (anchor === '' || !resolved.toLowerCase().endsWith('.md')) continue;
    if (resolved !== absolute && statSync(resolved).isDirectory()) continue;
    const offered = resolved === absolute ? own : anchors(readFileSync(resolved, 'utf8'));
    if (!offered.has(anchor) && !offered.has(anchor.toLowerCase())) {
      issues.push(issue(line, 'LNK002', `no such anchor: ${target}`));
    }
  }
  return issues;
}

/**
 * Every `.md` file under `root`, as sorted POSIX paths relative to `root`. It skips `SKIPPED_DIRS`.
 *
 * @param {string} root
 * @returns {string[]}
 */
export function collectMarkdownFiles(root) {
  const found = [];
  const walk = (relative) => {
    let entries;
    try {
      entries = readdirSync(path.join(root, relative), { withFileTypes: true });
    } catch {
      return;
    }
    for (const entry of entries) {
      const child = relative === '' ? entry.name : `${relative}/${entry.name}`;
      if (entry.isDirectory()) {
        if (!SKIPPED_DIRS.includes(entry.name)) walk(child);
      } else if (entry.isFile() && entry.name.endsWith('.md')) {
        found.push(child);
      }
    }
  };
  walk('');
  return found.sort();
}

const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

/**
 * `Summary: N broken links in M files`.
 *
 * @param {number} broken
 * @param {number} files
 * @returns {string}
 */
export function summary(broken, files) {
  return `Summary: ${plural(broken, 'broken link')} in ${plural(files, 'file')}`;
}

function errorMessage(err) {
  return err instanceof Error ? err.message : String(err);
}

/**
 * Entry point. It prints each broken link and the summary, and returns 1 when a link is broken.
 *
 * @param {string[]} [argv]
 * @param {string} [cwd]
 * @returns {number}
 */
export function main(argv = process.argv.slice(2), cwd = process.cwd()) {
  const given = argv.filter((arg) => !arg.startsWith('--'));
  for (const arg of argv.filter((a) => a.startsWith('--'))) {
    console.error(`docs-links: ignoring unknown option '${arg}'`);
  }
  const files = given.length > 0 ? given : collectMarkdownFiles(cwd);
  let broken = 0;
  for (const file of files) {
    const display = file.split(path.sep).join('/');
    const absolute = path.resolve(cwd, file);
    let issues;
    try {
      issues = checkFile(display, readFileSync(absolute, 'utf8'), absolute, cwd);
    } catch (err) {
      const message = `cannot read file: ${errorMessage(err)}`;
      issues = [{ path: display, line: 1, code: 'READ', message }];
    }
    for (const issue of issues) console.log(formatIssue(issue));
    broken += issues.length;
  }
  console.log(summary(broken, files.length));
  return broken > 0 ? 1 : 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    process.exitCode = main();
  } catch (err) {
    console.error(`docs-links: ${errorMessage(err)}`);
    process.exitCode = 2;
  }
}
