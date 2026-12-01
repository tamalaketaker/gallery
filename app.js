/* Gallery — 超軽量 写真ギャラリー
 * 写真は IndexedDB にのみ保存。ネットワークへの送信は一切行わない。
 */
(() => {
  'use strict';

  const THUMB_SIZE = 400;      // サムネイルの短辺(px)
  const THUMB_QUALITY = 0.8;

  const $ = (s) => document.querySelector(s);
  const grid = $('#grid');
  const empty = $('#empty');
  const countEl = $('#count');
  const fileInput = $('#fileInput');
  const selectBtn = $('#selectBtn');
  const deleteSelBtn = $('#deleteSelBtn');
  const progress = $('#progress');
  const progressBar = $('#progressBar');
  const progressText = $('#progressText');
  const viewer = $('#viewer');
  const track = $('#track');
  const vpos = $('#vpos');

  /* ================= IndexedDB ================= */
  // meta:   { id, sig, added }  … 一覧表示用の軽いデータ
  // thumbs: { id, blob }        … サムネイル
  // photos: { id, blob, name }  … 元画像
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
  async function getBlob(store, id) {
    const d = await db();
    const rec = await reqP(d.transaction(store).objectStore(store).get(id));
    return rec && rec.blob;
  }
  async function addPhoto(file, thumb, sig) {
    const d = await db();
    const t = d.transaction(['meta', 'thumbs', 'photos'], 'readwrite');
    const id = await reqP(t.objectStore('meta').add({ sig, added: Date.now() }));
    t.objectStore('thumbs').put({ id, blob: thumb });
    t.objectStore('photos').put({ id, blob: file, name: file.name });
    await txDone(t);
    return id;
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

  /* ================= 状態 ================= */
  let ids = [];               // 表示順(新しい順)
  const sigs = new Set();     // 重複取り込み防止
  const cells = new Map();    // id -> cell element
  const thumbUrls = new Map();// id -> objectURL
  let selecting = false;
  const selected = new Set();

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

  function updateUI() {
    const n = ids.length;
    countEl.textContent = n ? `${n}枚` : '';
    empty.hidden = n > 0;
    selectBtn.hidden = n === 0;
    if (n === 0 && selecting) toggleSelect(false);
    deleteSelBtn.disabled = selected.size === 0;
    deleteSelBtn.textContent = selected.size ? `削除 (${selected.size})` : '削除';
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
    const meta = await getAllMeta();
    sigs.clear();
    for (const m of meta) sigs.add(m.sig);
    const del = new Set(list);
    ids = ids.filter((id) => !del.has(id));
    for (const id of list) { removeCell(id); selected.delete(id); }
    updateUI();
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

  fileInput.addEventListener('change', async () => {
    const files = [...fileInput.files].filter((f) => f.type.startsWith('image/') || /\.(jpe?g|png|gif|webp|heic|heif|avif)$/i.test(f.name));
    fileInput.value = '';
    if (!files.length) return;

    let done = 0, added = 0, skipped = 0, failed = 0;
    progress.hidden = false;
    const tick = () => {
      progressBar.style.width = `${(done / files.length) * 100}%`;
      progressText.textContent = `読み込み中… ${done} / ${files.length}`;
    };
    tick();

    for (const file of files) {
      const sig = `${file.name}|${file.size}|${file.lastModified}`;
      if (sigs.has(sig)) { skipped++; done++; tick(); continue; }
      try {
        const thumb = await makeThumb(file);
        const id = await addPhoto(file, thumb, sig);
        sigs.add(sig);
        ids.unshift(id);
        grid.prepend(makeCell(id));
        added++;
        updateUI();
      } catch (err) {
        console.warn('import failed', file.name, err);
        failed++;
      }
      done++; tick();
    }

    let msg = `${added}枚 追加しました`;
    if (skipped) msg += `（重複 ${skipped}枚をスキップ）`;
    if (failed) msg += `／${failed}枚 読み込めませんでした`;
    progressText.textContent = msg;
    setTimeout(() => { progress.hidden = true; }, 2500);

    // ストレージが自動削除されにくくなるよう永続化を要求
    if (added && navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {});
  });

  /* ================= ビューア ================= */
  let index = 0;
  const fullUrls = new Map(); // id -> objectURL (前後3枚分のみ保持)
  const slides = () => track.children; // [prev, cur, next]

  async function fillSlide(slide, i) {
    const img = slide.firstElementChild;
    const id = ids[i];
    img.dataset.id = id ?? '';
    if (id === undefined) { img.removeAttribute('src'); return; }
    let url = fullUrls.get(id);
    if (!url) {
      // まずサムネイルを仮表示
      const t = thumbUrls.get(id);
      if (t) img.src = t; else img.removeAttribute('src');
      const blob = await getBlob('photos', id).catch(() => null);
      if (!blob || img.dataset.id !== String(id)) return;
      url = fullUrls.get(id) || URL.createObjectURL(blob);
      fullUrls.set(id, url);
    }
    if (img.dataset.id === String(id)) img.src = url;
  }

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
    vpos.textContent = `${index + 1} / ${ids.length}`;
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
    // 見ていた写真が見えるようにスクロール
    cells.get(ids[index])?.scrollIntoView({ block: 'nearest' });
  }

  function setTrack(x, y, anim, unitX = 'px') {
    track.classList.toggle('anim', anim);
    track.style.transform = `translate3d(${x}${unitX}, ${y}px, 0)`;
    const fade = Math.min(1, Math.abs(y) / 400);
    viewer.style.backgroundColor = `rgba(0,0,0,${1 - fade})`;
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
    setTimeout(end, 350); // transitionend が来ない場合の保険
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
    if (e.target.closest('button') || animating || ptr) return;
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
      setTrack(0, Math.max(0, ptr.dy), false);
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
  async function init() {
    try {
      const meta = await getAllMeta();
      meta.sort((a, b) => b.id - a.id);
      ids = meta.map((m) => m.id);
      for (const m of meta) sigs.add(m.sig);
      const frag = document.createDocumentFragment();
      for (const id of ids) frag.appendChild(makeCell(id));
      grid.appendChild(frag);
    } catch (err) {
      console.error(err);
      empty.querySelector('.big').textContent = 'ストレージを開けませんでした';
    }
    updateUI();
  }
  init();

  if ('serviceWorker' in navigator && location.protocol !== 'file:') {
    navigator.serviceWorker.register('sw.js').catch(() => {});
  }
})();
