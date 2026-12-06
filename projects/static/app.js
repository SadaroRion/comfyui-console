/* ComfyUI 控制台 —— 前端逻辑（原生 JS，无框架） */

const $ = (id) => document.getElementById(id);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let BUILDER = null;
let MODELS = null;   // /api/models 缓存（模型槽位下拉的选项来源）
let CURRENT_TAB = 't2i';          // /api/builder 的数据
let WF_META = {};            // workflowId -> meta
const SEG = { quality: '', character: '', outfit: '', action: '', scene: '', lighting: '',
  relation: '', character2: '', outfit2: '', action2: '' };
const SEG_NAMES = ['quality', 'count', 'character', 'outfit', 'action', 'relation', 'character2', 'outfit2', 'action2', 'scene', 'lighting'];

/* ---------------------------------------------------------------- 基础 */
async function api(url, opt) {
  opt = opt || {};
  if (typeof opt.body === 'string') {
    // 统一补 JSON 头：控制台的 POST 都是 JSON，漏了就会 422
    opt.headers = Object.assign({ 'Content-Type': 'application/json' }, opt.headers || {});
  }
  const r = await fetch(url, opt);
  let data = null;
  try { data = await r.json(); } catch (_) { /* 非 JSON */ }
  if (!r.ok) throw new Error((data && data.error) || `HTTP ${r.status}`);
  return data;
}

function showBanner(text, kind = 'err') {
  const b = $('banner');
  b.textContent = text;
  b.hidden = !text;
  b.className = 'banner' + (kind === 'warn' ? ' warn' : '');
  // 标上 sticky，避免 15 秒一次的体检把提示冲掉；空文本时自然解除
  b.dataset.sticky = text ? '1' : '';
}

function setBusy(busy) {
  $('btnGen').disabled = busy;
  $('btnGen').textContent = busy ? '生成中…' : '开始生成';
  $('btnCancel').disabled = !busy;
}

/* ---------------------------------------------------------------- 探活 */
async function loadHealth() {
  let d;
  try { d = await api('/api/health'); } catch (e) {
    $('status').className = 'status bad';
    $('statusText').textContent = '后端异常';
    showBanner('后端没响应：' + e.message);
    return;
  }
  const el = $('status'), t = $('statusText');
  if (d.ok) {
    el.className = 'status ok';
    const vram = d.vram_free ? ` · 空闲显存 ${(d.vram_free / 1024 ** 3).toFixed(1)}G` : '';
    t.textContent = `ComfyUI 已连接${vram}`;
    if (!$('banner').dataset.sticky) showBanner('');
  } else {
    el.className = 'status bad';
    t.textContent = 'ComfyUI 未连接';
    showBanner(`连不上 ComfyUI（${d.url}）：${d.error}　—　先把 ComfyUI 启动起来再生成。`);
  }
}

/* ---------------------------------------------------------------- workflow */
async function loadWorkflows() {
  const d = await api('/api/workflows');
  const sel = $('workflowSel');
  sel.innerHTML = '';
  d.items.forEach((it) => {
    WF_META[it.id] = it;
    const o = document.createElement('option');
    o.value = it.id;
    o.textContent = it.name;
    o.title = it.desc || '';
    sel.appendChild(o);
  });
  if (d.items.length) { sel.value = d.items[0].id; applyWorkflow(d.items[0].id); }
}

function switchTab(name) {
  CURRENT_TAB = name;
  document.querySelectorAll('.tab').forEach((b) => {
    b.classList.toggle('active', b.dataset.tab === name);
  });
  document.querySelectorAll('[data-tab]').forEach((el) => {
    if (el.classList.contains('tab')) return;
    const mine = (el.dataset.tab || '').split(/\s+/).includes(name);
    const empty = el.dataset.empty === '1';
    el.hidden = !mine || empty;
  });
  document.querySelectorAll('[data-hide-for]').forEach((el) => {
    el.hidden = (el.dataset.hideFor || '').split(/\s+/).includes(name);
  });
}

async function loadPaths() {
  const el = $('pathNote');
  if (!el) return;
  try {
    const d = await api('/api/paths');
    const o = d.outputs || {}, c = d.comfy_input || {};
    el.textContent =
      `出图存在 ${o.drive || '?'} 盘（剩 ${o.free_gb ?? '?'}GB）｜上传首帧走 ${c.drive || '?'} 盘（剩 ${c.free_gb ?? '?'}GB）。`
      + (d.note || '') + ' ' + (d.model_files || '');
  } catch (e) {
    el.textContent = '';
  }
}

async function loadModels(force) {
  try {
    MODELS = await api('/api/models' + (force ? '?force=1' : ''));
  } catch (e) {
    MODELS = null;
  }
  try { fillLoraSelects(); } catch (e) { /* 下拉还没渲染就先跳过 */ }
  return MODELS;
}

/** 按当前模板的 model_slots 生成下拉。没有 model_slots 的模板就把整块藏起来。 */
function renderModelSlots(wid) {
  const meta = WF_META[wid] || {};
  const slots = meta.model_slots || {};
  const card = $('modelCard');
  const box = $('modelSlots');
  const keys = Object.keys(slots);
  if (!keys.length) { card.dataset.empty = '1'; box.innerHTML = ''; switchTab(CURRENT_TAB); return; }
  card.dataset.empty = '';

  const d = meta.defaults || {};
  box.innerHTML = '';
  keys.forEach((key) => {
    const spec = slots[key];
    const kind = spec.kind || key;
    const list = (MODELS && MODELS[kind]) || [];

    const wrap = document.createElement('div');
    wrap.className = 'prow';
    const lab = document.createElement('label');
    lab.textContent = spec.label || key;
    const sel = document.createElement('select');
    sel.dataset.slot = key;
    sel.id = 'slot-' + key;

    if (!list.length) {
      const o = document.createElement('option');
      o.value = '';
      o.textContent = kind === 'ckpt' ? '（你的 ComfyUI 里没有单体 checkpoint）' : '（没读到可用模型）';
      sel.appendChild(o);
      sel.disabled = true;
    }
    list.forEach((name) => {
      const o = document.createElement('option');
      o.value = name;
      o.textContent = name;
      sel.appendChild(o);
    });
    const want = d[key] != null ? String(d[key]) : '';
    if (want) {
      if (![...sel.options].some((o) => o.value === want) && list.length) {
        const o = document.createElement('option');
        o.value = want;
        o.textContent = want + '（模板默认，未安装）';
        sel.appendChild(o);
      }
      sel.value = want;
    }
    const note = document.createElement('p');
    note.className = 'pnote';
    note.textContent = kind === 'clip_type'
      ? 'CLIP 类型必须跟主模型对得上（Anima 用 qwen_image，SDXL 用 sdxl，Flux 用 flux）'
      : `来自 ComfyUI 的 ${kind} 目录`;
    wrap.appendChild(lab);
    wrap.appendChild(sel);
    wrap.appendChild(note);
    box.appendChild(wrap);
  });
  switchTab(CURRENT_TAB);
}

