#!/usr/bin/env node
// SPDX-License-Identifier: MIT-0
import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

/**
 * Prose check for Markdown. It applies three plain-language rules and prints each finding as
 * `path:line: CODE severity: message`. By default it only advises: the exit code is 0. With a
 * limit it is a ratchet: it fails when the count rises above the limit.
 * The rules live in `docs/COMMUNICATION_RULES.md`: plain language in section 2, diagrams in
 * section 3. `docs/STYLE_GUIDE.md` sections 8 and 9 link there and add the docs-only parts.
 *
 *   node scripts/docs-prose.mjs [--min-severity notice|warning] [--quiet] [--max-issues N]
 *                               [--ratchet] [FILE...]
 *
 * With no file it reads every `.md` file under the working directory, except the folders in
 * `SKIPPED_DIRS` (`.git/` and the folders that `.gitignore` keeps out of git, such as
 * `node_modules/` and `artefacts/`), and the root `CHANGELOG.md`: release-please writes it from
 * the commit subjects, so fix its prose in the commit, not in the file.
 *
 * Exit codes:
 *   0  advisory (no limit), or the count is at or below the limit.
 *   1  more issues are shown than the limit allows (`--max-issues N`, or `--ratchet`).
 *   2  a bad `--max-issues` value, or a fault in the script.
 *
 * `--ratchet` counts warnings only (`--min-severity warning`) against `WARNING_LIMIT`, so notices
 * stay advice: a sentence of 26 to 40 words is often the clearest one. `npm run docs:prose:ratchet`
 * runs it, in `npm run check` and in CI. The limit lives here, not in `package.json`, so a
 * readiness audit does not read it as the lint budget of the code.
 *
 * Rules:
 *   PL001  a sentence has more than 25 words (a notice), more than 40 words (a warning), or a
 *          numbered step has more than 20 words (a warning).
 *   PL002  a vague or padded word from VAGUE (a warning).
 *   PL003  an explanation or tutorial page has no Mermaid block (a warning).
 *
 * Only prose is read: paragraphs, list items and blockquotes. Fenced code, tables, headings, HTML
 * comments and inline code spans are skipped. A region between `<!-- prose-check off -->` and
 * `<!-- prose-check on -->` is skipped, for a deliberate bad example. A file that cannot be read is
 * reported as a warning line (code READ).
 * The last line is `Summary: N issues in M files (W warnings, K notices)`.
 */

export const MAX_WORDS = 25;
export const MAX_WORDS_STEP = 20;
// A sentence this long is hard to follow even for a patient reader, so it is a warning, not a
// notice.
export const MAX_WORDS_WARNING = 40;

export const WARNING = 'warning';
export const NOTICE = 'notice';
export const SEVERITIES = [NOTICE, WARNING];

export const VAGUE = [
  'simply',
  'just',
  'obviously',
  'clearly',
  'basically',
  'easily',
  'utilize',
  'utilise',
  'leverage',
  'in order to',
  'and/or',
  'etc',
];

// Directories whose pages must carry a diagram. Index pages (README.md) are exempt.
export const DIAGRAM_DIRS = ['docs/explanation/', 'docs/tutorials/'];

// The folders `.gitignore` keeps out of git, and `.git`. CI never sees their Markdown, so a local
// `npm run check` must not count it either: scratch notes in `artefacts/` must not fail the gate.
export const SKIPPED_DIRS = [
  '.git',
  'node_modules',
  'dist',
  'dist-test',
  'coverage',
  '.agentic-tdd',
  'artefacts',
  'artifacts',
  '.idea',
];

// Files read only when named: release-please writes the changelog from the commit subjects.
export const SKIPPED_FILES = ['CHANGELOG.md'];

// The ratchet's limit: the count of warnings in this repository's Markdown when the limit was
// set. It only goes down. When you fix a warning, lower it in the same change; never raise it.
// The scaffold starts with 0: keep it there.
export const WARNING_LIMIT = 0;

