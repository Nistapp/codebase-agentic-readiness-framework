// SPDX-License-Identifier: MIT-0
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { after, before, describe, it } from 'node:test';

import {
  extractBlocks,
  formatIssue,
  main,
  mmdcScript,
  summary,
  wantsNoSandbox,
} from './docs-mermaid.mjs';

const DIAGRAM = '```mermaid\nflowchart LR\n  A --> B\n```\n';

describe('extractBlocks', () => {
  it('finds each Mermaid block with the line of its opening fence', () => {
    const text = `# Page\n\n${DIAGRAM}\nText.\n\n~~~~ mermaid\nsequenceDiagram\n~~~~\n`;
    assert.deepEqual(extractBlocks(text), [
      { line: 3, source: 'flowchart LR\n  A --> B\n' },
      { line: 10, source: 'sequenceDiagram\n' },
    ]);
  });

  it('skips other fences and a fence with more after the word', () => {
    const text = '```js\nconst a = 1;\n```\n\n```mermaid title\nx\n```\n';
    assert.deepEqual(extractBlocks(text), []);
  });

  it('runs a block that is never closed to the end', () => {
    const blocks = extractBlocks('```mermaid\ngraph TD\n');
    assert.deepEqual(blocks, [{ line: 1, source: 'graph TD\n\n' }]);
  });
});

describe('options and output', () => {
  it('reads the flag and the environment variable', () => {
    assert.equal(wantsNoSandbox(['--no-sandbox'], {}), true);
    assert.equal(wantsNoSandbox([], { DOCS_MERMAID_NO_SANDBOX: 'true' }), true);
    assert.equal(wantsNoSandbox([], { DOCS_MERMAID_NO_SANDBOX: '1' }), true);
    assert.equal(wantsNoSandbox([], { DOCS_MERMAID_NO_SANDBOX: 'no' }), false);
    assert.equal(wantsNoSandbox([], {}), false);
  });

  it('formats a finding and the summary', () => {
    const block = { path: 'docs/a.md', line: 3, source: 'x\n' };
    assert.equal(
      formatIssue(block, 'Parse error\nExpecting'),
      'docs/a.md:3: MMD001 Mermaid block does not render\n    Parse error\n    Expecting',
    );
    assert.equal(summary(1, 2, 1), 'Summary: 1 of 2 Mermaid blocks render in 1 file');
  });
});

describe('main', () => {
  let root;

  before(() => {
    root = fs.mkdtempSync(path.join(os.tmpdir(), 'docs-mermaid-test-'));
    fs.mkdirSync(path.join(root, 'docs'));
    fs.writeFileSync(path.join(root, 'docs', 'a.md'), `# A\n\n${DIAGRAM}`);
    fs.writeFileSync(path.join(root, 'b.md'), '# B\n\nNo diagram.\n');
  });

  after(() => {
    fs.rmSync(root, { recursive: true, force: true });
  });

  it('renders each block and passes when every block renders', () => {
    const jobs = [];
    const code = main([], root, {}, (job) => {
      jobs.push(job);
      return null;
    });
    assert.equal(code, 0);
    assert.deepEqual(jobs.map((job) => job.source), ['flowchart LR\n  A --> B\n']);
    assert.equal(jobs[0].config, null);
  });

  it('fails on a block that does not render', () => {
    assert.equal(main([], root, {}, () => 'Parse error'), 1);
  });

  it('starts the browser without its sandbox when asked', () => {
    let config = null;
    main(['--no-sandbox'], root, {}, (job) => {
      config = JSON.parse(fs.readFileSync(job.config, 'utf8'));
      return null;
    });
    assert.deepEqual(config, { args: ['--no-sandbox'] });
  });

  it('passes a file with no Mermaid block without the CLI', () => {
    assert.equal(main([path.join(root, 'b.md')], root, {}, null), 0);
  });

  it('reads the mmdc script from the manifest of the CLI', () => {
    const dir = path.join(root, 'node_modules', '@mermaid-js', 'mermaid-cli');
    fs.mkdirSync(dir, { recursive: true });
    const manifest = JSON.stringify({ bin: { mmdc: 'src/cli.js' } });
    fs.writeFileSync(path.join(dir, 'package.json'), manifest);
    assert.equal(mmdcScript(root), path.join(dir, 'src', 'cli.js'));
  });

  it('fails with a hint when the CLI is not installed', () => {
    assert.throws(() => mmdcScript(path.join(root, 'none')), /run npm ci/);
  });
});