function collectModels() {
  const out = {};
  const meta = WF_META[$('workflowSel').value] || {};
  const slots = meta.model_slots || {};
  Object.keys(slots).forEach((key) => {
    const el = $('slot-' + key);
    if (el && el.value) out[key] = el.value;
  });
  return out;
}

function applyWorkflow(wid) {
  const meta = WF_META[wid];
  if (!meta) return;
  const d = meta.defaults || {};
  if (d.width) $('width').value = d.width;
  if (d.height) $('height').value = d.height;
  if (d.steps) $('steps').value = d.steps;
  if (d.cfg != null) $('cfg').value = d.cfg;
  if (d.sampler) $('sampler').value = d.sampler;
  if (d.scheduler) $('scheduler').value = d.scheduler;
  if (d.lora_strength != null) $('lora').value = d.lora_strength;
  if (d.negative) { $('negative').value = d.negative; }

  const sp = $('sizePreset');
  sp.innerHTML = '<option value="">自定义</option>';
  (meta.size_presets || []).forEach((p, i) => {
    const o = document.createElement('option');
    o.value = String(i);
    o.textContent = p.label;
    sp.appendChild(o);
  });

  renderModelSlots(wid);
}

/* ---------------------------------------------------------------- 选项 */
async function loadOptions() {
  let d = null;
  try { d = await api('/api/options'); } catch (_) { /* 忽略 */ }
  const samplers = (d && d.ok && d.samplers) || ['er_sde', 'euler', 'dpmpp_2m', 'ddim'];
  const schedulers = (d && d.ok && d.schedulers) || ['simple', 'normal', 'karras', 'beta'];
  fillSelect($('sampler'), samplers, 'er_sde');
  fillSelect($('scheduler'), schedulers, 'simple');
}

function fillSelect(el, list, prefer) {
  const cur = el.value;
  el.innerHTML = '';
  list.forEach((v) => {
    const o = document.createElement('option');
    o.value = v; o.textContent = v;
    el.appendChild(o);
  });
  el.value = list.includes(cur) ? cur : (list.includes(prefer) ? prefer : list[0]);
}

/* ---------------------------------------------------------------- 生成器 */
async function loadBuilder() {
  let d;
  try { d = await api('/api/builder'); } catch (_) { return; }
  BUILDER = d;

  $('seg-quality').value = d.quality || '';
  $('negative').value = $('negative').value || d.negative || '';

  // 负向说明
  const ul = $('negNotes');
  ul.innerHTML = '';
  (d.negative_notes || []).forEach((n) => {
    const li = document.createElement('li');
    li.innerHTML = `<code>${esc(n.term)}</code> ${esc(n.zh)}`;
    ul.appendChild(li);
  });

  renderChips('quality', [{ t: d.quality, zh: '默认画质串' }].concat((d.lib && d.lib.quality) || []));
  renderChips('count', ((d.lib && d.lib.count) || []).map((x) => ({ t: x.t, zh: x.zh, keep: true })));
  const AI_KEYS = ['deepseek', 'qwen', 'glm', 'kimi', 'gpt', 'claude', 'gemini', 'grok'];
  // 角色段 = 角色卡（AI 娘 / 通用美少女）+ 身份与发型词条（西幻 / 现代 / 东方 / 科幻 / 日常 / 发型）
  const charChips = (d.chars || []).map((c) => ({
    t: c.shape, zh: `${c.key}`, keep: true,
    g: AI_KEYS.indexOf(String(c.key).toLowerCase()) >= 0 ? 'AI 娘' : '通用美少女',
  }));
  (d.lib && d.lib.character ? d.lib.character : []).forEach((it) => {
    charChips.push({ t: it.t, zh: it.zh, keep: it.g !== '发型', g: it.g || '身份' });
  });
  renderChips('character', charChips);
  renderChar2(d.chars || []);
  renderChips('outfit', d.lib.outfit || []);
  renderChips('action', d.lib.action || []);
  renderChips('relation', d.lib.relation || []);
  renderChips('outfit2', d.lib.outfit || []);
  renderChips('action2', d.lib.action || []);
  renderChips('scene', d.lib.scene || []);
  renderChips('lighting', d.lib.lighting || []);

  SEG_NAMES.forEach((k) => { const el = $('seg-' + k); SEG[k] = ((el && el.value) || '').trim(); });
  const c2 = $('char2');
  SEG.character2 = (c2 && c2.value) ? ((c2.selectedOptions[0] || {}).dataset ? (c2.selectedOptions[0].dataset.shape || '') : '') : '';
  window.__extra = d.extra || {};
  updateLocalDictNote();
  renderDetail(d.action_detail || {});
  updateComposed();

  // 角色默认选第一个（内置角色卡）
  const dsk = (d.chars || []).find((c) => c.key === 'deepseek');
  if (dsk) { $('seg-character').value = dsk.shape; SEG.character = dsk.shape; updateComposed(); }
}

function renderChips(seg, list) {
  const box = $('chips-' + seg);
  box.innerHTML = '';

  // 按 g 分组：先看到「方向」，再挑具体标签
  const buckets = new Map();
  (list || []).forEach((item) => {
    if (!item || !item.t) return;
    const g = item.g || '其它';
    if (!buckets.has(g)) buckets.set(g, []);
    buckets.get(g).push(item);
  });
  const flat = buckets.size <= 1;
  buckets.forEach((items, gname) => {
    const wrap = document.createElement('div');
    wrap.className = 'chip-group';
    if (!flat) {
      const title = document.createElement('span');
      title.className = 'chip-group-title';
      title.textContent = gname;
      wrap.appendChild(title);
    }
    renderChipItems(seg, items, wrap);
    box.appendChild(wrap);
  });
}

/** 把一批 chip 渲染进容器（原来的渲染逻辑，加了 target 参数） */
function renderChipItems(seg, list, target) {
  const box = target || $('chips-' + seg);
  list.forEach((item) => {
    if (!item || !item.t) return;
    const b = document.createElement('button');
    b.className = 'chip' + (item.extra ? ' chip-extra' : '');
    b.textContent = item.zh || item.t;
    b.title = item.t;
    b.onclick = () => {
      const ta = $('seg-' + seg);
      if (item.keep) {
        ta.value = item.t;                        // keep 类（角色卡 / 身份 / 人数）是"选一个"，直接替换
      } else if (entryOn(ta.value, item.t)) {
        let v = ta.value;                         // 整组都在 → 整组移除
        entryTags(item.t).forEach((p) => { v = removeTag(v, p); });
        ta.value = v;
      } else {
        const cur = splitTags(ta.value);          // 缺的补上，已有的不重复
        const lower = new Set(cur.map((x) => x.toLowerCase()));
        entryTags(item.t).forEach((p) => {
          if (!lower.has(p.toLowerCase())) { lower.add(p.toLowerCase()); cur.push(p); }
        });
        ta.value = cur.join(', ');
      }
      SEG[seg] = ta.value.trim();
      syncChipState(seg);
      updateComposed();
      syncToMain();                               // 关键：立刻同步进正向提示词框
    };
    box.appendChild(b);
  });
}



