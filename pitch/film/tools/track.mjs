// Where the summit, hut and lake are on screen, per film frame (written by capture/take.mjs) -> src/track.json
import fs from 'node:fs';
const d = new URL('../footage/wide/', import.meta.url).pathname, o = {};
for (const f of fs.readdirSync(d).filter((x) => x.startsWith('meta'))) Object.assign(o, JSON.parse(fs.readFileSync(d + f)));
fs.writeFileSync(new URL('../src/track.json', import.meta.url), JSON.stringify(o));
