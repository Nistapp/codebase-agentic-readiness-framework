// SPDX-License-Identifier: MIT-0
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, before, describe, it } from 'node:test';

import {
  anchors,
  checkFile,
  collectMarkdownFiles,
  links,
  main,
  slug,
  summary,
} from './docs-links.mjs';

const GUIDE = [
  '# Guide',
  '## Branch Hygiene & Automated Cleanup',
  '## `npm run check`',
  '## Notes',
  '## Notes',
].join('\n\n');

describe('slug and anchors', () => {
  it('builds GitHub heading anchors', () => {
    assert.equal(slug('Branch Hygiene & Automated Cleanup'), 'branch-hygiene--automated-cleanup');
    assert.equal(slug('2. Plain-language rules'), '2-plain-language-rules');
    assert.equal(slug('`npm run check`'), 'npm-run-check');
  });

  it('numbers a repeated heading and reads id attributes', () => {
    const found = anchors(GUIDE);
    assert.equal(found.size, 5);
    for (const name of ['guide', 'notes', 'notes-1', 'npm-run-check']) assert.ok(found.has(name));
    assert.ok(anchors('<a id="top"></a>\n').has('top'));
  });

  it('reads setext headings', () => {
    const found = anchors('Main Title\n==========\n\nSub part\n---\n\n---\n\ntext\n');
    assert.deepEqual([...found].sort(), ['main-title', 'sub-part']);
  });
});

describe('links', () => {
  it('reads inline links and reference definitions with their lines', () => {
    const found = links('[a](x.md)\n\n[b]: <y.md>\n');
    assert.deepEqual(found.map((l) => `${l.line}:${l.target}`), ['1:x.md', '3:y.md']);
  });

  it('does not read a footnote definition as a link', () => {
    assert.deepEqual(links('A note.[^1]\n\n[^1]: See the note.\n'), []);
  });

  it('skips code spans, fenced code and comments', () => {
    assert.deepEqual(links('`[a](x.md)`\n<!-- [b](y.md) -->\n```md\n[c](z.md)\n```\n'), []);
  });
});

describe('checkFile and main', () => {
  let root;

  before(() => {
    root = fs.mkdtempSync(path.join(os.tmpdir(), 'docs-links-'));
    fs.mkdirSync(path.join(root, 'docs'));
    fs.writeFileSync(path.join(root, 'docs', 'guide.md'), GUIDE);
    fs.mkdirSync(path.join(root, 'node_modules'));
    fs.writeFileSync(path.join(root, 'node_modules', 'a.md'), '[a](gone.md)\n');
  });

  after(() => {
    fs.rmSync(root, { recursive: true, force: true });
  });

  const check = (text) => checkFile('README.md', text, path.join(root, 'README.md'), root);

  it('passes a good file, folder and anchor link, and skips external links', () => {
    const text = [
      '[a](docs/guide.md#branch-hygiene--automated-cleanup) [b](docs/) [c](#readme)',
      '[d](https://example.com/gone) [e](mailto:a@example.com)',
      '# Readme',
    ].join('\n\n');
    assert.deepEqual(check(text), []);
  });

  it('reports a missing file and a missing anchor', () => {
    const issues = check('[a](docs/missing.md)\n[b](docs/guide.md#nope)\n');
    assert.deepEqual(issues.map((i) => `${i.line}:${i.code}`), ['1:LNK001', '2:LNK002']);
  });

  it('walks the tree without the skipped folders', () => {
    assert.deepEqual(collectMarkdownFiles(root), ['docs/guide.md']);
  });

  it('returns 1 on a broken link and 0 on a clean tree', () => {
    const log = console.log;
    console.log = () => {};
    try {
      assert.equal(main([], root), 0);
      fs.writeFileSync(path.join(root, 'README.md'), '[a](gone.md)\n');
      assert.equal(main([], root), 1);
    } finally {
      console.log = log;
      fs.rmSync(path.join(root, 'README.md'), { force: true });
    }
  });

  it('summarises the count', () => {
    assert.equal(summary(1, 2), 'Summary: 1 broken link in 2 files');
  });
});
