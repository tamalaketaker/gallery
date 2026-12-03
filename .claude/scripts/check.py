#!/usr/bin/env python3
"""iPad Pro 13インチ（M4）/ iPhone 15 Pro の画面サイズ（WebKit）で動作確認する。

使い方（リポジトリのルートで）:
    python3 .claude/skills/webapp-testing/scripts/with_server.py \
        --server "python3 -m http.server 8000 --bind 127.0.0.1" --port 8000 \
        -- python3 .claude/scripts/check.py

スクリーンショットは引数で出力先を指定（既定: /tmp/gallery-check）。
確認内容: 写真の追加 → 一覧（はみ出し無し）→ タップで全画面 → 左右スワイプ →
情報パネル → メモ → 閉じる → タグ追加 → 再読み込み後のメモ →
英語に切替（タグ名以外に日本語が残っていないか）→ 再読み込みで設定が残るか → 日本語に戻す。コンソールエラーがあれば失敗。
"""
import io, os, sys, tempfile
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw

URL = os.environ.get('GALLERY_URL', 'http://127.0.0.1:8000/')
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/gallery-check'
# iPad Pro 13インチ（M4）は Playwright に定義が無いので自前で定義する。
# 画面 2064×2752 px ÷ 2 = 1032×1376（CSS px）。ホーム画面に追加した PWA の全画面サイズ。
IPAD_UA = ('Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X) AppleWebKit/605.1.15 '
           '(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1')
IPAD_13 = {'user_agent': IPAD_UA, 'device_scale_factor': 2, 'is_mobile': True, 'has_touch': True}
CUSTOM = {
    'iPad Pro 13 (M4) landscape': {**IPAD_13, 'viewport': {'width': 1376, 'height': 1032}},
    'iPad Pro 13 (M4)': {**IPAD_13, 'viewport': {'width': 1032, 'height': 1376}},
}
DEVICES = ['iPad Pro 13 (M4) landscape', 'iPad Pro 13 (M4)', 'iPhone 15 Pro', 'iPhone 15 Pro landscape', 'iPhone SE']
os.makedirs(OUT, exist_ok=True)


