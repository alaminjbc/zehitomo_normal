# 02 — Form action log (unordered match)

Sheet values: `["戸建タイプ", "可能な限り早く", "家庭用", "駐車場あり（無料）", "1台", "いない", "001-0010"]`

```json
[
  {
    "type": "click",
    "value": "戸建タイプ",
    "kind": "home-entry-button",
    "heading": "いつ頃実施したいですか？"
  },
  {
    "type": "click",
    "value": "可能な限り早く",
    "kind": "wizard-radio-label",
    "heading": "いつ頃実施したいですか？"
  },
  {
    "type": "next",
    "heading": "掃除するエアコンの種類は何ですか？"
  },
  {
    "type": "click",
    "value": "家庭用",
    "kind": "wizard-radio-label",
    "heading": "掃除するエアコンの種類は何ですか？"
  },
  {
    "type": "next",
    "heading": "駐車スペースはございますか？"
  },
  {
    "type": "click",
    "value": "駐車場あり（無料）",
    "kind": "wizard-radio-label",
    "heading": "駐車スペースはございますか？"
  },
  {
    "type": "next",
    "heading": "エアコンは何台クリーニングしますか？"
  },
  {
    "type": "click",
    "value": "1台",
    "kind": "wizard-radio-label",
    "heading": "エアコンは何台クリーニングしますか？"
  },
  {
    "type": "next",
    "heading": "ペットはいますか？"
  },
  {
    "type": "click",
    "value": "いない",
    "kind": "wizard-radio-label",
    "heading": "ペットはいますか？"
  }
]
```

### Before form
# (service page)

- **URL:** `https://www.zehitomo.com/home/cleaning/electronics-cleaning/air-conditioner-cleaner`
- **Title:** エアコンクリーニング業者（高評価）を探す (2026年12月更新) | ゼヒトモ

## Page flags

- `hasModal`: False
- `hasPageEntry`: True
- `hasAddress`: False
- `hasCaptchaText`: False
- `hasLoginGate`: False
- `hasNewRequest`: False
- `hasPrevRequest`: False
- `hasProMiru`: False
- `hasApplyList`: False
- `hasDuplicateRequest`: False

## Body preview

```
依頼一覧
アカウント設定
通知設定
ご利用ガイド
サービス一覧
+9
エアコンクリーニング業者
のプロが2,977人います

どちらでエアコンクリーニングをご希望ですか？

戸建タイプ
集合住宅
（マンション・アパート）
その他
ゼヒトモ住宅クリーニング家電エアコンクリーニング業者
エアコンクリーニング業者ならゼヒトモ
目次
エアコンクリーニング業者の基本
エアコンクリーニング業者の費用と工期
プロの探し方・依頼の流れ
エアコンクリーニング業者の事例
エアコンクリーニング業者のプロ一覧
口コミ一覧
よくある質問・Q&A
最新記事
エアコンクリーニングの基本

エアコンクリーニングとは、プロの業者がエアコンフィルターや自分では掃除できないパーツまで分解して、エアコン内部を徹底的に洗浄してくれるサービスのこと。電気代の節約・悪臭の改善・送風機能の修理など、目的や症状に合わせてクリーニングをしてもらえます。壁や床はしっかり養生してもらえるので、汚れがつく心配はありません。クリーニングだけでなく、汚れがつきにくくなるコーティング作業や、防虫対策に対応しているプロもいます。

 ゼヒトモのプロに依頼のコツを聞きました
渡辺 朋之
さん
埼玉県狭山市

株式会社ひなるい 代表

当初は大工業や運送業に従事していたが、怪我を機にクリーニング業へ転向する。空室清掃や店舗・ビルなどの清掃に携わった後、民間のハウスクリーニングサービスを開始。2005年に独立し、現在に至る。清掃業では約20年の実務経験があり、お客様を第一としたサービス提供に努めている。

Q

エアコンクリーニングは自分でもできますか？

Q

業者の選び方にコツはありますか？

Q

エアコンクリーニングはどのくらいの頻度が適していますか？

Q

賃貸の場合、依頼するときの注意点はありますか？
エアコンクリーニングの費用と
```

## Elements (sample)

| visible | tag | data-test-id | text | playwright hints |
|---|---|---|---|---|
| True | `header` | `header` | 依頼一覧 アカウント設定 通知設定 ご利用ガイド サービス一覧 +9 | `[data-test-id="header"], header:has-text("依頼一覧 アカウント設定 通知設定 ご利用ガイド サービス一")` |
| True | `a` | `header-link-home` |  | `[data-test-id="header-link-home"]` |
| True | `div` | `auth-desktop` | 事業者はこちらログアウト | `[data-test-id="auth-desktop"], div:has-text("事業者はこちらログアウト")` |
| False | `button` | `header-menu-toggle` |  | `[data-test-id="header-menu-toggle"]` |
| True | `section` | `jumbotron` | エアコンクリーニング業者 のプロが2,977人います どちらでエアコンクリーニングをご希望ですか？  | `[data-test-id="jumbotron"]` |
| True | `ol` | `breadcrumbs` | ゼヒトモ住宅クリーニング家電エアコンクリーニング業者 | `[data-test-id="breadcrumbs"], ol:has-text("ゼヒトモ住宅クリーニング家電エアコンクリーニング業者")` |
| True | `div` | `find-pro-section` | プロの探し方・依頼の流れ どのようにプロに依頼すればいいですか？ STEP1 依頼内容を入力する ゼ | `[data-test-id="find-pro-section"]` |
| True | `div` | `vertical-service-flow-section` | 6コマで理解する依頼の流れ 1. 動作確認 まずはエアコンを見て、風量やお掃除機能、リモコンの動作な | `[data-test-id="vertical-service-flow-section"]` |
| True | `div` | `list-case-studies` | エアデンキ エアコンクリーニング 壁掛けエアコンの分解洗浄でカビ・ニオイをすっきり 壁掛けエアコンの | `[data-test-id="list-case-studies"]` |
| True | `div` | `case-study-card` | エアデンキ エアコ
