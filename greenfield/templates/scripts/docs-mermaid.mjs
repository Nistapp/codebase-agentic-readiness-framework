#!/usr/bin/env node
// SPDX-License-Identifier: MIT-0
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

import { collectMarkdownFiles } from './docs-prose.mjs';

/**
 * Render check for the Mermaid diagrams in Markdown. It renders each fenced `mermaid` block with
 * the Mermaid CLI (`mmdc` from `@mermaid-js/mermaid-cli`, pinned in `package.json`). A diagram
 * that does not parse fails the check.
 *
 *   node scripts/docs-mermaid.mjs [--no-sandbox] [FILE...]
 *
 * With no file it reads the Markdown that `scripts/docs-prose.mjs` reads: every `.md` file under
 * the working directory, except the folders that `.gitignore` keeps out of git.
 *
 * `--no-sandbox` starts the headless browser without its sandbox. A CI runner that restricts user
 * namespaces needs it, such as GitHub's Ubuntu runners. `DOCS_MERMAID_NO_SANDBOX=true` does the
 * same for a run inside `npm run check`.
 *
 * Rules:
 *   MMD001  a Mermaid block does not render. The first lines of the CLI's error follow.
 *
 * Each finding is printed as `path:line: CODE message`; the line is the block's opening fence.
 * The last line is `Summary: N of M Mermaid blocks render in F files`.
 * The exit code is 1 when a block does not render, 2 when the CLI is missing or the script
 * faults, and 0 otherwise.
 */

export const CODE = 'MMD001';
export const NO_SANDBOX_ENV = 'DOCS_MERMAID_NO_SANDBOX';
// The CLI's error starts with the parser's message; the rest is a browser stack trace.
export const ERROR_LINES = 8;

