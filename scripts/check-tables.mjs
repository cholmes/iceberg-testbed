// Is every table still readable by a browser? Writes STATUS.md.
//
// For each collection in the tree: fetch its metadata.json as a browser on
// another origin would, check the CORS header, then follow the current
// snapshot to its manifest list and ask for one byte range of it. A static
// Iceberg table is only as available as its least available file, and a
// Range request answered with the whole file is a slow table, not a broken
// one, so both are recorded.
//
//   node scripts/check-tables.mjs
import { readFile, writeFile, readdir } from 'node:fs/promises';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const ORIGIN = 'https://example.org';

async function collections(dir) {
  const found = [];
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    if (!entry.isDirectory() || entry.name.startsWith('.') || ['build', 'scripts', 'node_modules'].includes(entry.name)) continue;
    const path = join(dir, entry.name);
    try {
      found.push(JSON.parse(await readFile(join(path, 'collection.json'), 'utf8')));
    } catch {
      found.push(...(await collections(path)));
    }
  }
  return found;
}

async function probe(collection) {
  const url = collection['iceberg:metadata_location'];
  const row = { id: collection.id, url, status: '', cors: '', snapshots: '', current: '', range: '', note: '' };
  try {
    const response = await fetch(url, { headers: { Origin: ORIGIN } });
    row.status = String(response.status);
    row.cors = response.headers.get('access-control-allow-origin') ?? 'none';
    if (!response.ok) return row;
    // Snapshot ids exceed 2^53: compare them as text, never as numbers.
    const text = await response.text();
    const metadata = JSON.parse(text.replace(/("(?:snapshot-id|current-snapshot-id)"\s*:\s*)(-?\d+)/g, '$1"$2"'));
    row.snapshots = String(metadata.snapshots?.length ?? 0);
    const current = metadata.snapshots?.find((s) => s['snapshot-id'] === metadata['current-snapshot-id']);
    row.current = metadata['current-snapshot-id'] === collection['iceberg:current_snapshot_id'] ? 'matches' : 'DIFFERS from the collection';
    if (!current) {
      row.note = 'current snapshot not in the snapshot list';
      return row;
    }
    const ranged = await fetch(current['manifest-list'], { headers: { Origin: ORIGIN, Range: 'bytes=0-3' } });
    const bytes = new Uint8Array(await ranged.arrayBuffer());
    row.range = ranged.status === 206 ? '206' : `${ranged.status} (${bytes.length} bytes)`;
    if (String.fromCharCode(...bytes.slice(0, 3)) !== 'Obj') row.note = 'manifest list is not Avro';
  } catch (error) {
    row.note = String(error.message ?? error);
  }
  return row;
}

const rows = [];
for (const collection of await collections(root)) rows.push(await probe(collection));
rows.sort((a, b) => a.id.localeCompare(b.id));

const lines = [
  '# Status',
  '',
  `Last checked ${new Date().toISOString().slice(0, 10)}, with \`node scripts/check-tables.mjs\`.`,
  '',
  '| Table | metadata.json | CORS | Snapshots | Current snapshot | Range read of the manifest list | Note |',
  '| ----- | ------------- | ---- | --------: | ---------------- | ------------------------------- | ---- |',
  ...rows.map((r) => `| \`${r.id}\` | ${r.status} | ${r.cors} | ${r.snapshots} | ${r.current} | ${r.range} | ${r.note} |`),
  '',
];
await writeFile(join(root, 'STATUS.md'), lines.join('\n'));
const bad = rows.filter((r) => r.status !== '200' || r.cors === 'none' || r.range !== '206' || r.note || r.current !== 'matches');
console.log(`${rows.length} tables checked, ${bad.length} with a problem`);
for (const r of bad) console.log(`  ${r.id}: status ${r.status}, cors ${r.cors}, range ${r.range} ${r.note}`);
process.exit(bad.length ? 1 : 0);