/* ---------------- 精细调节（方案 C 独立模块） ---------------- */
function renderDetail(groups) {
  const box = $('detailGroups');
  if (!box) return;
  box.innerHTML = '';
  Object.entries(groups || {}).forEach(([gname, list]) => {
    const wrap = document.createElement('div');
    wrap.className = 'detail-group';
    const h = document.createElement('div');
    h.className = 'detail-title';
    h.textContent = gname;
    wrap.appendChild(h);
    const chips = document.createElement('div');
    chips.className = 'chips';
    (list || []).forEach((item) => {
      if (!item || !item.t) return;
      const b = document.createElement('button');
      b.className = 'chip';
      b.dataset.t = item.t;
      b.textContent = item.zh || item.t;
      b.title = item.t;
      b.onclick = () => {
        const ta = $('seg-action');
        if (hasTag(ta.value, item.t)) ta.value = removeTag(ta.value, item.t);
        else ta.value = [ta.value.trim(), item.t].filter(Boolean).join(', ');
        SEG.action = ta.value.trim();
        syncChipState('action');
        updateComposed();
        syncToMain();
        refreshDetailState();
      };
      chips.appendChild(b);
    });
    wrap.appendChild(chips);
    box.appendChild(wrap);
  });
  refreshDetailState();
}

function refreshDetailState() {
  const cur = ($('seg-action') && $('seg-action').value) || '';
  document.querySelectorAll('#detailGroups .chip').forEach((b) => {
    b.classList.toggle('on', hasTag(cur, b.dataset.t || ''));
  });
}

function bindDetailButtons() {
  const btn = $('btnDetail');
  const close = $('btnDetailClose');
  const panel = $('detailPanel');
  if (btn && panel) {
    btn.onclick = () => {
      panel.hidden = !panel.hidden;
      btn.textContent = panel.hidden ? '精细调节' : '收起调节';
      if (!panel.hidden) refreshDetailState();
    };
  }
  if (close && panel) {
    close.onclick = () => {
      panel.hidden = true;
      if (btn) btn.textContent = '精细调节';
    };
  }
}

/* ---------------- 中文转英文 ---------------- */
const SEG_ZH = { quality: '画质', count: '人数', character: '角色', outfit: '服装', action: '动作', scene: '场景', lighting: '光线' };


// ===== 抽屉段落折叠：点标题收起/展开，标题右侧显示已选 tag 数 =====
const COLLAPSED_BY_DEFAULT = { quality: 1, count: 1, lighting: 1 };

function segTagCount(key) {
  const ta = $('seg-' + key);
  if (!ta || !ta.value) return 0;
  return ta.value.split(',').map((x) => x.trim()).filter(Boolean).length;
}

function refreshSegBadges() {
  document.querySelectorAll('.drawer .seg[data-seg]').forEach((seg) => {
    const key = seg.dataset.seg;
    const h3 = seg.querySelector('h3');
    if (!h3) return;
    let badge = h3.querySelector('.seg-badge');
    if (!badge) {
      badge = document.createElement('span');
      badge.className = 'seg-badge';
      h3.appendChild(badge);
    }
    const n = segTagCount(key);
    badge.textContent = n ? n + ' 个' : '空';
  });
}

function bindSegCollapse() {
  document.querySelectorAll('.drawer .seg[data-seg]').forEach((seg) => {
    const key = seg.dataset.seg;
    const h3 = seg.querySelector('h3');
    if (!h3 || h3.dataset.bound) return;
    h3.dataset.bound = '1';
    if (COLLAPSED_BY_DEFAULT[key]) seg.classList.add('collapsed');
    h3.addEventListener('click', (e) => {
      if (e.target.closest('button') || e.target.closest('select')) return;
      seg.classList.toggle('collapsed');
    });
  });
  refreshSegBadges();
}

// 把一串英文 tag 合并进某个段（去重），返回是否有新增
function addTagsToSeg(seg, tagsText) {
  const ta = $('seg-' + seg);
  if (!ta) return false;
  const merged = (ta.value || '').split(',').map((s) => s.trim()).filter(Boolean);
  const lower = new Set(merged.map((s) => s.toLowerCase()));
  let added = 0;
  (tagsText || '').split(',').map((s) => s.trim()).filter(Boolean).forEach((t) => {
    const k = t.toLowerCase();
    if (lower.has(k)) return;
    lower.add(k);
    merged.push(t);
    added++;
  });
  if (!added) return false;
  ta.value = merged.join(', ');
  ta.dispatchEvent(new Event('input', { bubbles: true }));
  return true;
}

function renderWordgen(data) {
  const box = $('wgResults');
  box.innerHTML = '';
  if (!data || (!data.groups || !data.groups.length)) {
    const tip = document.createElement('div');
    tip.className = 'wg-msg err';
    tip.textContent = (data && data.error) || '没生成出词条，可以在这里手动写英文后存进词库';
    box.appendChild(tip);
    // 失败也给一张手工卡，保证能编辑
    box.appendChild(makeWordCard({ seg: data && data.seg || 'outfit', t: '', zh: data && data.input || '', note: '手动填写英文', unmatched: (data && data.unknown) || '' }));
    return;
  }
  // 多个段时给一个「一键填入所有段」，省得一张张卡片点
  if (data.groups.length > 1) {
    const bar = document.createElement('div');
    bar.className = 'wg-fillall';
    const b = document.createElement('button');
    b.className = 'btn';
    b.textContent = '⬇ 一键填入所有段（' + data.groups.map((g) => SEG_ZH[g.seg] || g.seg).join(' / ') + '）';
    b.onclick = () => {
      let n = 0;
      data.groups.forEach((g) => { if (addTagsToSeg(g.seg, g.t)) n++; });
      showBanner(`已把 ${n} 段的内容填进①，看一下再生成`);
    };
    bar.appendChild(b);
    box.appendChild(bar);
  }
  data.groups.forEach((g) => {
    const note = g.source === 'translate'
      ? `词典没覆盖，本地翻译：${g.zh || ''} → ${(g.en || '').slice(0, 40)}`
      : '命中：' + (g.matched || []).map((m) => m.zh).join(' + ');
    box.appendChild(makeWordCard({ seg: g.seg, t: g.t, zh: data.input, note, unmatched: data.unknown }));
  });
  if (data.unknown) {
    const miss = document.createElement('div');
    miss.className = 'wg-msg err';
    miss.textContent = '这些词词库里没有：' + data.unknown + '（可以补进词库，或手动写成英文）';
    box.appendChild(miss);
  }
}

