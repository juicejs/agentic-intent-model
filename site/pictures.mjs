// Pictures of a model, drawn at build time from what its files declare.
// Three kinds: the relation graph of one intent (facets and typed edges), the
// lifecycle of a State, and the tree of the intents of a project. Each is plain
// SVG with links into the source, so it reads without a script.

import ELK from 'elkjs/lib/elk.bundled.js';

const elk = new ELK();
let serial = 0;

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const r1 = (n) => Math.round(n * 10) / 10;

// The order from left to right: who or what starts work, what people see, the
// work, and what is kept and known. A lane may take more than one column.
const LANES = [
  ['Persona', 'Organisation', 'Trigger'],
  ['View', 'Style'],
  ['Process', 'Flow', 'Intent'],
  ['Operation', 'Contract'],
  ['Record', 'State', 'Event', 'Output', 'Knowledge', 'Capability', 'Service', 'Software', 'Project'],
];
const FAMILY = {
  Persona: 'actor', Organisation: 'actor', Trigger: 'trigger', View: 'view', Style: 'view',
  Process: 'work', Flow: 'work', Operation: 'work', Contract: 'work', Intent: 'work',
  Record: 'record', State: 'record', Event: 'event', Output: 'know', Knowledge: 'know',
  Capability: 'sys', Service: 'sys', Software: 'sys', Project: 'sys',
};
const laneOf = (type) => {
  const i = LANES.findIndex((l) => l.includes(type));
  return i < 0 ? 4 : i;
};

const NAME_W = 7.7;
const TYPE_W = 6.9;
const LABEL_W = 6.2;

function pathOf(section) {
  const pts = [section.startPoint, ...(section.bendPoints || []), section.endPoint];
  let d = `M${r1(pts[0].x)} ${r1(pts[0].y)}`;
  let i = 1;
  for (; i + 2 < pts.length; i += 3) {
    d += ` C${r1(pts[i].x)} ${r1(pts[i].y)} ${r1(pts[i + 1].x)} ${r1(pts[i + 1].y)} ${r1(pts[i + 2].x)} ${r1(pts[i + 2].y)}`;
  }
  for (; i < pts.length; i++) d += ` L${r1(pts[i].x)} ${r1(pts[i].y)}`;
  return d;
}

const marker = (id) =>
  `<marker id="${id}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse"><path d="M1 1.5 9 5 1 8.500Z"/></marker>`;

function frame({ width, height, label, body, cls }) {
  const w = Math.ceil(width);
  const h = Math.ceil(height);
  return `<svg class="picture ${cls}" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" style="min-width:${Math.min(w, Math.round(w * 0.72))}px;max-width:${w}px" role="img" aria-label="${esc(label)}">${body}</svg>`;
}

/* ---------- the relation graph of one intent ---------- */