def sample_images(n=6):
    files = []
    colors = [(200, 60, 50), (40, 120, 200), (230, 190, 40), (60, 160, 90), (150, 80, 180), (240, 240, 230)]
    for i in range(n):
        w, h = (1600, 1200) if i % 2 == 0 else (1000, 1500)
        im = Image.new('RGB', (w, h), colors[i % len(colors)])
        d = ImageDraw.Draw(im)
        d.rectangle([w // 4, h // 4, w * 3 // 4, h * 3 // 4], outline=(0, 0, 0), width=20)
        buf = io.BytesIO(); im.save(buf, 'JPEG', quality=80)
        files.append({'name': f'test{i + 1}.jpg', 'mimeType': 'image/jpeg', 'buffer': buf.getvalue()})
    return files


# WebKit には CDP が無いので、スワイプの Touch Events は JS で合成して送る
SWIPE_JS = """([x0, y0, x1, y1]) => {
  const el = document.elementFromPoint(x0, y0);
  // WebKit では new Touch() が使えないため、座標を持たせた Event で代用する
  const fire = (type, x, y) => {
    const t = { identifier: 1, target: el, clientX: x, clientY: y, pageX: x, pageY: y };
    const ev = new Event(type, { bubbles: true, cancelable: true });
    const list = type === 'touchend' ? [] : [t];
    Object.defineProperty(ev, 'touches', { value: list });
    Object.defineProperty(ev, 'targetTouches', { value: list });
    Object.defineProperty(ev, 'changedTouches', { value: [t] });
    el.dispatchEvent(ev);
  };
  return new Promise((res) => {
    fire('touchstart', x0, y0);
    let i = 0; const steps = 8;
    const tick = () => {
      i++; const x = x0 + (x1 - x0) * i / steps, y = y0 + (y1 - y0) * i / steps;
      fire(i < steps ? 'touchmove' : 'touchend', x, y);
      if (i < steps) setTimeout(tick, 16); else res();
    };
    setTimeout(tick, 16);
  });
}"""


# 見えている文字のうち、タグ名・メモ以外に日本語が残っていないか（タグは翻訳しない）
JA_LEFT_JS = """() => {
  const ja = /[\\u3040-\\u30ff\\u4e00-\\u9fff]/;
  const out = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    const el = n.parentElement;
    if (!ja.test(n.textContent) || !el || !el.offsetParent && getComputedStyle(el).position !== 'fixed') continue;
    if (el.closest('.tag, .vtag.on, .tagopt, #memo, .nomatch, #langBtn')) continue;
    out.push(n.textContent.trim().slice(0, 30));
  }
  return out;
}"""


def check(p, name, files):
    problems = []
    dev = CUSTOM.get(name) or {k: v for k, v in p.devices[name].items() if k != 'default_browser_type'}
    # 通常のコンテキストはプライベートブラウズ扱いで、IndexedDB に Blob を保存できない。
    # 実際の Safari と同じ条件にするため、保存領域のあるコンテキストで開く。
    # 端末の言語は日本語（ユーザーの iPad と同じ）。それでも初期表示は英語になることを確認する
    ctx = p.webkit.launch_persistent_context(tempfile.mkdtemp(), **dev, locale='ja-JP', service_workers='block')
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    errors = []
    page.on('console', lambda m: m.type == 'error' and errors.append(m.text))
    page.on('pageerror', lambda e: errors.append(str(e)))
    slug = name.replace(' ', '_').replace('(', '').replace(')', '')

    page.goto(URL); page.wait_for_load_state('networkidle')
    # 初期設定は英語（端末が日本語でも）。以降の確認は日本語に切り替えて行う
    if page.evaluate('document.documentElement.lang') != 'en': problems.append('初期表示が英語になっていない')
    page.screenshot(path=f'{OUT}/{slug}-0-empty-en.png')
    page.click('#langBtn'); page.wait_for_timeout(200)
    page.screenshot(path=f'{OUT}/{slug}-0-empty.png')
    page.set_input_files('#fileInput', files)
    page.wait_for_function(f"document.querySelectorAll('.cell').length >= {len(files)}", timeout=30000)
    page.wait_for_timeout(800)

    def overflow(step):
        sw, iw = page.evaluate('[document.documentElement.scrollWidth, innerWidth]')
        if sw > iw: problems.append(f'{step}: 横にはみ出し scrollWidth={sw} innerWidth={iw}')
        # ヘッダーのタイトルとボタンが重なっていないか
        ov = page.evaluate("""() => {
          const b = document.querySelector('.brand'), a = document.querySelector('.actions');
          if (!b || !a || !b.offsetParent) return 0;
          const vis = [...b.querySelectorAll('h1, #count')].filter(e => e.offsetParent);
          const right = Math.max(0, ...vis.map(e => e.getBoundingClientRect().right));
          return Math.round(right - a.getBoundingClientRect().left);
        }""")
        if ov > 0: problems.append(f'{step}: ヘッダーのタイトルとボタンが {ov}px 重なっている')
    overflow('一覧')
    wrapped = page.evaluate("""[...document.querySelectorAll('#bar .btn:not([hidden])')]
        .filter(b => b.offsetParent && b.getBoundingClientRect().height > 60).map(b => b.id)""")
    if wrapped: problems.append(f'ヘッダーのボタンが崩れている: {wrapped}')
    page.screenshot(path=f'{OUT}/{slug}-1-grid.png')

    page.locator('.cell').first.tap()
    page.wait_for_selector('#viewer:not([hidden])')
    page.wait_for_timeout(500)
    pos0 = page.text_content('#vpos')
    if page.is_visible('#info'): problems.append('全画面を開いた直後に情報パネルが表示されている')
    page.screenshot(path=f'{OUT}/{slug}-2-viewer.png')

    vw, vh = page.evaluate('[innerWidth, innerHeight]')
    page.evaluate(SWIPE_JS, [vw * 0.8, vh * 0.5, vw * 0.2, vh * 0.5]); page.wait_for_timeout(600)
    pos1 = page.text_content('#vpos')
    if pos1 == pos0: problems.append(f'左スワイプで次の写真へ進まない ({pos0})')
    page.evaluate(SWIPE_JS, [vw * 0.2, vh * 0.5, vw * 0.8, vh * 0.5]); page.wait_for_timeout(600)
    if page.text_content('#vpos') != pos0: problems.append('右スワイプで前の写真へ戻らない')

    page.click('#infoBtn'); page.wait_for_timeout(400)
    if not page.is_visible('#info'): problems.append('情報ボタンで情報パネルが開かない')
    overflow('情報パネル')
    # メモ: 入力 → 自動保存 → 印 → 入力中の矢印キーで写真が変わらない
    memo = 'Lightroom: 露光量 +0.3、彩度 −10'
    page.fill('#memo', memo); page.wait_for_timeout(1000)
    if page.text_content('#memoState') != '保存しました': problems.append('メモが保存されない')
    if 'has-memo' not in (page.get_attribute('#infoBtn', 'class') or ''): problems.append('メモの印が付かない')
    page.press('#memo', 'ArrowRight'); page.wait_for_timeout(300)
    if page.text_content('#vpos') != pos0: problems.append('メモ入力中の矢印キーで写真が切り替わった')
    page.screenshot(path=f'{OUT}/{slug}-3-info.png')
    page.click('#infoBtn'); page.wait_for_timeout(300)

    # タグ: 最初はタグなし → 「新しいタグ」で作ると、この写真に付く
    page.click('#vtagAdd'); page.wait_for_timeout(300)
    if not page.is_visible('#vtagMenu'): problems.append('タグ追加メニューが開かない')
    else:
        if page.locator('#vtagMenu .tagopt').count(): problems.append('初めて使うのにタグが入っている')
        page.once('dialog', lambda d: d.accept('鳥'))
        page.click('#vtagMenu .tagact[data-act="new"]'); page.wait_for_timeout(400)
        if page.locator('#vtags .vtag.on').count() != 1: problems.append('新しいタグが写真に付かない')
        page.screenshot(path=f'{OUT}/{slug}-4-tag.png')

    page.click('#closeBtn'); page.wait_for_timeout(500)
    if page.is_visible('#viewer'): problems.append('閉じるボタンで全画面が閉じない')
    overflow('閉じた後')
    page.screenshot(path=f'{OUT}/{slug}-5-after.png')

    # 再読み込みしてもメモが残っている
    page.reload(); page.wait_for_load_state('networkidle')
    page.wait_for_selector('.cell'); page.wait_for_timeout(500)
    page.locator('.cell').first.tap(); page.wait_for_selector('#viewer:not([hidden])')
    page.click('#infoBtn'); page.wait_for_selector('#memo')
    if page.input_value('#memo') != memo: problems.append('再読み込み後にメモが消えている')
    page.click('#closeBtn'); page.wait_for_timeout(400)

    # 言語切替: 英語にして、タグ名以外に日本語が残っていないか
    page.click('#langBtn'); page.wait_for_timeout(300)
    if page.evaluate('document.documentElement.lang') != 'en': problems.append('英語に切り替わらない')
    overflow('英語の一覧')
    wrapped = page.evaluate(JA_LEFT_JS)
    if wrapped: problems.append(f'英語表示に日本語が残っている: {wrapped}')
    page.screenshot(path=f'{OUT}/{slug}-6-en-grid.png')
    page.locator('.cell').first.tap(); page.wait_for_selector('#viewer:not([hidden])')
    page.click('#infoBtn'); page.wait_for_selector('#memo'); page.wait_for_timeout(300)
    left = page.evaluate(JA_LEFT_JS)
    if left: problems.append(f'英語の全画面に日本語が残っている: {left}')
    overflow('英語の全画面')
    page.screenshot(path=f'{OUT}/{slug}-7-en-viewer.png')
    page.click('#closeBtn'); page.wait_for_timeout(300)
    page.reload(); page.wait_for_load_state('networkidle'); page.wait_for_selector('.cell')
    if page.evaluate('document.documentElement.lang') != 'en': problems.append('再読み込みで言語設定が戻った')
    overflow('英語で再読み込み')
    page.click('#langBtn'); page.wait_for_timeout(300)
    if page.text_content('#sortBtn').strip() not in ('古い順', '新しい順'): problems.append('日本語に戻らない')

    problems += [f'コンソールエラー: {e}' for e in errors]
    ctx.close()
    return problems


def main():
    files = sample_images()
    failed = False
    with sync_playwright() as p:
        for name in DEVICES:
            probs = check(p, name, files)
            print(('NG ' if probs else 'OK ') + name)
            for x in probs: print('   - ' + x)
            failed |= bool(probs)
    print(f'スクリーンショット: {OUT}')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