function makeWordCard({ seg, t, zh, note, unmatched }) {
  const card = document.createElement('div');
  card.className = 'wg-card';

  const head = document.createElement('div');
  head.className = 'wg-head';
  const badge = document.createElement('span');
  badge.className = 'wg-seg';
  badge.textContent = SEG_ZH[seg] || seg;
  if (note && note.indexOf('本地翻译') >= 0) badge.classList.add('wg-seg-trans');
  const meta = document.createElement('span');
  meta.className = 'wg-meta';
  meta.textContent = note + (unmatched ? `（没认出来：${unmatched}）` : '');
  head.appendChild(badge);
  head.appendChild(meta);

  const ta = document.createElement('textarea');
  ta.value = t || '';
  ta.spellcheck = false;
  ta.placeholder = '英文 tag，逗号分隔';

  const acts = document.createElement('div');
  acts.className = 'wg-actions';

  // 存进哪一本：普通（进 git）/ 擦边 / 深层（后两本本地、不进 git，需先开档位）
  const ex = window.__extra || {};
  const lv = ex.level || 'normal';
  const lab = document.createElement('label');
  lab.className = 'wg-extra';
  lab.title = '普通词典会进 git；擦边与深层是本地词典，不进 git';
  const selBook = document.createElement('select');
  selBook.className = 'wg-book';
  [
    ['normal', '存进普通词典'],
    ['risque', '存进擦边词典' + (lv === 'risque' || lv === 'deep' ? '' : '（未启用）')],
    ['deep', '存进深层词典' + (lv === 'deep' ? '' : '（未启用）')],
  ].forEach(([v, txt]) => {
    const o = document.createElement('option');
    o.value = v;
    o.textContent = txt;
    o.disabled = txt.indexOf('未启用') >= 0;
    selBook.appendChild(o);
  });
  lab.appendChild(selBook);
  acts.appendChild(lab);

  const bSave = document.createElement('button');
  bSave.className = 'btn sm';
  bSave.textContent = '存入词库';
  bSave.onclick = async () => {
    const msg = document.createElement('div');
    msg.className = 'wg-msg';
    msg.textContent = '保存中…';
    card.appendChild(msg);
    try {
      const r = await api('/api/wordgen/save', {
        method: 'POST',
        body: JSON.stringify({ zh: zh || (t || '').slice(0, 12), t: ta.value.trim(), seg, target_book: selBook.value }),
      });
      if (r.ok) {
        msg.className = 'wg-msg ok';
        const bookName = { normal: '普通词典', risque: '擦边词典', deep: '深层词典' }[r.book] || '词典';
        msg.textContent = `已存进「${SEG_ZH[seg]}」·${bookName}，该词典共 ${r.total} 条`;
        if (r.lib) renderChipsFromLib(r.lib);
      } else {
        msg.className = 'wg-msg err';
        msg.textContent = r.error || '保存失败';
      }
    } catch (e) {
      msg.className = 'wg-msg err';
      msg.textContent = '保存失败：' + e.message;
    }
  };

  const bFill = document.createElement('button');
  bFill.className = 'btn sm primary';
  bFill.textContent = '填进这一段';
  bFill.onclick = () => {
    const ta2 = $('seg-' + seg);
    const v = ta.value.trim();
    if (!v) return;
    splitTags(v).forEach((tag) => {
      if (!hasTag(ta2.value, tag)) ta2.value = [ta2.value.trim(), tag].filter(Boolean).join(', ');
    });
    SEG[seg] = ta2.value.trim();
    syncChipState(seg);
    updateComposed();
    syncToMain();
  };

  acts.appendChild(bSave);
  acts.appendChild(bFill);
  card.appendChild(head);
  card.appendChild(ta);
  card.appendChild(acts);
  return card;
}

async function runWordgen() {
  const text = ($('wgInput').value || '').trim();
  if (!text) { showBanner('先写点中文', 'warn'); return; }
  $('wgResults').innerHTML = '<div class="wg-msg">生成中…</div>';
  try {
    const d = await api('/api/wordgen', { method: 'POST', body: JSON.stringify({ text }) });
    renderWordgen(d);
  } catch (e) {
    $('wgResults').innerHTML = '';
    renderWordgen({ ok: false, input: text, groups: [], unknown: text, error: '请求失败：' + e.message });
  }
}

function updateLocalDictNote() {
  const host = $('wgResults');
  if (!host) return;
  let el = $('extraNote');
  if (!el) {
    el = document.createElement('div');
    el.id = 'extraNote';
    el.className = 'wg-note';
    host.parentNode.insertBefore(el, host);
  }
  const n = window.__extra || {};
  const level = n.level || 'normal';
  const rq = n.risque || {};
  const dp = n.deep || {};
  const bits = [`普通 ${n.normal || 0} 条`];
  bits.push(rq.loaded ? `擦边 ${rq.loaded} 条` : '擦边未启用');
  bits.push(dp.loaded ? `深层 ${dp.loaded} 条（只用于查词）` : '深层未启用');
  el.textContent = `词典档位：${level}　·　${bits.join('　·　')}`;
  el.classList.toggle('on', level !== 'normal');
}

function renderChipsFromLib(lib) {
  if (!lib) return;
  renderChips('outfit', lib.outfit || []);
  renderChips('action', lib.action || []);
  renderChips('scene', lib.scene || []);
  renderChips('lighting', lib.lighting || []);
}

function syncChipState(seg) {
  const ta = $('seg-' + seg);
  document.querySelectorAll('#chips-' + seg + ' .chip').forEach((c) => {
    c.classList.toggle('on', !!c.title && entryOn(ta.value, c.title));
  });
}

/* --------- 按 tag（逗号分段）精确匹配，避免 swimsuit 误伤 one-piece swimsuit --------- */
function splitTags(text) {
  return (text || '').split(',').map((x) => x.trim()).filter(Boolean);
}
function hasTag(text, tag) {
  const t = (tag || '').toLowerCase();
  return splitTags(text).some((x) => x.toLowerCase() === t);
}
function removeTag(text, tag) {
  const t = (tag || '').toLowerCase();
  return splitTags(text).filter((x) => x.toLowerCase() !== t).join(', ');
}

/* 一个词条可能含多个 tag（如 white winter coat, fur trim, ...），按整组判断 */
function entryTags(tag) {
  return String(tag || '').split(',').map((s) => s.trim()).filter(Boolean);
}
function entryOn(text, tag) {
  const parts = entryTags(tag);
  return parts.length > 0 && parts.every((p) => hasTag(text, p));
}