const escapeRegExp = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const VAGUE_RE = new RegExp(
  `(?<![\\p{L}\\p{N}_/-])(${VAGUE.map(escapeRegExp).join('|')})(?![\\p{L}\\p{N}_/-])`,
  'giu',
);

const FENCE = /^\s*(```|~~~)/;
const MERMAID = /^\s*(```|~~~)\s*mermaid\b/;
const OFF = '<!-- prose-check off -->';
const ON = '<!-- prose-check on -->';
const LIST_ITEM = /^\s*(?:[-*+]|(\d+)[.)])\s+/;
const CODE_SPAN = /(`+)(.+?)\1/g;
const IMAGE = /!\[[^\]]*\]\([^)]*\)/g;
const LINK = /\[([^\]]*)\]\([^)]*\)/g;
const REF_LINK = /\[([^\]]*)\]\[[^\]]*\]/g;
const URL_RE = /<?https?:\/\/\S+>?/g;
const HTML_TAG = /<\/?[a-zA-Z][^>]*>/g;
const ALERT = /^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*/;
const SENTENCE_END = /(?<=[.!?])["')\]]*\s+(?=[A-Z0-9`(["*_])/;
const WORD = /[A-Za-z0-9]/;
const RULE_LINE = /^[-*_=\s]{3,}$/;

/**
 * @typedef {{ path: string, line: number, code: string, severity: string, message: string }} Issue
 */

/**
 * Format one issue as `path:line: CODE severity: message`.
 *
 * @param {Issue} issue
 * @returns {string}
 */
export function formatIssue(issue) {
  return `${issue.path}:${issue.line}: ${issue.code} ${issue.severity}: ${issue.message}`;
}

/**
 * True for an explanation page or a tutorial (not an index `README.md`).
 *
 * @param {string} filePath
 * @returns {boolean}
 */
export function needsDiagram(filePath) {
  const posix = filePath.split(path.sep).join('/').replaceAll('\\', '/');
  if (posix.split('/').pop() === 'README.md') return false;
  return DIAGRAM_DIRS.some((dir) => `/${posix}`.includes(`/${dir}`));
}

/** Prose without markup: a code span or a URL counts as one word, a link as its text. */
function clean(text) {
  return text
    .replace(CODE_SPAN, ' CODE ')
    .replace(IMAGE, ' ')
    .replace(LINK, '$1')
    .replace(REF_LINK, '$1')
    .replace(URL_RE, ' URL ')
    .replace(HTML_TAG, ' ')
    .replaceAll('**', '')
    .replaceAll('__', '');
}

/**
 * Prose blocks (paragraphs, list items, blockquote paragraphs) and whether a Mermaid block exists.
 *
 * @param {string[]} lines
 * @returns {{ blocks: { line: number, text: string, step: boolean }[], hasMermaid: boolean }}
 */
function readBlocks(lines) {
  const blocks = [];
  let hasMermaid = false;
  let inFence = false;
  let inComment = false;
  let off = false;
  let current = null;

  const close = () => {
    if (current !== null && current.text.trim() !== '') blocks.push(current);
    current = null;
  };

  for (let index = 0; index < lines.length; index++) {
    const number = index + 1;
    const line = lines[index];
    let stripped = line.trim();
    if (FENCE.test(line)) {
      if (!inFence && MERMAID.test(line)) hasMermaid = true;
      inFence = !inFence;
      close();
      continue;
    }
    if (inFence) continue;
    if (stripped === OFF) {
      off = true;
      close();
      continue;
    }
    if (stripped === ON) {
      off = false;
      continue;
    }
    if (off) continue;
    if (inComment) {
      if (line.includes('-->')) inComment = false;
      continue;
    }
    if (stripped.startsWith('<!--')) {
      if (!stripped.includes('-->')) inComment = true;
      close();
      continue;
    }
    let quote = false;
    while (stripped.startsWith('>')) {
      quote = true;
      stripped = stripped.slice(1).trim();
    }
    if (quote) stripped = stripped.replace(ALERT, '');
    if (
      stripped === '' ||
      stripped.startsWith('#') ||
      stripped.startsWith('|') ||
      RULE_LINE.test(stripped)
    ) {
      close();
      continue;
    }
    const item = LIST_ITEM.exec(stripped);
    if (item) {
      close();
      current = { line: number, text: stripped.slice(item[0].length), step: item[1] !== undefined };
      continue;
    }
    if (current === null) {
      current = { line: number, text: stripped, step: false };
    } else {
      current.text += ` ${stripped}`;
    }
  }
  close();
  return { blocks, hasMermaid };
}

function sentences(text) {
  return text.split(SENTENCE_END).filter((s) => s.trim() !== '');
}

function countWords(sentence) {
  return sentence.split(/\s+/).filter((token) => WORD.test(token)).length;
}

/**
 * All issues in one file's text.
 *
 * @param {string} filePath
 * @param {string} content
 * @returns {Issue[]}
 */
export function checkText(filePath, content) {
  /** @type {Issue[]} */
  const issues = [];
  const { blocks, hasMermaid } = readBlocks(content.split(/\r\n|\r|\n/));
  for (const block of blocks) {
    const prose = clean(block.text);
    const limit = block.step ? MAX_WORDS_STEP : MAX_WORDS;
    for (const sentence of sentences(prose)) {
      const words = countWords(sentence);
      if (words > limit) {
        const kind = block.step ? 'step' : 'sentence';
        const severity = block.step || words > MAX_WORDS_WARNING ? WARNING : NOTICE;
        issues.push({
          path: filePath,
          line: block.line,
          code: 'PL001',
          severity,
          message: `${kind} has ${words} words (limit ${limit})`,
        });
      }
    }
    for (const match of prose.matchAll(VAGUE_RE)) {
      issues.push({
        path: filePath,
        line: block.line,
        code: 'PL002',
        severity: WARNING,
        message: `vague word '${match[1]}'`,
      });
    }
  }
  if (needsDiagram(filePath) && !hasMermaid) {
    issues.push({
      path: filePath,
      line: 1,
      code: 'PL003',
      severity: WARNING,
      message: 'explanation or tutorial page without a Mermaid diagram',
    });
  }
  return issues;
}

/**
 * Every `.md` file under `root`, as sorted POSIX paths relative to `root`. It skips `SKIPPED_DIRS`
 * at any depth and `SKIPPED_FILES` at the root.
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
      } else if (entry.isFile() && entry.name.endsWith('.md') && !SKIPPED_FILES.includes(child)) {
        found.push(child);
      }
    }
  };
  walk('');
  return found.sort();
}

const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

/**
 * `Summary: N issues in M files (W warnings, K notices)`.
 *
 * @param {{ warning: number, notice: number }} counts
 * @param {number} files
 * @returns {string}
 */
export function summary(counts, files) {
  const total = counts.warning + counts.notice;
  const detail = `${plural(counts.warning, 'warning')}, ${plural(counts.notice, 'notice')}`;
  return `Summary: ${plural(total, 'issue')} in ${plural(files, 'file')} (${detail})`;
}

function errorMessage(err) {
  return err instanceof Error ? err.message : String(err);
}

/**
 * @typedef {{ files: string[], quiet: boolean, minSeverity: string,
 *   maxIssues: number | null, ratchet: boolean }} Options
 */

// The options that take a value, as `--name value` or `--name=value`.
const VALUED = ['--min-severity', '--max-issues'];

/**
 * Set a valued option. A bad `--min-severity` is reported on stderr and ignored. A bad
 * `--max-issues` sets NaN, which `main` turns into exit 2: a limit it cannot read must not pass.
 *
 * @param {Options} options
 * @param {string} name
 * @param {string | undefined} given
 */
function setOption(options, name, given) {
  if (name === '--max-issues') {
    options.maxIssues = /^\d+$/.test(given ?? '') ? Number(given) : Number.NaN;
  } else if (given !== undefined && SEVERITIES.includes(given)) {
    options.minSeverity = given;
  } else {
    console.error(`docs-prose: ignoring bad --min-severity '${given}' (use notice or warning)`);
  }
}

/**
 * Split the arguments into options and files. An unknown option is reported on stderr and
 * ignored. `--ratchet` sets the minimum severity to `warning` and the limit to `WARNING_LIMIT`,
 * whatever the other options say.
 *
 * @param {string[]} argv
 * @returns {Options}
 */
export function parseArgs(argv) {
  /** @type {Options} */
  const options = {
    files: [],
    quiet: false,
    minSeverity: NOTICE,
    maxIssues: null,
    ratchet: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    const name = arg.split('=')[0];
    if (VALUED.includes(name)) {
      setOption(options, name, arg.includes('=') ? arg.slice(name.length + 1) : argv[++i]);
    } else if (arg === '--quiet' || arg === '-q') {
      options.quiet = true;
    } else if (arg === '--ratchet') {
      options.ratchet = true;
    } else if (arg.startsWith('--')) {
      console.error(`docs-prose: ignoring unknown option '${arg}'`);
    } else {
      options.files.push(arg);
    }
  }
  if (options.ratchet) {
    options.minSeverity = WARNING;
    options.maxIssues = WARNING_LIMIT;
  }
  return options;
}

/**
 * Entry point. It prints the findings and the summary. It returns 0, or 1 when more issues are
 * shown than the limit allows, or 2 for a bad `--max-issues` value.
 *
 * @param {string[]} [argv]
 * @param {string} [cwd]
 * @returns {number}
 */
export function main(argv = process.argv.slice(2), cwd = process.cwd()) {
  const { files: given, quiet, minSeverity, maxIssues, ratchet } = parseArgs(argv);
  if (Number.isNaN(maxIssues)) {
    console.error('docs-prose: --max-issues needs a whole number, 0 or more');
    return 2;
  }
  const files = given.length > 0 ? given : collectMarkdownFiles(cwd);
  const shown = SEVERITIES.slice(SEVERITIES.indexOf(minSeverity));
  const counts = { warning: 0, notice: 0 };
  for (const file of files) {
    const display = file.split(path.sep).join('/');
    let issues;
    try {
      const content = readFileSync(path.resolve(cwd, file), 'utf8');
      issues = checkText(display, content);
    } catch (err) {
      issues = [
        {
          path: display,
          line: 1,
          code: 'READ',
          severity: WARNING,
          message: `cannot read file: ${errorMessage(err)}`,
        },
      ];
    }
    for (const issue of issues.filter((i) => shown.includes(i.severity))) {
      counts[issue.severity] += 1;
      if (!quiet) console.log(formatIssue(issue));
    }
  }
  console.log(summary(counts, files.length));
  return verdict(counts.warning + counts.notice, maxIssues, ratchet);
}

/**
 * The exit code for a count against a limit, with a line on stderr when the count is over the
 * limit, or under it in ratchet mode (then the limit can go down).
 *
 * @param {number} total
 * @param {number | null} maxIssues
 * @param {boolean} [ratchet]
 * @returns {number}
 */
export function verdict(total, maxIssues, ratchet = false) {
  if (maxIssues === null) return 0;
  if (total > maxIssues) {
    console.error(`docs-prose: ${plural(total, 'issue')}, more than the limit of ${maxIssues}.`);
    console.error('docs-prose: fix the new ones; never raise the limit.');
    return 1;
  }
  if (ratchet && total < maxIssues) {
    console.error(`docs-prose: ${plural(total, 'warning')}, below the limit of ${maxIssues}.`);
    console.error(`docs-prose: lower WARNING_LIMIT in scripts/docs-prose.mjs to ${total}.`);
  }
  return 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    process.exitCode = main();
  } catch (err) {
    // A fault must not pass for a clean run when the check is a gate.
    console.error(`docs-prose: ${errorMessage(err)}`);
    process.exitCode = 2;
  }
}
