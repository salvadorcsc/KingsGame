// Gerador de puzzles (versão em JavaScript do engine.py), corre num Web Worker.
'use strict';
const DIFFICULTIES = {
  facil: [[5, 6], [1, 2]], medio: [[7], [3]], dificil: [[8], [4]], extremo: [[9], [5]],
};
const range = n => [...Array(n).keys()];
const rand = n => Math.floor(Math.random() * n);
const choice = a => a[rand(a.length)];
function shuffle(a) {
  for (let i = a.length - 1; i > 0; i--) { const j = rand(i + 1); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
}
// As casas são números: linha * size + coluna.
function neighbours(p, size) {
  const r = Math.floor(p / size), c = p % size, out = [];
  if (r > 0) out.push(p - size);
  if (r < size - 1) out.push(p + size);
  if (c > 0) out.push(p - 1);
  if (c < size - 1) out.push(p + 1);
  return out;
}

function findColumns(size) {
  const chosen = [];
  (function search() {
    if (chosen.length === size) return true;
    for (const col of shuffle(range(size))) {
      if (chosen.includes(col)) continue;
      if (chosen.length && Math.abs(col - chosen[chosen.length - 1]) <= 1) continue;
      chosen.push(col);
      if (search()) return true;
      chosen.pop();
    }
    return false;
  })();
  return chosen;
}

function growRegions(size, columns) {
  const regions = Array(size * size).fill(-1);
  let frontier = [];
  const add = p => neighbours(p, size).forEach(q => {
    if (regions[q] === -1) frontier.push([regions[p], q]);
  });
  columns.forEach((c, r) => { regions[r * size + c] = r; });
  columns.forEach((c, r) => add(r * size + c));
  for (let left = size * size - size; left; left--) {
    frontier = frontier.filter(([, p]) => regions[p] === -1);
    const [id, p] = choice(frontier);
    regions[p] = id;
    add(p);
  }
  return regions;
}

function solutions(regions, size, limit) {
  const found = [], chosen = [];
  const order = range(size).map(() => shuffle(range(size)));
  (function search(row, cols, used) {
    if (row === size) { found.push(chosen.slice()); return; }
    for (const col of order[row]) {
      const region = regions[row * size + col];
      if (cols >> col & 1 || used >> region & 1) continue;
      if (row && Math.abs(col - chosen[row - 1]) <= 1) continue;
      chosen.push(col);
      search(row + 1, cols | 1 << col, used | 1 << region);
      chosen.pop();
      if (found.length >= limit) return;
    }
  })(0, 0, 0);
  return found;
}

function isConnected(cells, size) {
  if (!cells.size) return false;
  const stack = [cells.values().next().value], seen = new Set(stack);
  while (stack.length) {
    for (const q of neighbours(stack.pop(), size)) {
      if (cells.has(q) && !seen.has(q)) { seen.add(q); stack.push(q); }
    }
  }
  return seen.size === cells.size;
}

function makeUnique(regions, columns) {
  const size = columns.length;
  for (let n = 0; n < size * size * 2; n++) {
    const other = solutions(regions, size, 2).find(s => s.some((c, r) => c !== columns[r]));
    if (!other) return true;
    const cells = shuffle(range(size).filter(r => other[r] !== columns[r]))
      .map(r => r * size + other[r]);
    let moved = false;
    for (const p of cells) {
      const old = regions[p];
      const next = neighbours(p, size).map(q => regions[q]).filter(id => id !== old);
      if (!next.length) continue;
      const rest = new Set(range(size * size).filter(q => q !== p && regions[q] === old));
      if (!isConnected(rest, size)) continue;
      regions[p] = choice(next);
      moved = true;
      break;
    }
    if (!moved) return false;
  }
  return false;
}

function* combinations(items, k, start = 0, picked = []) {
  if (picked.length === k) { yield picked; return; }
  for (let i = start; i <= items.length - (k - picked.length); i++) {
    yield* combinations(items, k, i + 1, [...picked, items[i]]);
  }
}

// Resolve como uma pessoa; devolve a técnica mais avançada usada (ou null).
function rate(regions, size) {
  const cells = range(size * size);
  const row = p => Math.floor(p / size), col = p => p % size;
  const rows = range(size).map(i => cells.filter(p => row(p) === i));
  const cols = range(size).map(i => cells.filter(p => col(p) === i));
  const areas = range(size).map(i => cells.filter(p => regions[p] === i));
  const units = [...rows, ...cols, ...areas];
  const attacks = cells.map(p => new Set(cells.filter(q => q !== p && (
    row(p) === row(q) || col(p) === col(q) || regions[p] === regions[q] ||
    (Math.abs(row(p) - row(q)) <= 1 && Math.abs(col(p) - col(q)) <= 1)))));
  const within = (unit, set) => unit.filter(p => set.has(p));
  const solved = (unit, kings) => unit.some(p => kings.has(p));
  const remove = (set, list) => { list.forEach(p => set.delete(p)); return list.length > 0; };
  const place = (p, cand, kings) => { kings.add(p); attacks[p].forEach(q => cand.delete(q)); };

  function single(cand, kings) {
    for (const unit of units) {
      if (solved(unit, kings)) continue;
      const options = within(unit, cand);
      if (options.length === 1) { place(options[0], cand, kings); return true; }
    }
    return false;
  }
  function confinement(cand, kings) {
    for (const [source, targets] of [[areas, [...rows, ...cols]], [[...rows, ...cols], areas]]) {
      for (const unit of source) {
        if (solved(unit, kings)) continue;
        const options = within(unit, cand);
        if (!options.length) continue;
        for (const target of targets) {
          if (!options.every(p => target.includes(p))) continue;
          if (remove(cand, within(target, cand).filter(p => !options.includes(p)))) return true;
        }
      }
    }
    return false;
  }
  function commonAttack(cand, kings) {
    for (const unit of units) {
      if (solved(unit, kings)) continue;
      const options = within(unit, cand);
      if (!options.length) continue;
      if (remove(cand, [...cand].filter(q => options.every(p => attacks[p].has(q))))) return true;
    }
    return false;
  }
  function groups(cand, kings) {
    for (const [source, targets] of [[areas, rows], [areas, cols], [rows, areas], [cols, areas]]) {
      const open = source.filter(u => !solved(u, kings)).map(u => within(u, cand));
      for (let k = 2; k < Math.min(5, open.length); k++) {
        for (const group of combinations(open, k)) {
          const union = new Set(group.flat());
          const touched = targets.filter(t => t.some(p => union.has(p)));
          if (touched.length !== k) continue;
          if (remove(cand, within(touched.flat(), cand).filter(p => !union.has(p)))) return true;
        }
      }
    }
    return false;
  }
  function contradiction(cand, kings) {
    for (const p of [...cand].filter(q => !kings.has(q)).sort((a, b) => a - b)) {
      const trial = new Set(cand), placed = new Set(kings);
      place(p, trial, placed);
      for (;;) {
        if (units.some(u => !u.some(q => trial.has(q)))) { cand.delete(p); return true; }
        if (!(single(trial, placed) || confinement(trial, placed))) break;
      }
    }
    return false;
  }

  const techniques = [single, confinement, commonAttack, groups, contradiction];
  const cand = new Set(cells), kings = new Set();
  let hardest = 1;
  while (kings.size < size) {
    const level = techniques.findIndex(t => t(cand, kings)) + 1;
    if (!level) return null;
    hardest = Math.max(hardest, level);
  }
  return hardest;
}

function generate(difficulty) {
  const [sizes, levels] = DIFFICULTIES[difficulty];
  for (let n = 0; n < 20000; n++) {
    const size = choice(sizes);
    const columns = findColumns(size);
    const regions = growRegions(size, columns);
    if (!makeUnique(regions, columns)) continue;
    if (levels.includes(rate(regions, size))) {
      return { size, columns, regions: range(size).map(r => regions.slice(r * size, (r + 1) * size)) };
    }
  }
  throw new Error('Não foi possível gerar um puzzle com essa dificuldade.');
}

if (typeof module !== 'undefined') module.exports = { generate };
else self.onmessage = ({ data }) => {
  try { self.postMessage({ id: data.id, game: generate(data.difficulty) }); }
  catch (error) { self.postMessage({ id: data.id, error: error.message }); }
};