/* --------- 生成器 -> 正向提示词框，实时同步（修「点了词条却没生效」） --------- */
function syncChar2() {
  // 手填优先：手填框有内容就用它；为空才回落到下拉选的角色卡
  const typed = ($('seg-character2') && $('seg-character2').value || '').trim();
  if (typed) { SEG.character2 = typed; return; }
  const sel = $('char2');
  if (!sel || !sel.value) { SEG.character2 = ''; return; }
  const opt = sel.selectedOptions && sel.selectedOptions[0];
  SEG.character2 = (opt && opt.dataset.shape) || '';
}

function syncToMain() {
  if (typeof refreshDetailState === 'function') refreshDetailState();
  syncChar2();
  if (typeof syncMultiVisibility === 'function') syncMultiVisibility();
  const text = composePrompt();
  if (!text) return;
  const box = $('prompt');
  if (box.value.trim() === text.trim()) return;
  box.value = text;
  const cnt = $('charCount');
  if (cnt) cnt.textContent = `${text.length} 字符`;
}

function isMulti() {
  const c = (SEG.count || '').toLowerCase();
  return /2girls|3girls|multiple|group|couple|1boy/.test(c);
}

function stripSolo(text) {
  return (text || '')
    .split(',')
    .map((x) => x.trim())
    .filter((x) => x && x !== 'solo')
    .join(', ');
}

function renderChar2(chars) {
  const sel = $('char2');
  if (!sel) return;
  const keep = sel.value;
  sel.innerHTML = '<option value="">不加（只画上面这个）</option>';
  chars.forEach((c) => {
    const o = document.createElement('option');
    o.value = c.key;
    o.textContent = c.key;
    o.dataset.shape = c.shape;
    sel.appendChild(o);
  });
  if (keep) sel.value = keep;
  sel.onchange = () => { syncToMain(); };
}

function isMulti() {
  const c = (SEG.count || '').toLowerCase();
  const hasB = ['character2', 'outfit2', 'action2', 'relation'].some((k) => (SEG[k] || '').trim());
  return hasB || /2girls|3girls|2people|multiple|group|couple|1boy/.test(c);
}

function composePrompt() {
  const multi = isMulti();
  const clean = (k) => (SEG[k] || '').trim().replace(/^[,\s]+|[,\s]+$/g, '');
  const parts = [];

  ['quality', 'count'].forEach((k) => { const v = clean(k); if (v) parts.push(v); });

  if (!multi) {
    ['character', 'outfit', 'action', 'scene', 'lighting'].forEach((k) => {
      const v = clean(k); if (v) parts.push(v);
    });
    return dedupePrompt(parts.join(', '));
  }

  // 角色 A：主体 + 服装 + 动作
  const a = [];
  const ca = clean('character');
  if (ca) a.push(stripSolo(ca));
  ['outfit', 'action'].forEach((k) => { const v = clean(k); if (v) a.push(v); });
  if (a.length) parts.push(a.join(', '));

  // 关系 / 接触
  const rel = clean('relation');
  if (rel) parts.push(rel);

  // 角色 B：主体（手填优先，其次下拉）+ 服装 + 动作
  const b = [];
  const cb = clean('character2');
  if (cb) b.push(stripSolo(cb));
  ['outfit2', 'action2'].forEach((k) => { const v = clean(k); if (v) b.push(v); });
  if (b.length) parts.push(b.join(', '));

  ['scene', 'lighting'].forEach((k) => { const v = clean(k); if (v) parts.push(v); });
  return dedupePrompt(parts.join(', '));
}

/** 整串去重（保序，大小写不敏感）：1girl / solo 这类重复出现会稀释权重 */
function dedupePrompt(text) {
  const seen = new Set();
  const out = [];
  String(text || '').split(',').forEach((raw) => {
    const t = raw.trim();
    if (!t) return;
    const key = t.toLowerCase();
    if (seen.has(key)) return;
    seen.add(key);
    out.push(t);
  });
  return out.join(', ');
}

function syncMultiVisibility() {
  const on = isMulti();
  document.querySelectorAll('.multi-only').forEach((el) => { el.hidden = !on; });
  refreshSegBadges();
}

function updateComposed() {
  $('composed').textContent = composePrompt() || '（还什么都没填）';
}

/* ---------------------------------------------------------------- 提交与轮询 */
let polling = false;
let currentPid = null;

