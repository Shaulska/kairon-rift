import { readFile, writeFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { compile } from 'json-schema-to-typescript';

const directory = path.join(path.dirname(fileURLToPath(import.meta.url)), 'generated');
const check = process.argv.includes('--check');
const headers = '/* Generated from canonical Python models. Do not edit. */';
for (const [input, output] of [['core.schema.json', 'contracts.ts'], ['http.schema.json', 'http.ts']]) {
  const files = await readdir(directory);
  if (!files.includes(input)) continue;
  const schema = JSON.parse(await readFile(path.join(directory, input), 'utf8'));
  const content = await compile(schema, schema.title, {
    bannerComment: headers,
    unreachableDefinitions: true,
    additionalProperties: false,
    style: { singleQuote: true, semi: true, tabWidth: 2, printWidth: 100 },
  });
  const destination = path.join(directory, output);
  if (check) {
    let actual;
    try { actual = await readFile(destination, 'utf8'); } catch { actual = ''; }
    if (actual !== content) throw new Error(`${output} is stale; regenerate contracts`);
  } else {
    await writeFile(destination, content);
  }
  process.stdout.write(`${check ? 'Verified' : 'Generated'} ${output}\n`);
}