const OPEN_FENCE = /^ {0,3}(`{3,}|~{3,})\s*mermaid\s*$/;

/**
 * @typedef {{ path: string, line: number, source: string }} Block
 * @typedef {{ workdir: string, index: number, source: string, config: string | null }} Job
 */

/**
 * True when `line` closes a fence opened with `fence`: only the fence's character, at least as
 * many of it.
 *
 * @param {string} line
 * @param {string} fence
 * @returns {boolean}
 */
function closes(line, fence) {
  const stripped = line.trim();
  return stripped.length >= fence.length && [...stripped].every((char) => char === fence[0]);
}

/**
 * Every fenced Mermaid block of a Markdown text, in order, with the line of its opening fence. A
 * block that is never closed runs to the end of the text.
 *
 * @param {string} content
 * @returns {{ line: number, source: string }[]}
 */
export function extractBlocks(content) {
  const lines = content.split(/\r\n|\r|\n/);
  const blocks = [];
  let index = 0;
  while (index < lines.length) {
    const open = OPEN_FENCE.exec(lines[index]);
    index += 1;
    if (!open) continue;
    const line = index;
    const body = [];
    while (index < lines.length && !closes(lines[index], open[1])) {
      body.push(lines[index]);
      index += 1;
    }
    blocks.push({ line, source: `${body.join('\n')}\n` });
    index += 1;
  }
  return blocks;
}

/**
 * True when the browser starts without its sandbox: `--no-sandbox` is given, or the environment
 * variable `DOCS_MERMAID_NO_SANDBOX` is `1` or `true`.
 *
 * @param {string[]} argv
 * @param {Record<string, string | undefined>} env
 * @returns {boolean}
 */
export function wantsNoSandbox(argv, env) {
  const value = (env[NO_SANDBOX_ENV] ?? '').toLowerCase();
  return argv.includes('--no-sandbox') || value === '1' || value === 'true';
}

/**
 * The path of the `mmdc` script in `node_modules`, from the `bin` field of the CLI's manifest.
 * Node runs it directly, so no shell is needed on any platform.
 *
 * @param {string} cwd
 * @returns {string}
 */
export function mmdcScript(cwd) {
  const dir = path.join(cwd, 'node_modules', '@mermaid-js', 'mermaid-cli');
  let manifest;
  try {
    manifest = JSON.parse(readFileSync(path.join(dir, 'package.json'), 'utf8'));
  } catch {
    throw new Error('the Mermaid CLI is not installed; run npm ci');
  }
  const bin = typeof manifest.bin === 'string' ? manifest.bin : manifest.bin?.mmdc;
  if (typeof bin !== 'string') throw new Error('@mermaid-js/mermaid-cli names no mmdc script');
  return path.join(dir, bin);
}

/**
 * A renderer that runs `mmdc` on one block. It returns null when the block renders, else the
 * first lines of the CLI's error output.
 *
 * @param {string} script  the `mmdc` script, from `mmdcScript`
 * @returns {(job: Job) => string | null}
 */
export function mmdcRenderer(script) {
  return (job) => {
    const input = path.join(job.workdir, `block-${job.index}.mmd`);
    const output = path.join(job.workdir, `block-${job.index}.svg`);
    writeFileSync(input, job.source, 'utf8');
    const args = [script, '--quiet', '-i', input, '-o', output];
    if (job.config !== null) args.push('-p', job.config);
    const result = spawnSync(process.execPath, args, { encoding: 'utf8' });
    if (result.status === 0) return null;
    const text = (result.stderr || result.stdout || '').trim();
    const lines = text.split(/\r\n|\r|\n/).slice(0, ERROR_LINES);
    return lines.join('\n') || `mmdc exited ${result.status ?? 'without a status'}`;
  };
}

/**
 * One finding: `path:line: MMD001 Mermaid block does not render`, then the error, indented.
 *
 * @param {Block} block
 * @param {string} error
 * @returns {string}
 */
export function formatIssue(block, error) {
  const detail = error.replace(/^/gm, '    ');
  return `${block.path}:${block.line}: ${CODE} Mermaid block does not render\n${detail}`;
}

const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

/**
 * `Summary: N of M Mermaid blocks render in F files`.
 *
 * @param {number} rendered
 * @param {number} blocks
 * @param {number} files
 * @returns {string}
 */
export function summary(rendered, blocks, files) {
  const counted = plural(blocks, 'Mermaid block');
  return `Summary: ${rendered} of ${counted} render in ${plural(files, 'file')}`;
}

/**
 * Every Mermaid block of the files, each with the file's POSIX path.
 *
 * @param {string[]} files
 * @param {string} cwd
 * @returns {Block[]}
 */
export function collectBlocks(files, cwd) {
  const blocks = [];
  for (const file of files) {
    const display = file.split(path.sep).join('/');
    const content = readFileSync(path.resolve(cwd, file), 'utf8');
    for (const block of extractBlocks(content)) blocks.push({ path: display, ...block });
  }
  return blocks;
}

/**
 * Entry point. It renders every block, prints each one that does not render and the summary, and
 * returns 1 when a block does not render.
 *
 * @param {string[]} [argv]
 * @param {string} [cwd]
 * @param {Record<string, string | undefined>} [env]
 * @param {((job: Job) => string | null) | null} [render]  the renderer; `mmdc` when null
 * @returns {number}
 */
export function main(
  argv = process.argv.slice(2),
  cwd = process.cwd(),
  env = process.env,
  render = null,
) {
  const given = argv.filter((arg) => !arg.startsWith('--'));
  for (const arg of argv.filter((a) => a.startsWith('--') && a !== '--no-sandbox')) {
    console.error(`docs-mermaid: ignoring unknown option '${arg}'`);
  }
  const files = given.length > 0 ? given : collectMarkdownFiles(cwd);
  const blocks = collectBlocks(files, cwd);
  if (blocks.length === 0) {
    console.log(summary(0, 0, files.length));
    return 0;
  }
  const renderer = render ?? mmdcRenderer(mmdcScript(cwd));
  const workdir = mkdtempSync(path.join(os.tmpdir(), 'docs-mermaid-'));
  let failures = 0;
  try {
    let config = null;
    if (wantsNoSandbox(argv, env)) {
      config = path.join(workdir, 'puppeteer.json');
      writeFileSync(config, JSON.stringify({ args: ['--no-sandbox'] }), 'utf8');
    }
    for (let index = 0; index < blocks.length; index++) {
      const error = renderer({ workdir, index, source: blocks[index].source, config });
      if (error === null) continue;
      failures += 1;
      console.log(formatIssue(blocks[index], error));
    }
  } finally {
    rmSync(workdir, { recursive: true, force: true });
  }
  console.log(summary(blocks.length - failures, blocks.length, files.length));
  return failures > 0 ? 1 : 0;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    process.exitCode = main();
  } catch (err) {
    // A fault must not pass for a clean run when the check is a gate.
    console.error(`docs-mermaid: ${err instanceof Error ? err.message : String(err)}`);
    process.exitCode = 2;
  }
}