// 把 ComfyUI 的 LoRA 列表分成「人物」和「画风」两栏
function loraGroups(list) {
  // ComfyUI 返回的 lora_name 现在带分类前缀，例如「人物\\aigrils_anima_v2.safetensors」
  const g = { 人物: [], 画风: [], 成人: [], 视频: [], 待定: [], 其它: [] };
  (list || []).forEach(function (n) {
    const p = String(n).replace(/\//g, '\\');
    const top = p.indexOf('\\') >= 0 ? p.split('\\')[0] : '';
    (g[top] || g['其它']).push(n);
  });
  return g;
}

function fillLoraSelects() {
  const elC = $('loraChar'), elS = $('loraStyle');
  if (!elC || !elS) return;
  const g = loraGroups((MODELS && MODELS.lora) || []);

  const build = function (el, keys, dflt) {
    el.innerHTML = '<option value="">不用</option>';
    keys.forEach(function (k) {
      const list = g[k] || [];
      if (!list.length) return;
      const og = document.createElement('optgroup');
      og.label = k;
      list.forEach(function (n) {
        const o = document.createElement('option');
        o.value = n;
        o.textContent = n.split('\\').pop().replace(/\.(safetensors|pt|ckpt)$/i, '');
        og.appendChild(o);
      });
      el.appendChild(og);
    });
    const flat = [];
    keys.forEach(function (k) { (g[k] || []).forEach(function (n) { flat.push(n); }); });
    const hit = flat.filter(function (n) { return n.toLowerCase().indexOf(dflt) >= 0; })[0];
    el.value = hit || '';
  };

  build(elC, ['人物', '成人', '待定'], 'aigrils_anima');
  build(elS, ['画风', '成人', '待定'], 'aigrils_krea2');
}

function collectParams(overrides) {
  const body = {
    workflow_id: $('workflowSel').value,
    prompt: $('prompt').value,
    negative: $('negative').value,
    width: +$('width').value,
    height: +$('height').value,
    steps: +$('steps').value,
    cfg: +$('cfg').value,
    sampler: $('sampler').value,
    scheduler: $('scheduler').value,
    seed: +$('seed').value,
    lora_strength: +$('lora').value,
    lora_char: ($('loraChar') || {}).value || '',
    lora_style: ($('loraStyle') || {}).value || '',
    lora_style_strength: Math.min(2, Math.max(0, +$('lora').value * 0.75)),
    tag: $('tag').value || 'aigirl',
    models: collectModels(),
  };
  Object.assign(body, overrides || {});
  return body;
}

/** 提交一次并等到出图。返回 { ok, promptId }。 */
async function runOne(overrides, label) {
  const body = collectParams(overrides);
  if (!body.prompt.trim()) {
    showBanner('正向提示词是空的，先写点什么再生成。');
    $('prompt').focus();
    return { ok: false };
  }

  setBusy(true);
  $('preview').innerHTML = `<div class="empty">${label || '已提交，等 ComfyUI 出图…'}</div>`;
  $('resultMeta').hidden = true;

  let pid;
  try {
    const d = await api('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    pid = d.prompt_id;
    currentPid = pid;
  } catch (e) {
    showBanner('提交失败：' + e.message);
    setBusy(false);
    return { ok: false };
  }

  polling = true;
  const wrap = $('progressWrap');
  wrap.hidden = false;
  wrap.classList.add('idle');
  $('progressBar').style.width = '30%';

  const t0 = Date.now();
  let ok = false;
  let lastFile = null;
  while (polling) {
    await sleep(1500);
    if (!currentPid) break;
    let st;
    try {
      st = await api('/api/job/' + currentPid);
    } catch (e) {
      showBanner('查询任务失败：' + e.message);
      break;
    }
    const secs = Math.round((Date.now() - t0) / 1000);
    const base = st.state === 'queued' ? `排队中 · 已等 ${secs}s`
      : st.state === 'running' ? `正在生成 · 已用 ${secs}s`
        : `已用 ${secs}s`;
    $('progressText').textContent = label ? `${label}｜${base}` : base;

    if (st.state === 'done') { lastFile = (st.files && st.files[0]) || null; finishJob(st, secs); ok = true; break; }
    if (st.state === 'error') {
      showBanner('生成失败：' + (st.error || 'ComfyUI 没给原因'));
      break;
    }
    if (st.state === 'unknown') {
      showBanner('任务找不到了（ComfyUI 可能中途重启），请重新生成。', 'warn');
      break;
    }
  }

  wrap.hidden = true;
  wrap.classList.remove('idle');
  polling = false;
  setBusy(false);
  return { ok, promptId: pid, file: lastFile };
}

/** A/B 对比：同一 seed、同一套参数，只把末尾一个词换掉，两张并排给你看差别。 */
async function runCompare() {
  if (polling) return;
  const a = $('cmpA').value.trim();
  const b = $('cmpB').value.trim();
  if (!a || !b) { showBanner('A 词和 B 词都要填（例如 one-piece swimsuit / maid outfit）。'); return; }
  const basePrompt = $('prompt').value.trim();
  if (!basePrompt) { showBanner('正向提示词还是空的。'); return; }

  showBanner('');
  const fixed = +$('seed').value;
  const seed = fixed >= 0 ? fixed : Math.floor(Math.random() * 999999999);
  const tag = ($('tag').value || 'aigirl') + '_cmp';

  const r1 = await runOne({ prompt: `${basePrompt}, ${a}`, seed, tag: `${tag}A` }, `对比 A｜${a.slice(0, 12)}`);
  if (!r1.ok || !r1.file) { showBanner('A 那张没跑成。', 'warn'); return; }
  const r2 = await runOne({ prompt: `${basePrompt}, ${b}`, seed, tag: `${tag}B` }, `对比 B｜${b.slice(0, 12)}`);
  if (!r2.ok || !r2.file) { showBanner('B 那张没跑成。', 'warn'); return; }

  const t = Date.now();
  $('preview').innerHTML = `
    <div class="cmp">
      <figure>
        <img src="${r1.file.url}?t=${t}" alt="A">
        <figcaption><b>A</b>：${esc(a)}</figcaption>
      </figure>
      <figure>
        <img src="${r2.file.url}?t=${t}" alt="B">
        <figcaption><b>B</b>：${esc(b)}</figcaption>
      </figure>
    </div>`;
  $('resultMeta').hidden = false;
  $('resultMeta').textContent = `同 seed ${seed} · 只差末尾一个词 · A=${a} / B=${b}`;
  showBanner('对比跑完了：两张图并排显示在右边。', 'warn');
  loadHistory();
}

/* ---------------------------------------------------------------- 视频 */
function bindVideo() {
  $('vFile').addEventListener('change', () => {
    const f = $('vFile').files[0];
    if (!f) return;
    $('vPreview').src = URL.createObjectURL(f);
    $('vPreview').hidden = false;
    $('vEmpty').hidden = true;
  });
  $('btnVideo').addEventListener('click', runVideo);
}

async function runVideo() {
  const f = $('vFile').files[0];
  if (!f) return showBanner('先选一张首帧图', 'warn');
  const prompt = ($('vPrompt').value || '').trim();
  if (!prompt) return showBanner('写点运动提示词再出', 'warn');
  const mode = $('vMode').value;
  const seconds = parseFloat($('vSeconds').value) || 5;

  setBusy(true, '上传首帧…');
  let img;
  try {
    img = await uploadRef(f);
  } catch (e) {
    setBusy(false);
    return showBanner(`首帧上传失败：${e.message}`, 'error');
  }

  const eta = mode === 'pass1' ? '一采约 4-6 分钟' : (mode === 'upscale' ? '超分约 15-20 分钟' : '二采约 45-55 分钟');
  showBanner(`视频已提交，${eta}，慢慢等。期间可以看进度条。`);
  try {
    const r = await api('/api/generate', { method: 'POST', body: JSON.stringify({
      workflow_id: 'h3_i2v',
      prompt,
      image: img,
      mode,
      seconds,
      seed: Number($('seed').value) || -1,
      steps: 8,
      width: 0,
      height: 0,
      cfg: 1,
      sampler: 'er_sde',
      scheduler: 'simple',
      lora_strength: 0.8,
      tag: ($('tag').value || 'video').trim(),
    })});
    await pollJob(r.prompt_id);
  } catch (e) {
    setBusy(false);
    showBanner(`出视频失败：${e.message}`, 'error');
  }
}

/* ---------------------------------------------------------------- 图生图 */
/** 浏览器端先把图缩一缩：最长边不超过 1024，省显存也省上传时间。 */
async function shrinkToBlob(file, maxSide = 1024) {
  const bmp = await createImageBitmap(file);
  const scale = Math.min(1, maxSide / Math.max(bmp.width, bmp.height));
  const w = Math.max(64, Math.round(bmp.width * scale));
  const h = Math.max(64, Math.round(bmp.height * scale));
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  c.getContext('2d').drawImage(bmp, 0, 0, w, h);
  return await new Promise((res) => c.toBlob(res, 'image/png'));
}

async function uploadRef() {
  const input = $('refFile');
  const f = input.files && input.files[0];
  if (!f) { showBanner('先选一张参考图。'); return null; }
  let blob;
  try { blob = await shrinkToBlob(f); }
  catch (e) { showBanner('这张图读不出来：' + e.message); return null; }

  const fd = new FormData();
  fd.append('file', blob, 'ref.png');
  const r = await fetch('/api/upload', { method: 'POST', body: fd });
  let d = null;
  try { d = await r.json(); } catch (_) { /* ignore */ }
  if (!r.ok) { showBanner('上传失败：' + ((d && d.error) || `HTTP ${r.status}`)); return null; }
  return d.name;
}

async function runImg2Img() {
  if (polling) return;
  const basePrompt = $('prompt').value.trim();
  if (!basePrompt) { showBanner('正向提示词是空的——图生图也要告诉它想变成什么样。'); return; }
  const name = await uploadRef();
  if (!name) return;

  const tag = ($('tag').value || 'aigirl') + '_i2i';
  const r = await runOne({
    workflow_id: 'anima_img2img',
    image: name,
    denoise: +$('denoise').value,
    tag,
  }, '图生图');
  if (r.ok) loadHistory();
}

async function generate() {
  if (polling) return;
  showBanner('');
  await runOne();
}

/** 批量：同一套参数连跑 N 张，每次都换 seed。 */
async function batchGenerate() {
  if (polling) return;
  const n = Math.max(1, Math.min(8, +$('batchCount').value || 1));
  if (n === 1) { await generate(); return; }

  showBanner('');
  const baseSeed = +$('seed').value;
  const baseTag = $('tag').value || 'aigirl';
  let done = 0;
  for (let i = 0; i < n; i += 1) {
    // 第一张沿用界面 seed（-1 即随机）；之后固定 seed 顺延、随机 seed 继续随机
    const seed = i === 0 ? baseSeed : (baseSeed >= 0 ? baseSeed + i : -1);
    const r = await runOne({ seed, tag: baseTag }, `批量 ${i + 1}/${n}`);
    if (!r.ok) {
      showBanner(`批量中断：第 ${i + 1} 张没成功。`, 'warn');
      break;
    }
    done += 1;
    loadHistory();
  }
  if (done > 0) showBanner(`批量完成：这次出了 ${done} 张。`, 'warn');
}

function finishJob(st, secs) {
  polling = false;
  setBusy(false);
  currentPid = null;
  const wrap = $('progressWrap');
  wrap.hidden = true;
  wrap.classList.remove('idle');

  const file = (st.files && st.files[0]) || null;
  if (!file) {
    showBanner('生成完成，但没取到图（可能没保存到 outputs）。', 'warn');
    return;
  }
  const p = st.params || {};
  const isVid = /\.(mp4|webm)$/i.test(file.name);
  $('preview').innerHTML = isVid
    ? `<video src="${file.url}?t=${Date.now()}" controls autoplay muted loop></video>`
    : `<img src="${file.url}?t=${Date.now()}" alt="结果">`;
  $('jobInfo').textContent = `${secs}s · ${file.name}`;
  const meta = $('resultMeta');
  meta.hidden = false;
  meta.textContent =
    `seed ${p.seed} · ${p.width}×${p.height} · ${p.steps}步 · CFG ${p.cfg} · ${p.sampler}/${p.scheduler} · LoRA ${p.lora_strength}` +
    `\n${p.prompt || ''}`;
  loadHistory();
}

async function cancelJob() {
  if (currentPid) {
    try { await api('/api/cancel/' + currentPid, { method: 'POST' }); } catch (_) { /* 忽略 */ }
  }
  polling = false;
  currentPid = null;
  $('progressWrap').hidden = true;
  $('progressText').textContent = '已取消';
  setBusy(false);
  showBanner('已取消这个任务。', 'warn');
}

/* ---------------------------------------------------------------- 历史 */
let histQuery = '';

function fmtBytes(n) {
  if (!n && n !== 0) return '-';
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

function debounce(fn, ms) {
  let t;
  return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

async function loadHistory() {
  let d;
  try {
    d = await api('/api/history?limit=60&q=' + encodeURIComponent(histQuery));
  } catch (_) { return; }
  const box = $('history');
  if (!d.items.length) {
    box.innerHTML = `<div class="empty sm">${histQuery ? '没有匹配的作品' : '还没有作品'}</div>`;
    return;
  }
  box.innerHTML = '';
  d.items.forEach((it) => {
    const div = document.createElement('div');
    div.className = 'thumb';
    div.title = `${it.tag || it.name}\nseed ${it.seed ?? '-'} · ${it.w || '?'}x${it.h || '?'} · ${it.steps ?? '?'} 步`;
    div.innerHTML = it.kind === 'video'
      ? `<video src="${it.url}" muted preload="metadata"></video><span class="vbadge">▶</span>`
      : `<img src="${it.url}" alt="${esc(it.name)}" loading="lazy">`;
    div.onclick = () => openLightbox(it);
    box.appendChild(div);
  });
}

function openLightbox(it) {
  const isV = it.kind === 'video' || /\.(mp4|webm)$/i.test(it.name);
  $('lbImg').hidden = isV;
  $('lbVideo').hidden = !isV;
  if (isV) {
    $('lbVideo').src = it.url;
    $('lbImg').src = '';
  } else {
    $('lbVideo').src = '';
    $('lbImg').src = it.url;
  }
  $('lbName').textContent = it.name;
  $('lbMeta').textContent = `${it.tag || '未命名'} · seed ${it.seed ?? '-'} · ${it.w || '?'}x${it.h || '?'} · ${it.steps ?? '?'} 步 · ${fmtBytes(it.size)}`;
  $('btnLbDel').dataset.name = it.name;
  $('lightbox').hidden = false;
}

function closeLightbox() {
  $('lightbox').hidden = true;
  $('lbImg').src = '';
  const v = $('lbVideo');
  v.pause();
  v.src = '';
}

async function deleteCurrentImage() {
  const name = $('btnLbDel').dataset.name;
  if (!name) return;
  if (!confirm(`确定删掉这张吗？\n${name}\n\n删了就找不回来了。`)) return;
  try {
    await api('/api/history/' + encodeURIComponent(name), { method: 'DELETE' });
  } catch (e) {
    showBanner(`删除失败：${e.message}`, 'error');
    return;
  }
  closeLightbox();
  showBanner('已删除这张图。', 'warn');
  loadHistory();
}

/* ---------------------------------------------------------------- 参数组 */
async function loadPresets() {
  let d;
  try { d = await api('/api/presets'); } catch (_) { return; }
  const sel = $('presetSel');
  sel.innerHTML = '<option value="">载入参数组…</option>';
  (d.items || []).forEach((p) => {
    const v = p.params || {};
    const bits = [];
    if (v.width && v.height) bits.push(`${v.width}x${v.height}`);
    if (v.steps) bits.push(`${v.steps}步`);
    if (v.lora_strength != null) bits.push(`LoRA ${v.lora_strength}`);
    const o = document.createElement('option');
    o.value = p.name;
    o.textContent = bits.length ? `${p.name} · ${bits.join(' · ')}` : p.name;
    sel.appendChild(o);
  });
}

async function savePreset() {
  const name = prompt('给这套参数起个名字：', $('tag').value || '我的参数');
  if (!name) return;
  const params = {
    workflow_id: $('workflowSel').value,
    width: +$('width').value, height: +$('height').value,
    steps: +$('steps').value, cfg: +$('cfg').value,
    sampler: $('sampler').value, scheduler: $('scheduler').value,
    lora_strength: +$('lora').value, negative: $('negative').value,
    tag: $('tag').value,
    prompt: $('prompt').value,
    seed: +$('seed').value,
  };
  try {
    await api('/api/presets', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, params }),
    });
    await loadPresets();
    $('presetSel').value = name;
    showBanner(`已存参数组「${name}」`, 'warn');
  } catch (e) { showBanner('存参数失败：' + e.message); }
}

async function deletePreset() {
  const sel = $('presetSel');
  const name = sel.value;
  if (!name) { showBanner('先在下拉里选一个参数组，再点删除。', 'warn'); return; }
  if (!confirm(`删掉参数组「${name}」？`)) return;
  try {
    await api('/api/presets/' + encodeURIComponent(name), { method: 'DELETE' });
    await loadPresets();
    showBanner(`已删除参数组「${name}」`, 'warn');
  } catch (e) { showBanner('删除失败：' + e.message); }
}

function applyPreset(name) {
  if (!name) return;
  api('/api/presets').then((d) => {
    const p = (d.items || []).find((i) => i.name === name);
    if (!p) return;
    const v = p.params || {};
    if (v.workflow_id) $('workflowSel').value = v.workflow_id;
    // 参数名 ≠ 控件 id：lora_strength 对应的是 #lora，别直接拿 key 当 id 用
    const MAP = {
      width: 'width', height: 'height', steps: 'steps', cfg: 'cfg',
      sampler: 'sampler', scheduler: 'scheduler', lora_strength: 'lora', tag: 'tag',
    };
    Object.keys(MAP).forEach((k) => {
      if (v[k] == null) return;
      const el = $(MAP[k]);
      if (el) el.value = v[k];
    });
    if (v.negative != null) $('negative').value = v.negative;
    if (v.prompt != null) $('prompt').value = v.prompt;
    if (v.seed != null) $('seed').value = v.seed;
    $('charCount').textContent = `${$('prompt').value.length} 字符`;
    showBanner(`已载入参数组「${name}」（提示词、seed 一起还原）`, 'warn');
  }).catch(() => {});
}

/* ---------------------------------------------------------------- 事件 */
function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function bindEvents() {
  $('btnGen').onclick = generate;
  $('btnCancel').onclick = cancelJob;
  $('btnRefresh').onclick = loadHistory;
  $('btnBatch').onclick = batchGenerate;
  $('btnCompare').onclick = runCompare;
  $('btnImg2Img').onclick = runImg2Img;
  $('denoise').oninput = (e) => { $('denoiseVal').textContent = (+e.target.value).toFixed(2); };
  $('refFile').onchange = () => {
    const f = $('refFile').files && $('refFile').files[0];
    const img = $('refPreview');
    if (!f) { img.hidden = true; $('refEmpty').hidden = false; return; }
    img.src = URL.createObjectURL(f);
    img.hidden = false;
    $('refEmpty').hidden = true;
  };
  $('histSearch').oninput = debounce((e) => { histQuery = e.target.value; loadHistory(); }, 300);
  $('btnLbClose').onclick = closeLightbox;
  $('btnLbDel').onclick = deleteCurrentImage;
  $('lightbox').onclick = (e) => { if (e.target.id === 'lightbox') closeLightbox(); };
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !$('lightbox').hidden) closeLightbox();
  });
  $('btnNeg').onclick = () => { const b = $('negBox'); b.hidden = !b.hidden; };
  $('btnDice').onclick = () => { $('seed').value = Math.floor(Math.random() * 2 ** 31); };

  $('workflowSel').onchange = (e) => applyWorkflow(e.target.value);
  const tabs = $('tabs');
  if (tabs) {
    tabs.addEventListener('click', (e) => {
      const b = e.target.closest('.tab');
      if (b) switchTab(b.dataset.tab);
    });
  }
  const btnRM = $('btnReloadModels');
  if (btnRM) {
    btnRM.onclick = async () => {
      btnRM.disabled = true;
      btnRM.textContent = '读取中…';
      await loadModels(true);
      renderModelSlots($('workflowSel').value);
      btnRM.disabled = false;
      btnRM.textContent = '刷新模型';
      showBanner(MODELS ? '模型清单已刷新' : '读不到模型清单，检查 ComfyUI 是否在线', MODELS ? '' : 'warn');
    };
  }
  $('sizePreset').onchange = (e) => {
    const meta = WF_META[$('workflowSel').value];
    const p = meta && meta.size_presets && meta.size_presets[e.target.value];
    if (p) { $('width').value = p.width; $('height').value = p.height; }
  };

  $('prompt').oninput = () => { $('charCount').textContent = `${$('prompt').value.length} 字符`; };

  $('btnSavePreset').onclick = savePreset;
  $('btnDelPreset').onclick = deletePreset;
  $('presetSel').onchange = (e) => { applyPreset(e.target.value); e.target.value = ''; };

  // 生成器
  $('btnBuilder').onclick = () => { $('builder').hidden = false; updateComposed(); };
  $('btnCloseBuilder').onclick = () => { $('builder').hidden = true; };
  $('btnWordgen').onclick = runWordgen;
  $('wgInput').onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); runWordgen(); } };
  $('btnFill').onclick = () => {
    const text = composePrompt();
    if (!text) { showBanner('生成器里还是空的', 'warn'); return; }
    $('prompt').value = text;
    $('charCount').textContent = `${text.length} 字符`;
    $('builder').hidden = true;
    showBanner('已填入正向提示词', 'warn');
  };
  $('btnResetSeg').onclick = () => {
    SEG_NAMES.forEach((k) => { $('seg-' + k).value = ''; SEG[k] = ''; syncChipState(k); });
    updateComposed();
  };
  SEG_NAMES.forEach((k) => {
    $('seg-' + k).oninput = (e) => {
      SEG[k] = e.target.value.trim();
      syncChipState(k);
      updateComposed();
      syncToMain();
    };
  });
}

/* ---------------------------------------------------------------- 启动 */
(async function boot() {
  bindEvents();
  await loadHealth();
  await loadWorkflows();
  await loadOptions();
  bindDetailButtons();
  bindVideo();
  await loadModels();
  loadPaths();
  await loadBuilder();
  bindSegCollapse();
  await loadPresets();
  await loadHistory();
  $('charCount').textContent = `${$('prompt').value.length} 字符`;
  switchTab(CURRENT_TAB);
  syncMultiVisibility();
  setInterval(loadHealth, 15000);
})();
