// Fake tool calls, shaped exactly like the models' output (CONTRACT section 1), until the trained models exist.
// The demo order follows context/BRIEF.md.
export const DEMO = [
  { label: 'Slopes > 30°', cmd: { name: 'set_layer', arguments: { layer: 'slope', visible: true } } },
  { label: 'Fly to Hörnli hut', cmd: { name: 'fly_to', arguments: { place: 'Hörnli hut' } } },
  { label: 'Avalanche here?', cmd: { name: 'get_avalanche_forecast', arguments: { place: 'my_position' } } },
  { label: 'Avalanche layer', cmd: { name: 'set_layer', arguments: { layer: 'avalanche', visible: true } } },
  { label: 'Hörnli ridge', cmd: { name: 'show_route', arguments: { route: 'Hörnli ridge' } } },
  { label: 'Trace Gornergrat → Monte Rosa hut', cmd: { name: 'trace_route', arguments: { to: 'Monte Rosa hut', from: 'Gornergrat' } } },
  { label: 'Pick route 2', cmd: { name: 'select_route', arguments: { option: 2 } } },
  { label: 'Terrain at Breithorn', cmd: { name: 'get_terrain_info', arguments: { place: 'Breithorn' } } },
  { label: 'Topo map', cmd: { name: 'set_layer', arguments: { layer: 'topo', visible: true } } },
  { label: 'Satellite', cmd: { name: 'set_layer', arguments: { layer: 'satellite', visible: true } } },
  { label: 'Routes', cmd: { name: 'set_layer', arguments: { layer: 'routes', visible: true } } },
  { label: 'Mark crevasse ahead', cmd: { name: 'mark_hazard', arguments: { hazard: 'crevasse' } } },
  { label: 'Trace around hazards', cmd: { name: 'trace_route', arguments: { to: 'Hörnli hut', avoid_marked_hazards: true } } },
  { label: 'First person', cmd: { name: 'set_view', arguments: { mode: 'first_person' } } },
  { label: 'Top down', cmd: { name: 'set_view', arguments: { mode: 'top_down' } } },
  { label: 'Overview', cmd: { name: 'set_view', arguments: { mode: 'overview' } } },
  { label: 'Clear', cmd: [{ name: 'clear_route' }, { name: 'clear_hazards' }, { name: 'set_layer', arguments: { layer: 'slope', visible: false } }, { name: 'set_layer', arguments: { layer: 'avalanche', visible: false } }, { name: 'set_layer', arguments: { layer: 'routes', visible: false } }] },
];

// Shorthand for the debug box: "fly_to Hörnli hut", "set_layer slope", "set_view top_down" or raw JSON.
export function parseShorthand(text) {
  const t = text.trim();
  if (t.startsWith('{') || t.startsWith('[')) return JSON.parse(t);
  const [name, ...rest] = t.split(/\s+/);
  const arg = rest.join(' ');
  const first = {
    fly_to: 'place', get_avalanche_forecast: 'place', get_terrain_info: 'place', show_route: 'route', trace_route: 'to',
    set_view: 'mode', set_layer: 'layer', mark_hazard: 'hazard',
  }[name];
  const args = first && arg ? { [first]: arg } : {};
  if (name === 'set_layer') {
    const m = arg.match(/^(\S+)(?:\s+(on|off|true|false))?$/);
    if (m) { args.layer = m[1]; args.visible = !(m[2] === 'off' || m[2] === 'false'); }
  }
  return { name, arguments: args };
}
