# Gallery

iPad 向けの超軽量な写真ギャラリー Web アプリです。
HTML / CSS / JavaScript のみ（フレームワーク・ビルド不要）。

## 機能

- 「追加」から iPad の写真を選択して読み込み（複数選択可・重複はスキップ）
- サムネイルのグリッド表示（遅延読み込み、画面外は自動でメモリ解放）
- タップで全画面表示
  - 左右スワイプで前後の写真へ
  - 下スワイプ／✕で閉じる
  - タップで操作ボタンの表示切替
  - 🗑 で削除
- 「選択」モードでまとめて削除
- ダークテーマ、ホーム画面に追加できる PWA（オフライン動作）

## プライバシー

写真は **端末内の IndexedDB にのみ保存** されます。サーバーへのアップロードや
外部への通信は一切行いません（Service Worker がキャッシュするのはアプリ本体のファイルだけです）。
アプリ内で削除しても iPad の「写真」アプリには影響しません。

> 注意: Safari の「履歴とWebサイトデータを消去」を行うと保存した写真も消えます。
> 読み込み時に `navigator.storage.persist()` で永続化を要求しています。

## GitHub Pages で公開

1. このリポジトリを GitHub に push
2. **Settings → Pages → Build and deployment** で
   Source を「Deploy from a branch」、Branch を公開したいブランチ・`/ (root)` に設定
3. 数分後に `https://<ユーザー名>.github.io/<リポジトリ名>/` で公開されます

すべて相対パスなので、サブパス（`/gallery/` など）でもそのまま動作します。

## iPad のホーム画面に追加

Safari で公開 URL を開き、共有ボタン →「ホーム画面に追加」。

## ファイル構成

```
index.html             画面
style.css              スタイル（ダークテーマ）
app.js                 アプリ本体（IndexedDB・グリッド・ビューア）
sw.js                  Service Worker（アプリ本体のオフラインキャッシュ）
manifest.webmanifest   PWA マニフェスト
icons/                 アイコン
.nojekyll              GitHub Pages で Jekyll 処理を無効化
```

## 更新時の注意

ファイルを変更して公開し直すときは、`sw.js` の `CACHE` の値
（例: `gallery-v1` → `gallery-v2`）を上げると古いキャッシュが確実に入れ替わります。

## ローカルで試す

```sh
python3 -m http.server 8000
# http://localhost:8000/ を開く
```
