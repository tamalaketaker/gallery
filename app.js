/* Gallery — 軽量 写真ギャラリー
 * 写真は IndexedDB にのみ保存。ネットワークへの送信は一切行わない。
 */
(() => {
  'use strict';

  const THUMB_SIZE = 400;      // サムネイルの短辺(px)
  const THUMB_QUALITY = 0.8;
  const CELL_SIZES = [110, 160, 230];
  const CELL_SIZES_PHONE = [70, 96, 150]; // iPhone 縦: 4列 / 3列 / 2列
  const phoneMQ = matchMedia('(max-width: 600px)');

  const $ = (s) => document.querySelector(s);
  const grid = $('#grid');
  const empty = $('#empty');
  const countEl = $('#count');
  const sizeBtn = $('#sizeBtn');
  const sortBtn = $('#sortBtn');
  const selectBtn = $('#selectBtn');
  const deleteSelBtn = $('#deleteSelBtn');
  const toast = $('#toast');
  const toastBar = $('#toastBar');
  const toastText = $('#toastText');
  const viewer = $('#viewer');
  const ambient = $('#ambient');
  const track = $('#track');
  const vpos = $('#vpos');
  const vdate = $('#vdate');
  const vtime = $('#vtime');

  /* ================= IndexedDB ================= */
  // meta:   { id, sig, added, date } … 一覧表示用の軽いデータ (date = 撮影日時 ms)
  // thumbs: { id, blob }              … サムネイル
  // photos: { id, blob, name }        … 元画像
  let dbp;
  function db() {
    return dbp ||= new Promise((resolve, reject) => {
      const req = indexedDB.open('gallery', 1);
      req.onupgradeneeded = () => {
        const d = req.result;
        d.createObjectStore('meta', { keyPath: 'id', autoIncrement: true });
        d.createObjectStore('thumbs', { keyPath: 'id' });
        d.createObjectStore('photos', { keyPath: 'id' });
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }
  const reqP = (r) => new Promise((res, rej) => { r.onsuccess = () => res(r.result); r.onerror = () => rej(r.error); });
  const txDone = (t) => new Promise((res, rej) => { t.oncomplete = () => res(); t.onerror = t.onabort = () => rej(t.error); });

  async function getAllMeta() {
    const d = await db();
    return reqP(d.transaction('meta').objectStore('meta').getAll());
  }
  async function putMeta(rec) {
    const d = await db();
    const t = d.transaction('meta', 'readwrite');
    t.objectStore('meta').put(rec);
    await txDone(t);
  }
  async function getBlob(store, id) {
    const d = await db();
    const rec = await reqP(d.transaction(store).objectStore(store).get(id));
    return rec && rec.blob;
  }
  async function addPhoto(file, thumb, sig, date) {
    const d = await db();
    const t = d.transaction(['meta', 'thumbs', 'photos'], 'readwrite');
    const rec = { sig, added: Date.now(), date };
    rec.id = await reqP(t.objectStore('meta').add(rec));
    t.objectStore('thumbs').put({ id: rec.id, blob: thumb });
    t.objectStore('photos').put({ id: rec.id, blob: file, name: file.name });
    await txDone(t);
    return rec;
  }
  async function deletePhotos(idList) {
    const d = await db();
    const t = d.transaction(['meta', 'thumbs', 'photos'], 'readwrite');
    for (const id of idList) {
      t.objectStore('meta').delete(id);
      t.objectStore('thumbs').delete(id);
      t.objectStore('photos').delete(id);
    }
    await txDone(t);
  }

  /* ================= EXIF ================= */
  // JPEG の Exif (APP1) を読む軽量パーサ。{ ifd0, exif, gps } を返す。
  async function readExif(blob) {
    try {
      const v = new DataView(await blob.slice(0, 256 * 1024).arrayBuffer());
      if (v.getUint16(0) !== 0xFFD8) return null;
      let o = 2;
      while (o + 10 < v.byteLength) {
        const marker = v.getUint16(o);
        if ((marker & 0xFF00) !== 0xFF00 || marker === 0xFFDA) return null;
        const len = v.getUint16(o + 2);
        if (marker === 0xFFE1 && v.getUint32(o + 4) === 0x45786966) return readTiff(v, o + 10);
        o += 2 + len;
      }
    } catch { /* 読めなければ null */ }
    return null;
  }
  const TYPE_SIZE = { 1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8 };
  function readTiff(v, t) {
    const le = v.getUint16(t) === 0x4949;
    const u16 = (p) => v.getUint16(p, le);
    const u32 = (p) => v.getUint32(p, le);
    const value = (e) => {
      const type = u16(e + 2), count = u32(e + 4);
      const size = (TYPE_SIZE[type] || 1) * count;
      const p = size <= 4 ? e + 8 : t + u32(e + 8);
      if (p + size > v.byteLength) return undefined;
      const arr = [];
      for (let i = 0; i < count && i < 64; i++) {
        switch (type) {
          case 2: { // ASCII は文字列で返す
            let s = '';
            for (let j = 0; j < count; j++) { const c = v.getUint8(p + j); if (!c) break; s += String.fromCharCode(c); }
            try { s = decodeURIComponent(escape(s)); } catch {}
            return s.trim();
          }
          case 1: case 7: arr.push(v.getUint8(p + i)); break;
          case 3: arr.push(u16(p + i * 2)); break;
          case 4: arr.push(u32(p + i * 4)); break;
          case 9: arr.push(v.getInt32(p + i * 4, le)); break;
          case 5: { const d = u32(p + i * 8 + 4); arr.push(d ? u32(p + i * 8) / d : 0); break; }
          case 10: { const d = v.getInt32(p + i * 8 + 4, le); arr.push(d ? v.getInt32(p + i * 8, le) / d : 0); break; }
          default: return undefined;
        }
      }
      return arr.length === 1 ? arr[0] : arr;
    };
    const ifd = (off) => {
      const out = {};
      if (!off || t + off + 2 > v.byteLength) return out;
      const n = u16(t + off);
      for (let i = 0; i < n; i++) {
        const e = t + off + 2 + i * 12;
        if (e + 12 > v.byteLength) break;
        out[u16(e)] = value(e);
      }
      return out;
    };
    const ifd0 = ifd(u32(t + 4));
    return { ifd0, exif: ifd(ifd0[0x8769]), gps: ifd(ifd0[0x8825]) };
  }
  function exifTime(x) {
    const s = x && (x.exif[0x9003] || x.exif[0x9004] || x.ifd0[0x0132]);
    const m = typeof s === 'string' && s.match(/^(\d{4}):(\d\d):(\d\d) (\d\d):(\d\d):(\d\d)/);
    if (!m || m[1] === '0000') return null;
    const d = new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5], +m[6]).getTime();
    return Number.isFinite(d) ? d : null;
  }
  const exifDate = async (blob) => exifTime(await readExif(blob));

  /* ================= 日付の表示 ================= */
  const WD = ['日', '月', '火', '水', '木', '金', '土'];
  const monthKey = (t) => { const d = new Date(t); return d.getFullYear() * 100 + d.getMonth(); };
  const monthLabel = (t) => { const d = new Date(t); return `${d.getFullYear()}年${d.getMonth() + 1}月`; };
  const fullDate = (t) => { const d = new Date(t); return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日 ${WD[d.getDay()]}曜日`; };
  const timeStr = (t) => { const d = new Date(t); return `${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`; };

  /* ================= 状態 ================= */
  let items = [];             // { id, date } 撮影日の古い順
  let ids = [];               // items の id だけ
  const metaById = new Map();
  const sigs = new Set();     // 重複取り込み防止
  const cells = new Map();    // id -> cell element
  const thumbUrls = new Map();// id -> objectURL
  let selecting = false;
  const selected = new Set();

  // 並び順: 'asc' = 古い順 / 'desc' = 新しい順（端末に記憶）
  let order = localStorage.getItem('order') === 'desc' ? 'desc' : 'asc';
  const sortItems = () => {
    const dir = order === 'asc' ? 1 : -1;
    items.sort((a, b) => dir * (a.date - b.date || a.id - b.id));
    ids = items.map((x) => x.id);
  };

  /* ================= グリッド ================= */
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      const id = +e.target.dataset.id;
      if (e.isIntersecting) loadThumb(id, e.target);
      else unloadThumb(id, e.target);
    }
  }, { rootMargin: '1200px 0px' });

  async function loadThumb(id, cell) {
    if (thumbUrls.has(id)) return;
    thumbUrls.set(id, null); // 読み込み中
    const blob = await getBlob('thumbs', id).catch(() => null);
    if (!thumbUrls.has(id) || !blob) { thumbUrls.delete(id); return; }
    const url = URL.createObjectURL(blob);
    thumbUrls.set(id, url);
    const img = cell.firstChild;
    img.onload = () => img.classList.add('loaded');
    img.src = url;
  }
  function unloadThumb(id, cell) {
    const url = thumbUrls.get(id);
    thumbUrls.delete(id);
    if (url) {
      const img = cell.firstChild;
      img.classList.remove('loaded');
      img.removeAttribute('src');
      URL.revokeObjectURL(url);
    }
  }

  function makeCell(id) {
    const cell = document.createElement('div');
    cell.className = 'cell';
    cell.dataset.id = id;
    const img = document.createElement('img');
    img.alt = '';
    img.decoding = 'async';
    cell.appendChild(img);
    cells.set(id, cell);
    io.observe(cell);
    return cell;
  }

  function removeCell(id) {
    const cell = cells.get(id);
    if (!cell) return;
    io.unobserve(cell);
    unloadThumb(id, cell);
    cell.remove();
    cells.delete(id);
  }

  // 月ごとのセクションに並べ直す（既存のセルは再利用）
  function render() {
    const frag = document.createDocumentFragment();
    let key = null, tiles = null, small = null, n = 0;
    const flush = () => { if (small) small.textContent = `${n}枚`; };
    for (const it of items) {
      const k = monthKey(it.date);
      if (k !== key) {
        flush();
        key = k; n = 0;
        const sec = document.createElement('section');
        sec.className = 'day';
        const h = document.createElement('h2');
        h.textContent = monthLabel(it.date);
        small = document.createElement('small');
        h.appendChild(small);
        tiles = document.createElement('div');
        tiles.className = 'tiles';
        sec.append(h, tiles);
        frag.appendChild(sec);
      }
      tiles.appendChild(cells.get(it.id) || makeCell(it.id));
      n++;
    }
    flush();
    grid.replaceChildren(frag);
    updateUI();
  }
  let renderQueued = false;
  const queueRender = () => {
    if (renderQueued) return;
    renderQueued = true;
    requestAnimationFrame(() => { renderQueued = false; render(); });
  };

  function updateUI() {
    const n = ids.length;
    countEl.textContent = n ? `${n}枚の写真` : '端末内に保存';
    empty.hidden = n > 0;
    selectBtn.hidden = n === 0;
    sizeBtn.hidden = n === 0 || selecting;
    sortBtn.hidden = n === 0 || selecting;
    if (n === 0 && selecting) toggleSelect(false);
    deleteSelBtn.disabled = selected.size === 0;
    deleteSelBtn.lastChild.textContent = selected.size ? `削除 (${selected.size})` : '削除';
  }

  grid.addEventListener('click', (e) => {
    const cell = e.target.closest('.cell');
    if (!cell) return;
    const id = +cell.dataset.id;
    if (selecting) {
      if (selected.has(id)) { selected.delete(id); cell.classList.remove('sel'); }
      else { selected.add(id); cell.classList.add('sel'); }
      updateUI();
    } else {
      openViewer(ids.indexOf(id));
    }
  });

  // 表示サイズ切替（3段階、端末に記憶）
  let sizeIdx = +(localStorage.getItem('cellSize') ?? 1);
  if (!(sizeIdx in CELL_SIZES)) sizeIdx = 1;
  const applySize = () => {
    const sizes = phoneMQ.matches ? CELL_SIZES_PHONE : CELL_SIZES;
    document.documentElement.style.setProperty('--cell', `${sizes[sizeIdx]}px`);
  };
  applySize();
  phoneMQ.addEventListener('change', applySize);
  sizeBtn.addEventListener('click', () => {
    sizeIdx = (sizeIdx + 1) % CELL_SIZES.length;
    localStorage.setItem('cellSize', sizeIdx);
    applySize();
  });

  // 並び順切替
  const applyOrderLabel = () => {
    sortBtn.lastChild.textContent = order === 'asc' ? '古い順' : '新しい順';
    sortBtn.classList.toggle('desc', order === 'desc');
  };
  applyOrderLabel();
  sortBtn.addEventListener('click', () => {
    order = order === 'asc' ? 'desc' : 'asc';
    localStorage.setItem('order', order);
    applyOrderLabel();
    sortItems();
    render();
    window.scrollTo({ top: 0 });
  });

  /* ================= 選択・削除 ================= */
  function toggleSelect(on = !selecting) {
    selecting = on;
    document.body.classList.toggle('selecting', on);
    selectBtn.textContent = on ? 'キャンセル' : '選択';
    deleteSelBtn.hidden = !on;
    $('#addBtn').hidden = on;
    if (!on) {
      for (const id of selected) cells.get(id)?.classList.remove('sel');
      selected.clear();
    }
    updateUI();
  }
  selectBtn.addEventListener('click', () => toggleSelect());

  async function removeIds(list) {
    await deletePhotos(list);
    const del = new Set(list);
    for (const id of list) {
      const m = metaById.get(id);
      if (m) sigs.delete(m.sig);
      metaById.delete(id);
      removeCell(id);
      selected.delete(id);
    }
    items = items.filter((x) => !del.has(x.id));
    ids = items.map((x) => x.id);
    render();
  }

  deleteSelBtn.addEventListener('click', async () => {
    if (!selected.size) return;
    if (!confirm(`${selected.size}枚の写真を削除しますか？\n（このアプリ内のデータのみ削除され、iPadの写真アプリには影響しません）`)) return;
    await removeIds([...selected]);
    toggleSelect(false);
  });

  /* ================= 取り込み ================= */
  async function makeThumb(file) {
    const url = URL.createObjectURL(file);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      const w = img.naturalWidth, h = img.naturalHeight;
      const scale = Math.min(1, THUMB_SIZE / Math.min(w, h));
      const cw = Math.max(1, Math.round(w * scale));
      const ch = Math.max(1, Math.round(h * scale));
      const canvas = document.createElement('canvas');
      canvas.width = cw; canvas.height = ch;
      const ctx = canvas.getContext('2d');
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(img, 0, 0, cw, ch);
      const blob = await new Promise((res) => canvas.toBlob(res, 'image/jpeg', THUMB_QUALITY));
      canvas.width = canvas.height = 0; // メモリ解放(Safari)
      if (!blob) throw new Error('toBlob failed');
      return blob;
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  let toastTimer;
  function showToast(text, ratio) {
    clearTimeout(toastTimer);
    toast.hidden = false;
    toastText.textContent = text;
    toastBar.style.display = ratio == null ? 'none' : '';
    if (ratio != null) toastBar.style.width = `${ratio * 100}%`;
  }
  const hideToast = (ms) => { toastTimer = setTimeout(() => { toast.hidden = true; }, ms); };

  async function importFiles(fileList) {
    const files = [...fileList].filter((f) => f.type.startsWith('image/') || /\.(jpe?g|png|gif|webp|heic|heif|avif)$/i.test(f.name));
    if (!files.length) return;

    let done = 0, added = 0, skipped = 0, failed = 0;
    const tick = () => showToast(`読み込み中… ${done} / ${files.length}`, done / files.length);
    tick();

    for (const file of files) {
      const sig = `${file.name}|${file.size}|${file.lastModified}`;
      if (sigs.has(sig)) { skipped++; done++; tick(); continue; }
      try {
        const [thumb, date] = await Promise.all([makeThumb(file), exifDate(file)]);
        const rec = await addPhoto(file, thumb, sig, date || file.lastModified || Date.now());
        sigs.add(sig);
        metaById.set(rec.id, rec);
        items.push({ id: rec.id, date: rec.date });
        sortItems();
        queueRender();
        added++;
      } catch (err) {
        console.warn('import failed', file.name, err);
        failed++;
      }
      done++; tick();
    }

    let msg = added ? `✓ ${added}枚 追加しました` : '追加された写真はありません';
    if (skipped) msg += `（重複 ${skipped}枚）`;
    if (failed) msg += `／${failed}枚 読み込めませんでした`;
    showToast(msg, 1);
    hideToast(2800);

    // ストレージが自動削除されにくくなるよう永続化を要求
    if (added && navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {});
  }
  for (const input of [$('#fileInput'), $('#fileInput2')]) {
    input.addEventListener('change', () => { const f = input.files; importFiles(f).finally(() => { input.value = ''; }); });
  }

  /* ================= ビューア ================= */
  let index = 0;
  const fullUrls = new Map(); // id -> objectURL (前後3枚分のみ保持)
  const slides = () => track.children; // [prev, cur, next]
  let ambientUrl = null, ambientId = null;

  async function fillSlide(slide, i) {
    const img = slide.firstElementChild;
    const id = ids[i];
    img.dataset.id = id ?? '';
    if (id === undefined) { img.removeAttribute('src'); return; }
    let url = fullUrls.get(id);
    if (!url) {
      const t = thumbUrls.get(id); // まずサムネイルを仮表示
      if (t) img.src = t; else img.removeAttribute('src');
      const blob = await getBlob('photos', id).catch(() => null);
      if (!blob || img.dataset.id !== String(id)) return;
      url = fullUrls.get(id) || URL.createObjectURL(blob);
      fullUrls.set(id, url);
    }
    if (img.dataset.id === String(id)) img.src = url;
  }

  // 背景に現在の写真をぼかして敷く（サムネイルを使うので軽い）
  async function setAmbient(id) {
    if (id === ambientId) return;
    ambientId = id;
    const blob = await getBlob('thumbs', id).catch(() => null);
    if (ambientId !== id || !blob) return;
    const old = ambientUrl;
    ambientUrl = URL.createObjectURL(blob);
    ambient.style.backgroundImage = `url("${ambientUrl}")`;
    if (old) setTimeout(() => URL.revokeObjectURL(old), 600);
  }

  /* ---- 情報パネル（Exif） ---- */
  const infoPanel = $('#info');
  const infoBtn = $('#infoBtn');
  let infoOpen = localStorage.getItem('infoOpen') === '1';
  let infoToken = 0;
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const first = (x) => (Array.isArray(x) ? x[0] : x);

  // JPEG(SOF) / PNG(IHDR) のヘッダから画素数を読む
  async function imageSize(blob) {
    try {
      const v = new DataView(await blob.slice(0, 512 * 1024).arrayBuffer());
      if (v.getUint32(0) === 0x89504E47) return [v.getUint32(16), v.getUint32(20)];
      if (v.getUint16(0) !== 0xFFD8) return null;
      let o = 2;
      while (o + 9 < v.byteLength) {
        const m = v.getUint16(o);
        if ((m & 0xFF00) !== 0xFF00) return null;
        if (m >= 0xFFC0 && m <= 0xFFCF && m !== 0xFFC4 && m !== 0xFFC8 && m !== 0xFFCC) return [v.getUint16(o + 7), v.getUint16(o + 5)];
        o += 2 + v.getUint16(o + 2);
      }
    } catch {}
    return null;
  }

  const fmtBytes = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);
  const fmtNum = (n, d = 1) => String(+n.toFixed(d));
  function fmtExposure(t) {
    if (!t) return null;
    return t >= 1 ? `${fmtNum(t)} 秒` : `1/${Math.round(1 / t)} 秒`;
  }
  function gpsDeg(dms, ref) {
    if (!Array.isArray(dms) || dms.length < 3) return null;
    const d = dms[0] + dms[1] / 60 + dms[2] / 3600;
    return /[SW]/.test(ref || '') ? -d : d;
  }

  async function updateInfo() {
    infoPanel.hidden = !infoOpen;
    infoBtn.classList.toggle('on', infoOpen);
    viewer.classList.toggle('info-open', infoOpen);
    if (!infoOpen) return;
    const it = items[index];
    if (!it) return;
    const tok = ++infoToken;
    const d = await db();
    const rec = await reqP(d.transaction('photos').objectStore('photos').get(it.id)).catch(() => null);
    if (tok !== infoToken || !rec) return;
    const blob = rec.blob;
    const [x, size] = await Promise.all([readExif(blob), imageSize(blob)]);
    if (tok !== infoToken) return;

    const i0 = (x && x.ifd0) || {}, ex = (x && x.exif) || {}, gps = (x && x.gps) || {};
    let html = `<div class="i-head"><div class="i-date">${esc(fullDate(it.date))}</div><div class="i-time">${esc(timeStr(it.date))}</div></div>`;

    // カメラ・撮影設定
    const make = i0[0x010F], model = i0[0x0110];
    const camera = model ? (make && !model.startsWith(make) ? `${make} ${model}` : model) : make;
    const lens = ex[0xA434];
    const chips = [];
    const iso = first(ex[0x8827]);
    if (iso) chips.push(`ISO ${iso}`);
    const focal = ex[0x920A], f35 = first(ex[0xA405]);
    if (focal) chips.push(`${fmtNum(focal)} mm`);
    if (f35 && Math.round(focal) !== f35) chips.push(`35mm換算 ${f35} mm`);
    const fn = ex[0x829D];
    if (fn) chips.push(`ƒ${fn.toFixed(1)}`);
    const exp = fmtExposure(ex[0x829A]);
    if (exp) chips.push(exp);
    const bias = ex[0x9204];
    if (typeof bias === 'number') chips.push(`${bias > 0 ? '+' : bias < 0 ? '−' : '±'}${fmtNum(Math.abs(bias))} EV`);

    if (camera || lens || chips.length) {
      html += '<div class="i-cam">';
      html += `<div class="i-model">${esc(camera || '不明なカメラ')}</div>`;
      if (lens) html += `<div class="i-lens">${esc(lens)}</div>`;
      if (chips.length) html += `<div class="i-chips">${chips.map((c) => `<span>${esc(c)}</span>`).join('')}</div>`;
      html += '</div>';
    } else {
      html += '<div class="i-none">カメラ情報がありません</div>';
    }

    // ファイル情報など
    const rows = [];
    if (rec.name) rows.push(['ファイル名', rec.name]);
    let wh = size;
    if (wh && [5, 6, 7, 8].includes(first(i0[0x0112]))) wh = [wh[1], wh[0]]; // 回転を考慮
    if (wh) rows.push(['解像度', `${wh[0]} × ${wh[1]}（${fmtNum((wh[0] * wh[1]) / 1e6)} MP）`]);
    rows.push(['サイズ', fmtBytes(blob.size)]);
    if (blob.type) rows.push(['形式', blob.type.replace('image/', '').toUpperCase()]);
    const flash = first(ex[0x9209]);
    if (typeof flash === 'number') rows.push(['フラッシュ', flash & 1 ? '発光' : '非発光']);
    const wb = first(ex[0xA403]);
    if (typeof wb === 'number') rows.push(['ホワイトバランス', wb ? 'マニュアル' : 'オート']);
    if (i0[0x0131]) rows.push(['ソフトウェア', i0[0x0131]]);
    const lat = gpsDeg(gps[2], gps[1]), lon = gpsDeg(gps[4], gps[3]);
    if (lat != null && lon != null) {
      let pos = `${lat.toFixed(5)}, ${lon.toFixed(5)}`;
      const alt = gps[6];
      if (typeof alt === 'number') pos += `（標高 ${Math.round(first(gps[5]) === 1 ? -alt : alt)} m）`;
      rows.push(['位置', pos]);
    }
    html += `<dl class="i-rows">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>`;
    infoPanel.innerHTML = html;
  }

  infoBtn.addEventListener('click', () => {
    infoOpen = !infoOpen;
    localStorage.setItem('infoOpen', infoOpen ? '1' : '0');
    updateInfo();
  });

  function pruneFullUrls() {
    const keep = new Set([ids[index - 1], ids[index], ids[index + 1]]);
    for (const [id, url] of fullUrls) {
      if (!keep.has(id)) { URL.revokeObjectURL(url); fullUrls.delete(id); }
    }
  }

  function renderViewer() {
    const s = slides();
    fillSlide(s[0], index - 1);
    fillSlide(s[1], index);
    fillSlide(s[2], index + 1);
    const it = items[index];
    vdate.textContent = fullDate(it.date);
    vtime.textContent = timeStr(it.date);
    vpos.textContent = `${index + 1} / ${ids.length}`;
    setAmbient(it.id);
    updateInfo();
    pruneFullUrls();
  }

  function openViewer(i) {
    if (i < 0) return;
    index = i;
    viewer.hidden = false;
    viewer.classList.remove('hide-ui');
    document.body.classList.add('noscroll');
    setTrack(0, 0, false);
    renderViewer();
  }

  function closeViewer() {
    viewer.hidden = true;
    document.body.classList.remove('noscroll');
    for (const img of track.querySelectorAll('img')) { img.removeAttribute('src'); img.dataset.id = ''; }
    for (const url of fullUrls.values()) URL.revokeObjectURL(url);
    fullUrls.clear();
    if (ambientUrl) URL.revokeObjectURL(ambientUrl);
    ambientUrl = ambientId = null;
    ambient.style.backgroundImage = '';
    // 見ていた写真が見えるようにスクロール
    cells.get(ids[index])?.scrollIntoView({ block: 'nearest' });
  }

  function setTrack(x, y, anim, unitX = 'px') {
    track.classList.toggle('anim', anim);
    track.style.transform = `translate3d(${x}${unitX}, ${y}px, 0) scale(${1 - Math.min(0.25, Math.abs(y) / 1600)})`;
    const fade = Math.min(1, Math.abs(y) / 400);
    viewer.style.backgroundColor = `rgba(0,0,0,${1 - fade})`;
    ambient.style.opacity = String(1 - fade);
  }

  let animating = false;
  function animate(x, y, unitX, done) {
    animating = true;
    setTrack(x, y, true, unitX);
    let finished = false;
    const end = () => {
      if (finished) return;
      finished = true;
      track.removeEventListener('transitionend', end);
      animating = false;
      done && done();
    };
    track.addEventListener('transitionend', end);
    setTimeout(end, 380); // transitionend が来ない場合の保険
  }

  function go(dir) {
    const next = index + dir;
    if (next < 0 || next >= ids.length) { animate(0, 0, 'px'); return; }
    animate(-dir * 100, 0, '%', () => {
      const s = slides();
      // スライドを付け替え（CSS の nth-child で位置が決まる）
      if (dir > 0) track.appendChild(s[0]); else track.prepend(s[2]);
      index = next;
      setTrack(0, 0, false);
      renderViewer();
    });
  }

  // ---- ジェスチャー ----
  let ptr = null; // { id, x0, y0, t0, dx, dy, mode }
  viewer.addEventListener('pointerdown', (e) => {
    if (e.target.closest('button, #info') || animating || ptr) return;
    ptr = { id: e.pointerId, x0: e.clientX, y0: e.clientY, t0: performance.now(), dx: 0, dy: 0, mode: null };
    try { viewer.setPointerCapture(e.pointerId); } catch {}
  });

  viewer.addEventListener('pointermove', (e) => {
    if (!ptr || e.pointerId !== ptr.id) return;
    ptr.dx = e.clientX - ptr.x0;
    ptr.dy = e.clientY - ptr.y0;
    if (!ptr.mode && Math.hypot(ptr.dx, ptr.dy) > 8) {
      ptr.mode = Math.abs(ptr.dx) > Math.abs(ptr.dy) ? 'x' : (ptr.dy > 0 ? 'y' : 'none');
    }
    if (ptr.mode === 'x') {
      let dx = ptr.dx;
      const atEdge = (dx > 0 && index === 0) || (dx < 0 && index === ids.length - 1);
      if (atEdge) dx *= 0.3; // 端では抵抗
      setTrack(dx, 0, false);
    } else if (ptr.mode === 'y') {
      setTrack(ptr.dx * 0.5, Math.max(0, ptr.dy), false);
    }
  });

  function endPointer(e) {
    if (!ptr || e.pointerId !== ptr.id) return;
    const p = ptr; ptr = null;
    const dt = performance.now() - p.t0;
    const w = viewer.clientWidth;
    if (p.mode === 'x') {
      const v = p.dx / dt; // px/ms
      if (p.dx < -w * 0.2 || v < -0.4) go(1);
      else if (p.dx > w * 0.2 || v > 0.4) go(-1);
      else animate(0, 0, 'px');
    } else if (p.mode === 'y') {
      if (p.dy > 120 || p.dy / dt > 0.5) closeViewer();
      else animate(0, 0, 'px');
    } else if (!p.mode && e.type === 'pointerup' && dt < 300) {
      viewer.classList.toggle('hide-ui'); // タップで UI 表示切替
    } else {
      animate(0, 0, 'px');
    }
  }
  viewer.addEventListener('pointerup', endPointer);
  viewer.addEventListener('pointercancel', endPointer);

  $('#closeBtn').addEventListener('click', closeViewer);

  $('#vdelBtn').addEventListener('click', async () => {
    if (!confirm('この写真を削除しますか？\n（iPadの写真アプリには影響しません）')) return;
    await removeIds([ids[index]]);
    if (!ids.length) { closeViewer(); return; }
    index = Math.min(index, ids.length - 1);
    renderViewer();
  });

  document.addEventListener('keydown', (e) => {
    if (viewer.hidden || animating) return;
    if (e.key === 'ArrowRight') go(1);
    else if (e.key === 'ArrowLeft') go(-1);
    else if (e.key === 'Escape') closeViewer();
  });

  /* ================= 起動 ================= */
  // 旧バージョンで保存した写真に撮影日時を補完する
  async function backfillDates(list) {
    for (const m of list) {
      const blob = await getBlob('photos', m.id).catch(() => null);
      m.date = (blob && (await exifDate(blob))) || (blob && blob.lastModified) || m.added;
      await putMeta(m).catch(() => {});
      const it = items.find((x) => x.id === m.id);
      if (it) it.date = m.date;
    }
    sortItems();
    render();
  }

  async function init() {
    try {
      const meta = await getAllMeta();
      const missing = [];
      for (const m of meta) {
        metaById.set(m.id, m);
        sigs.add(m.sig);
        if (!m.date) missing.push(m);
        items.push({ id: m.id, date: m.date || m.added });
      }
      sortItems();
      render();
      if (missing.length) backfillDates(missing);
    } catch (err) {
      console.error(err);
      empty.querySelector('h2').textContent = 'ストレージを開けませんでした';
      updateUI();
    }
  }
  init();

  if ('serviceWorker' in navigator && location.protocol !== 'file:') {
    navigator.serviceWorker.register('sw.js').catch(() => {});
  }
})();