export async function relationGraph(info, { verbs, facetTypes, hrefFor, base = '' }) {
  const nodes = new Map();
  const add = (id, node) => {
    if (!nodes.has(id)) nodes.set(id, { id, ...node });
    return nodes.get(id);
  };
  for (const n of info.nodes) {
    if (n.name && facetTypes.has(n.type)) add(`${info.intent}#${n.type}:${n.name}`, { type: n.type, name: n.name, href: `${base}#L${n.line}` });
  }

  const self = () => add(info.intent, { type: 'Intent', name: info.title || info.intent, label: info.nature || 'intent', href: `${base}#L1` });
  const external = (id, node) => add(id, { ...node, ext: true, href: hrefFor(id) });

  const targetOf = (address) => {
    const to = address.startsWith('#') ? info.intent + address : address;
    const m = to.match(/^([\w.-]+)(?:#(.+))?$/);
    if (!m) return null;
    const [, intent, rest] = m;
    const own = intent === info.intent;
    if (!rest) return own ? self().id : external(intent, { type: 'Intent', name: intent, label: 'intent' }).id;
    let t;
    if (rest.startsWith('Requirements[')) return null;
    if ((t = rest.match(/^([A-Za-z]+):([\w-]+)/))) {
      const id = `${intent}#${t[1]}:${t[2]}`;
      return nodes.has(id) ? id : external(id, { type: t[1], name: t[2], from: own ? '' : intent }).id;
    }
    return null;
  };

  const edges = new Map();
  const link = (src, tgt, verb, kind) => {
    if (!src || !tgt || src === tgt) return;
    const key = `${src}\u0000${tgt}\u0000${kind}`;
    if (!edges.has(key)) edges.set(key, { src, tgt, kind, verbs: [] });
    const e = edges.get(key);
    if (!e.verbs.includes(verb)) e.verbs.push(verb);
  };
  for (const e of info.edges) {
    if (!verbs.has(e.verb)) continue;
    let src;
    if (!e.from.name) src = self().id;
    else if (facetTypes.has(e.from.type)) src = `${info.intent}#${e.from.type}:${e.from.name}`;
    else continue;
    if (e.verb === 'satisfies') {
      const m = e.to.match(/^([\w.-]*)#Requirements\[([^\]]+)\]/);
      const node = nodes.get(src);
      if (m && node) {
        const label = m[1] && m[1] !== info.intent ? `${m[1]} · ${m[2]}` : m[2];
        node.sat = node.sat || [];
        if (!node.sat.includes(label)) node.sat.push(label);
      }
      continue;
    }
    link(src, targetOf(e.to), e.verb, 'edge');
  }
  for (const ref of info.refs) {
    const m = ref.to.match(/^(?:([\w.-]+)#)?([A-Z]\w*)(?:\.\w+)?$/);
    if (!m) continue;
    link(`${info.intent}#Record:${ref.from.name}`, targetOf(`${m[1] || info.intent}#Record:${m[2]}`), ref.verb, 'data');
  }
  if (nodes.size < 2 || !edges.size) return null;

  const cut = (text, max) => (text.length > max ? `${text.slice(0, max - 1)}…` : text);
  const typeLabel = (n) => cut((n.label || n.type).toUpperCase() + (n.from ? ` · ${n.from}` : ''), 30);
  let satisfied = 0;
  for (const n of nodes.values()) {
    n.shown = cut(n.name, 30);
    n.satLine = n.sat ? cut(`✓ ${n.sat.join(', ')}`, 34) : '';
    if (n.sat) satisfied += n.sat.length;
    n.w = Math.max(92, Math.max(n.shown.length * NAME_W, typeLabel(n).length * TYPE_W, n.satLine.length * 5.9) + 28);
    n.h = n.satLine ? 56 : 42;
  }

  const graph = await elk.layout({
    id: 'root',
    layoutOptions: {
      'elk.algorithm': 'layered',
      'elk.direction': 'RIGHT',
      'elk.partitioning.activate': 'true',
      'elk.separateConnectedComponents': 'false',
      'elk.edgeRouting': 'SPLINES',
      'elk.edgeLabels.inline': 'true',
      'elk.layered.spacing.nodeNodeBetweenLayers': '30',
      'elk.layered.spacing.edgeNodeBetweenLayers': '14',
      'elk.layered.spacing.edgeEdgeBetweenLayers': '8',
      'elk.spacing.nodeNode': '12',
      'elk.spacing.edgeNode': '10',
      'elk.spacing.edgeEdge': '8',
      'elk.spacing.edgeLabel': '3',
      'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES',
      'elk.layered.nodePlacement.strategy': 'NETWORK_SIMPLEX',
      'elk.padding': '[top=8,left=8,bottom=8,right=8]',
    },
    children: [...nodes.values()].map((n) => ({
      id: n.id,
      width: n.w,
      height: n.h,
      layoutOptions: { 'elk.partitioning.partition': String(laneOf(n.type)) },
    })),
    edges: [...edges.values()].map((e, i) => {
      const text = e.verbs.join(', ');
      return { id: `e${i}`, sources: [e.src], targets: [e.tgt], labels: [{ text, width: text.length * LABEL_W + 10, height: 15 }] };
    }),
  });

  const id = `pm${++serial}`;
  const placed = new Map(graph.children.map((c) => [c.id, c]));
  const edgeList = [...edges.values()];

  const paths = graph.edges
    .map((ge, i) => {
      const e = edgeList[i];
      return (ge.sections || [])
        .map((s) => `<path class="pe pe-${e.kind}" d="${pathOf(s)}" marker-end="url(#${id})"/>`)
        .join('');
    })
    .join('');
  const labels = graph.edges
    .map((ge, i) => {
      const e = edgeList[i];
      return (ge.labels || [])
        .map(
          (l) =>
            `<rect class="pvb" x="${r1(l.x)}" y="${r1(l.y)}" width="${r1(l.width)}" height="${r1(l.height)}" rx="7.500"/><text class="pv pv-${e.kind}" x="${r1(l.x + l.width / 2)}" y="${r1(l.y + 11)}" text-anchor="middle">${esc(l.text)}</text>`,
        )
        .join('');
    })
    .join('');
  const boxes = [...nodes.values()]
    .map((n) => {
      const at = placed.get(n.id);
      const x = r1(at.x);
      const y = r1(at.y);
      const cls = `pn pn-${FAMILY[n.type] || 'sys'}${n.ext ? ' pn-ext' : ''}`;
      const inner = `<rect x="${x}" y="${y}" width="${r1(n.w)}" height="${n.h}" rx="9"/><path class="pb" d="M${r1(at.x + 4)} ${r1(at.y + 9)}v${n.h - 18}"/><text class="pt" x="${r1(at.x + 15)}" y="${r1(at.y + 16)}">${esc(typeLabel(n))}</text><text class="pname" x="${r1(at.x + 15)}" y="${r1(at.y + 32)}">${esc(n.shown)}</text>${n.satLine ? `<text class="pr" x="${r1(at.x + 15)}" y="${r1(at.y + 47)}">${esc(n.satLine)}</text>` : ''}`;
      const title = `<title>${esc(n.id)}</title>`;
      return n.href ? `<a href="${esc(n.href)}"><g class="${cls}">${title}${inner}</g></a>` : `<g class="${cls}">${title}${inner}</g>`;
    })
    .join('');

  const local = [...nodes.values()].filter((n) => !n.ext).length;
  return {
    svg: frame({
      width: graph.width,
      height: graph.height,
      cls: 'picture-graph',
      label: `${info.title || info.intent}: ${local} nodes and ${edgeList.length} edges`,
      body: `<defs>${marker(id)}</defs>${paths}${labels}${boxes}`,
    }),
    nodes: local,
    outside: nodes.size - local,
    edges: edgeList.length,
    satisfied,
  };
}

/* ---------- the lifecycle of a State ---------- */

export async function stateDiagram(state) {
  const names = new Map();
  const add = (name, extra = {}) => {
    if (!names.has(name)) names.set(name, { name, ...extra });
    return names.get(name);
  };
  for (const s of state.states) add(s.name, s);
  const edges = new Map();
  for (const m of state.moves) {
    if (m.to === 'unchanged' || m.from === m.to) continue;
    add(m.from);
    add(m.to);
    const key = `${m.from}\u0000${m.to}`;
    if (!edges.has(key)) edges.set(key, { src: m.from, tgt: m.to, by: [] });
    if (m.by && !edges.get(key).by.includes(m.by)) edges.get(key).by.push(m.by);
  }
  if (names.size < 2 || !edges.size) return null;
  for (const n of names.values()) {
    n.w = Math.max(70, n.name.length * NAME_W + 30 + (n.initial ? 14 : 0));
    n.h = 34;
  }
  const edgeList = [...edges.values()];
  const graph = await elk.layout({
    id: 'root',
    layoutOptions: {
      'elk.algorithm': 'layered',
      'elk.direction': 'RIGHT',
      'elk.edgeRouting': 'SPLINES',
      'elk.edgeLabels.inline': 'true',
      'elk.layered.spacing.nodeNodeBetweenLayers': '40',
      'elk.spacing.nodeNode': '18',
      'elk.spacing.edgeLabel': '3',
      'elk.layered.considerModelOrder.strategy': 'NODES_AND_EDGES',
      'elk.padding': '[top=8,left=8,bottom=8,right=8]',
    },
    children: [...names.values()].map((n) => ({ id: n.name, width: n.w, height: n.h })),
    edges: edgeList.map((e, i) => {
      const text = e.by.join(', ');
      return { id: `e${i}`, sources: [e.src], targets: [e.tgt], labels: text ? [{ text, width: text.length * LABEL_W + 10, height: 15 }] : [] };
    }),
  });
  const id = `pm${++serial}`;
  const placed = new Map(graph.children.map((c) => [c.id, c]));
  const paths = graph.edges.map((ge) => (ge.sections || []).map((s) => `<path class="pe pe-edge" d="${pathOf(s)}" marker-end="url(#${id})"/>`).join('')).join('');
  const labels = graph.edges
    .map((ge) =>
      (ge.labels || [])
        .map(
          (l) =>
            `<rect class="pvb" x="${r1(l.x)}" y="${r1(l.y)}" width="${r1(l.width)}" height="${r1(l.height)}" rx="7.500"/><text class="pv pv-edge" x="${r1(l.x + l.width / 2)}" y="${r1(l.y + 11)}" text-anchor="middle">${esc(l.text)}</text>`,
        )
        .join(''),
    )
    .join('');
  const boxes = [...names.values()]
    .map((n) => {
      const at = placed.get(n.name);
      const dot = n.initial ? `<circle class="ps-dot" cx="${r1(at.x + 15)}" cy="${r1(at.y + 17)}" r="4"/>` : '';
      const ring = n.final ? `<rect class="ps-ring" x="${r1(at.x + 3)}" y="${r1(at.y + 3)}" width="${r1(n.w - 6)}" height="${n.h - 6}" rx="14"/>` : '';
      return `<g class="pn ps${n.final ? ' ps-final' : ''}"><title>${esc(n.name)}${n.initial ? ' (initial)' : ''}${n.final ? ' (final)' : ''}</title><rect x="${r1(at.x)}" y="${r1(at.y)}" width="${r1(n.w)}" height="${n.h}" rx="17"/>${ring}${dot}<text class="pname" x="${r1(at.x + (n.initial ? 26 : 15))}" y="${r1(at.y + 22)}">${esc(n.name)}</text></g>`;
    })
    .join('');
  return frame({
    width: graph.width,
    height: graph.height,
    cls: 'picture-state',
    label: `${state.name}: ${names.size} states and ${edgeList.length} moves`,
    body: `<defs>${marker(id)}</defs>${paths}${labels}${boxes}`,
  });
}

/* ---------- the tree of the intents of a project ---------- */

export function intentTree(intents) {
  const byName = new Map(intents.map((i) => [i.intent, { ...i, kids: [] }]));
  const roots = [];
  for (const n of byName.values()) {
    let parent = n.parent && byName.has(n.parent) ? n.parent : '';
    if (!parent) {
      const parts = n.intent.split('.');
      for (let k = parts.length - 1; k > 0 && !parent; k--) {
        const up = parts.slice(0, k).join('.');
        if (byName.has(up)) parent = up;
      }
    }
    n.up = parent;
    if (parent) byName.get(parent).kids.push(n);
    else roots.push(n);
  }
  if (byName.size < 2) return null;
  for (const n of byName.values()) {
    const order = n.children || [];
    const rank = (c) => {
      const at = order.indexOf(c.intent.slice(n.intent.length + 1));
      return at < 0 ? order.length : at;
    };
    n.kids.sort((a, b) => rank(a) - rank(b) || a.intent.localeCompare(b.intent, 'en', { numeric: true }));
  }
  const W = 224;
  const H = 46;
  const GAP_X = 34;
  const STEP = 56;
  let row = 0;
  let depthMax = 0;
  const place = (n, depth) => {
    n.depth = depth;
    depthMax = Math.max(depthMax, depth);
    if (!n.kids.length) n.row = row++;
    else {
      n.kids.forEach((k) => place(k, depth + 1));
      n.row = (n.kids[0].row + n.kids[n.kids.length - 1].row) / 2;
    }
  };
  roots.forEach((r, i) => {
    if (i) row += 0.35;
    place(r, 0);
  });
  const x = (n) => 4 + n.depth * (W + GAP_X);
  const y = (n) => 4 + n.row * STEP;
  const cut = (s, max) => (s.length > max ? `${s.slice(0, max - 1)}…` : s);
  let lines = '';
  let boxes = '';
  for (const n of byName.values()) {
    for (const k of n.kids) {
      const x1 = x(n) + W;
      const y1 = y(n) + H / 2;
      const x2 = x(k);
      const y2 = y(k) + H / 2;
      const mid = x1 + GAP_X / 2;
      lines += `<path class="pe pe-tree" d="M${r1(x1)} ${r1(y1)} C${r1(mid)} ${r1(y1)} ${r1(mid)} ${r1(y2)} ${r1(x2)} ${r1(y2)}"/>`;
    }
    const segment = n.up ? n.intent.slice(n.up.length + 1) : n.intent;
    const label = cut(`${(n.nature || 'intent').toUpperCase()} · ${segment}`, 30);
    const body = `<title>${esc(n.intent)}</title><rect x="${r1(x(n))}" y="${r1(y(n))}" width="${W}" height="${H}" rx="9"/><path class="pb" d="M${r1(x(n) + 4)} ${r1(y(n) + 9)}v${H - 18}"/><text class="pt" x="${r1(x(n) + 15)}" y="${r1(y(n) + 18)}">${esc(label)}</text><text class="pname" x="${r1(x(n) + 15)}" y="${r1(y(n) + 35)}">${esc(cut(n.title || n.intent, 28))}</text>`;
    const cls = `pn pn-${{ organisation: 'actor', project: 'sys', process: 'work', software: 'view', service: 'know' }[n.nature] || 'record'}`;
    boxes += n.href ? `<a href="${esc(n.href)}"><g class="${cls}">${body}</g></a>` : `<g class="${cls}">${body}</g>`;
  }
  return frame({
    width: 8 + (depthMax + 1) * W + depthMax * GAP_X,
    height: 8 + (row - 1) * STEP + H,
    cls: 'picture-tree',
    label: `The tree of ${byName.size} intents under ${roots.map((r) => r.intent).join(' and ')}`,
    body: lines + boxes,
  });
}
