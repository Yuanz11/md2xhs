// 自动分页：在浏览器里实际测量每个块的高度，按规则把块装进一页页里。
// 正文可用高度 = 1440 - 12(色带) - 64(上留白) - 48(下留白) - 40(页脚) - 32(页脚上方间距)
const MAX = 1244;
const LH = 38 * 1.55;
const NO_START = '，。、：；！？）」』”’》,.;:!?)';

function esc(t) {
  return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
function runsHTML(runs) {
  return runs.map(([t, on]) => {
    const e = esc(t).replace(/&lt;br&gt;/g, '<br>');
    return on ? `<span class="mark">${e}</span>` : e;
  }).join('');
}
function blockHTML(b) {
  switch (b.type) {
    case 'h2': return `<h2>${runsHTML(b.runs)}</h2>`;
    case 'p': return `<p>${runsHTML(b.runs)}</p>`;
    case 'li': return `<div class="li"><span class="n">${esc(b.num)}</span><span>${runsHTML(b.runs)}</span></div>`;
    case 'hl': return `<div class="hl">${b.label ? `<div class="label sans">${esc(b.label)}</div>` : ''}<div class="boxtext">${runsHTML(b.runs)}</div></div>`;
    case 'quote': return `<div class="quote">${runsHTML(b.runs)}</div>`;
    case 'code': return `<div class="code">${b.label ? `<div class="label sans">${esc(b.label)}</div>` : ''}<pre>${esc(b.text)}</pre></div>`;
    case 'img': {
      const img = b.src
        ? `<img src="${b.src}" alt=""${b.maxh ? ` style="max-height:${b.maxh}px"` : ''}>`
        : `<div class="slot sans">图片</div>`;
      return `<div class="fig">${img}${b.alt ? `<div class="cap sans">${esc(b.alt)}</div>` : ''}</div>`;
    }
  }
  return '';
}

const M = document.getElementById('measure');
function h(list) { M.innerHTML = list.map(blockHTML).join(''); return M.offsetHeight; }

function textLen(runs) { return runs.reduce((n, [t]) => n + t.length, 0); }
function textAt(runs, k) {
  for (const [t] of runs) { if (k < t.length) return t[k]; k -= t.length; }
  return '';
}
function sliceRuns(runs, a, b) {
  const out = []; let pos = 0;
  for (const [t, on] of runs) {
    const s = Math.max(a, pos), e = Math.min(b, pos + t.length);
    if (e > s) out.push([t.slice(s - pos, e - pos), on]);
    pos += t.length;
  }
  return out;
}

// 文字块按字拆：返回放得进当前页的最长前缀
function splitText(cur, b, contLabel) {
  const n = textLen(b.runs);
  let lo = 1, hi = n - 1, best = 0;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (h([...cur, { ...b, runs: sliceRuns(b.runs, 0, mid) }]) <= MAX) { best = mid; lo = mid + 1; } else hi = mid - 1;
  }
  while (best > 1 && NO_START.includes(textAt(b.runs, best))) best--;
  if (best < 1) return null;
  const head = { ...b, runs: sliceRuns(b.runs, 0, best) };
  const rest = { ...b, runs: sliceRuns(b.runs, best, n) };
  if (contLabel) rest.label = contLabel;
  return [head, rest];
}

function splitCode(cur, b) {
  const lines = b.text.split('\n');
  let k = 0;
  for (let i = 1; i < lines.length; i++) {
    if (h([...cur, { ...b, text: lines.slice(0, i).join('\n') }]) <= MAX) k = i; else break;
  }
  if (k < 1) return null;
  return [{ ...b, text: lines.slice(0, k).join('\n') },
          { ...b, text: lines.slice(k).join('\n'), label: (b.label || '代码') + '（续）' }];
}

async function loadImages(blocks) {
  await Promise.all(blocks.filter(b => b.type === 'img' && b.src).map(b => new Promise(res => {
    const im = new Image(); im.onload = im.onerror = res; im.src = b.src;
  })));
}

async function paginate(blocks) {
  await document.fonts.ready;
  await loadImages(blocks);
  const pages = []; let cur = [];
  const push = () => { if (cur.length) pages.push(cur.map(blockHTML).join('')); cur = []; };
  const q = blocks.map(b => ({ ...b }));
  let guard = 0;
  while (q.length && guard++ < 5000) {
    const b = q.shift();
    if (b.type === 'break') { push(); continue; }

    if (b.type === 'h2') {
      // 小标题不落单：后面至少跟两行正文，或者跟着下一个整块
      const nxt = q[0];
      let ok = h([...cur, b]) <= MAX;
      if (ok && nxt && nxt.type !== 'break') {
        if (nxt.type === 'p') ok = h([...cur, b]) + 20 + 2 * LH <= MAX;
        else ok = h([...cur, b, nxt]) <= MAX || h([b, nxt]) > MAX;
      }
      if (!ok) push();
      cur.push(b);
      continue;
    }

    if (h([...cur, b]) <= MAX) { cur.push(b); continue; }

    const aloneFits = h([b]) <= MAX;
    if (b.type === 'p' || (b.type === 'li' && !aloneFits)) {
      const parts = splitText(cur, b);
      if (parts) { cur.push(parts[0]); push(); q.unshift(parts[1]); }
      else { push(); q.unshift(b); }
      continue;
    }
    if (aloneFits) { push(); q.unshift(b); continue; }   // 整块挪到下一页

    // 比一整页还高
    if (cur.length) { push(); q.unshift(b); continue; }
    if (b.type === 'img') {
      const capH = b.alt ? h([{ type: 'p', runs: [[b.alt, false]] }]) * 26 / 38 + 12 : 0;
      b.maxh = Math.floor(MAX - capH - 8);
      cur.push(b); continue;
    }
    if (b.type === 'code') {
      const parts = splitCode(cur, b);
      if (parts) { cur.push(parts[0]); push(); q.unshift(parts[1]); } else { cur.push(b); push(); }
      continue;
    }
    // 高亮框、引用框
    const label = b.type === 'hl' ? (b.label || '') + '（续）' : null;
    const parts = splitText(cur, b, label);
    if (parts) { cur.push(parts[0]); push(); q.unshift(parts[1]); } else { cur.push(b); push(); }
  }
  push();
  return pages;
}
