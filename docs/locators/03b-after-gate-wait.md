# 03b — After 60s wait (agent wait_one_minute)

- **URL:** `https://www.zehitomo.com/request/6b191f399885b4f77deadbf0`
- **Title:** My requests / エアコンクリーニング - ゼヒトモ

## Page flags

- `hasModal`: False
- `hasPageEntry`: False
- `hasAddress`: False
- `hasCaptchaText`: False
- `hasLoginGate`: False
- `hasNewRequest`: False
- `hasPrevRequest`: False
- `hasProMiru`: False
- `hasApplyList`: True
- `hasDuplicateRequest`: False

## Body preview

```
ご利用ガイド
 アカウント設定
 通知設定
 ご利用ガイド
 プロとして登録
プロのご提案一覧
依頼詳細
最新順
おすすめ順
評価が高い順
事例が多い順
T-Lifeさん
15:28
0
(0件)
有限会社ユニバースさん
15:28
0
(0件)
クリアアップさん
15:28
0
(0件)
ご依頼の流れ
あなたの他のお困りごとも
ゼヒトモで解決しませんか？
500以上のサービスにおいて、10万人以上のプロがあなたのご相談をお待ちしています！

エアコン修理

ダクト清掃

エアコンの交換・取り付け

換気扇クリーニング

カビ除去・対策

断熱工事・断熱リフォーム

水回りクリーニング

洗濯機・乾燥機掃除

住宅リフォーム

冷蔵庫掃除

冷蔵庫修理

水漏れ修理

もっと見る
ゼヒトモ アプリ

プロとのやりとりをもっとスムーズに

アプリなら、プロからの提案を見逃しません

カメラで読み取って
ダウンロード
依頼をキャンセル

プロの詳細を見たり
メッセージをやり取りしてみよう!

サービスを受けたい

プロを探しましょう

希望日時や写真を送信すると、プロにより詳しい相談ができます。
お急ぎの場合はお電話でも相談することが可能です。

次へ
```

## Elements (sample)

| visible | tag | data-test-id | text | playwright hints |
|---|---|---|---|---|
| True | `ul` | `apply-list` | T-Lifeさん 15:28 0 (0件) 有限会社ユニバースさん 15:28 0 (0件) クリア | `[data-test-id="apply-list"]` |
| True | `react-apply-list-item` | `vm.testId` | T-Lifeさん 15:28 0 (0件) | `[data-test-id="vm.testId"], react-apply-list-item:has-text("T-Lifeさん 15:28 0 (0件)")` |
| True | `div` | `star-rating` |  | `[data-test-id="star-rating"]` |
| True | `react-apply-list-item` | `vm.testId` | 有限会社ユニバースさん 15:28 0 (0件) | `[data-test-id="vm.testId"], react-apply-list-item:has-text("有限会社ユニバースさん 15:28 0 (0件)")` |
| True | `react-apply-list-item` | `vm.testId` | クリアアップさん 15:28 0 (0件) | `[data-test-id="vm.testId"], react-apply-list-item:has-text("クリアアップさん 15:28 0 (0件)")` |
| True | `div` | `` | サービスを受けたい プロを探しましょう 希望日時や写真を送信すると、プロにより詳しい相談ができます。 | `` |
| True | `button` | `` | 最新順 | `button:has-text("最新順")` |
| True | `button` | `` | おすすめ順 | `button:has-text("おすすめ順")` |
| True | `button` | `` | 評価が高い順 | `button:has-text("評価が高い順")` |
| True | `button` | `` | 事例が多い順 | `button:has-text("事例が多い順")` |
| True | `button` | `` | エアコン修理 | `button:has-text("エアコン修理")` |
| True | `button` | `` | ダクト清掃 | `button:has-text("ダクト清掃")` |
| True | `button` | `` | エアコンの交換・取り付け | `button:has-text("エアコンの交換・取り付け")` |
| True | `button` | `` | 換気扇クリーニング | `button:has-text("換気扇クリーニング")` |
| True | `button` | `` | カビ除去・対策 | `button:has-text("カビ除去・対策")` |
| True | `button` | `` | 断熱工事・断熱リフォーム | `button:has-text("断熱工事・断熱リフォーム")` |
| True | `button` | `` | 水回りクリーニング | `button:has-text("水回りクリーニング")` |
| True | `button` | `` | 洗濯機・乾燥機掃除 | `button:has-text("洗濯機・乾燥機掃除")` |
| True | `button` | `` | 住宅リフォーム | `button:has-text("住宅リフォーム")` |
| True | `button` | `` | 冷蔵庫掃除 | `button:has-text("冷蔵庫掃除")` |
| True | `button` | `` | 冷蔵庫修理 | `button:has-text("冷蔵庫修理")` |
| True | `button` | `` | 水漏れ修理 | `button:has-text("水漏れ修理")` |
| False | `button` | `` | ソファークリーニング | `button:has-text("ソファークリーニング")` |
| False | `button` | `` | マットレスクリーニング | `button:has-text("マットレスクリーニング")` |
| False | `button` | `` | お風呂・浴室の修理・リフォーム | `button:has-text("お風呂・浴室の修理・リフォーム")` |
| False | `button` | `` | ハウスクリーニング | `button:has-text("ハウスクリーニング")` |
| False | `button` | `` | 民泊清掃 | `button:has-text("民泊清掃")` |
| False | `button` | `` | トイレの修理・リフォーム | `button:has-text("トイレの修理・リフォーム")` |
| False | `button` | `` | 害虫駆除 | `button:has-text("害虫駆除")` |
| False | `button` | `` | 蛇口交換・修理 | `button:has-text("蛇口交換・修理")` |
| False | `button` | `` | キッチンの修理・リフォーム | `button:has-text("キッチンの修理・リフォーム")` |
| False | `button` | `` | 浴室換気扇交換 | `button:has-text("浴室換気扇交換")` |
| False | `button` | `` | スイッチ・コンセントの交換/修理 | `button:has-text("スイッチ・コンセントの交換/修理")` |
| False | `button` | `` | 電気屋・電気工事 | `button:has-text("電気屋・電気工事")` |
| False | `button` | `` | 高所の電球交換 | `button:has-text("高所の電球交換")` |
| False | `button` | `` | 防犯カメラ設置 | `button:has-text("防犯カメラ設置")` |
| False | `button` | `` | 雨樋の修理・工事 | `button:has-text("雨樋の修理・工事")` |
| False | `button` | `` | 窓・サッシクリーニング | `button:has-text("窓・サッシクリーニング")` |
| False | `button` | `` | 窓の修理・交換 | `button:has-text("窓の修理・交換")` |
| False | `button` | `` | 屋根塗装（補修・工事） | `button:has-text("屋根塗装（補修・工事）")` |
| False | `button` | `` | 窓ガラスフィルム施工 | `button:has-text("窓ガラスフィルム施工")` |
| False | `button` | `` | 外壁クリーニング | `button:has-text("外壁クリーニング")` |
| False | `button` | `` | 庭・テラスの修理・工事 | `button:has-text("庭・テラスの修理・工事")` |
| False | `button` | `` | 草刈り・芝刈り | `button:has-text("草刈り・芝刈り")` |
| False | `button` | `` | 空室クリーニング | `button:has-text("空室クリーニング")` |
| True | `button` | `` | もっと見る | `button:has-text("もっと見る")` |
| True | `button` | `` | 依頼をキャンセル | `button:has-text("依頼をキャンセル")` |
| True | `button` | `` |  | `` |
| True | `button` | `` | 次へ | `button:has-text("次へ")` |
| True | `a` | `` |  | `` |
| True | `a` | `` |  | `` |
| True | `a` | `` |  | `` |
| False | `a` | `` |  | `` |
| False | `a` | `` |  | `` |
| False | `a` | `` | プロとして登録 | `a:has-text("プロとして登録")` |
| False | `a` | `` | よくある質問 | `a:has-text("よくある質問")` |
| False | `a` | `` | お問い合わせ | `a:has-text("お問い合わせ")` |
| False | `a` | `` | 会社概要 | `a:has-text("会社概要")` |
| False | `a` | `` | ブログ | `a:has-text("ブログ")` |
| False | `a` | `` | 採用情報 | `a:has-text("採用情報")` |
| False | `a` | `` | 利用規約（一般） | `a:has-text("利用規約（一般）")` |
| False | `a` | `` | 利用規約（事業者） | `a:has-text("利用規約（事業者）")` |
| False | `a` | `` | プライバシーポリシー | `a:has-text("プライバシーポリシー")` |
| False | `a` | `` | 個人情報の取り扱いについて | `a:has-text("個人情報の取り扱いについて")` |
| False | `a` | `` | 特定商取引法に基づく表示 | `a:has-text("特定商取引法に基づく表示")` |
| False | `a` | `` | ガイドライン | `a:has-text("ガイドライン")` |
| False | `a` | `` | 電子公告 | `a:has-text("電子公告")` |
| False | `a` | `` | ビジネス | `a:has-text("ビジネス")` |
| False | `a` | `` | 住宅 | `a:has-text("住宅")` |
| False | `a` | `` | 習い事 | `a:has-text("習い事")` |
| False | `a` | `` | 暮らし | `a:has-text("暮らし")` |
| False | `a` | `` | イベント | `a:has-text("イベント")` |
| True | `div` | `` | サービスを受けたい プロを探しましょう 希望日時や写真を送信すると、プロにより詳しい相談ができます。 | `` |
| True | `div` | `` |  | `` |
| True | `div` | `` | サービスを受けたい プロを探しましょう | `div:has-text("サービスを受けたい プロを探しましょう")` |
| True | `p` | `` | サービスを受けたい | `p:has-text("サービスを受けたい")` |
| True | `p` | `` | プロを探しましょう | `p:has-text("プロを探しましょう")` |
| True | `p` | `` | 希望日時や写真を送信すると、プロにより詳しい相談ができます。 お急ぎの場合はお電話でも相談することが | `` |
| True | `div` | `` | 次へ | `div:has-text("次へ")` |
| True | `div` | `` |  | `` |
| True | `div` | `` |  | `` |
| True | `div` | `` |  | `` |
| True | `html` | `` | ご利用ガイド アカウント設定 通知設定 ご利用ガイド プロとして登録 プロのご提案一覧 依頼詳細 最 | `` |
| True | `p` | `` | プロの詳細を見たり メッセージをやり取りしてみよう! | `p:has-text("プロの詳細を見たり メッセージをやり取りしてみよう!")` |
| False | `h3` | `` | サービスについて | `h3:has-text("サービスについて")` |
| False | `h3` | `` | サポート | `h3:has-text("サポート")` |
| False | `h3` | `` | 運営会社 | `h3:has-text("運営会社")` |
| False | `h3` | `` | カテゴリー別に見る | `h3:has-text("カテゴリー別に見る")` |


### Observe timeline

```json
[
  {
    "elapsed_s": 15,
    "url": "https://www.zehitomo.com/request/6b191f399885b4f77deadbf0",
    "flags": {
      "hasModal": false,
      "hasPageEntry": false,
      "hasAddress": false,
      "hasCaptchaText": false,
      "hasLoginGate": false,
      "hasNewRequest": false,
      "hasPrevRequest": false,
      "hasProMiru": false,
      "hasApplyList": true,
      "hasDuplicateRequest": false
    }
  },
  {
    "elapsed_s": 30,
    "url": "https://www.zehitomo.com/request/6b191f399885b4f77deadbf0",
    "flags": {
      "hasModal": false,
      "hasPageEntry": false,
      "hasAddress": false,
      "hasCaptchaText": false,
      "hasLoginGate": false,
      "hasNewRequest": false,
      "hasPrevRequest": false,
      "hasProMiru": false,
      "hasApplyList": true,
      "hasDuplicateRequest": false
    }
  },
  {
    "elapsed_s": 45,
    "url": "https://www.zehitomo.com/request/6b191f399885b4f77deadbf0",
    "flags": {
      "hasModal": false,
      "hasPageEntry": false,
      "hasAddress": false,
      "hasCaptchaText": false,
      "hasLoginGate": false,
      "hasNewRequest": false,
      "hasPrevRequest": false,
      "hasProMiru": false,
      "hasApplyList": true,
      "hasDuplicateRequest": false
    }
  },
  {
    "elapsed_s": 60,
    "url": "https://www.zehitomo.com/request/6b191f399885b4f77deadbf0",
    "flags": {
      "hasModal": false,
      "hasPageEntry": false,
      "hasAddress": false,
      "hasCaptchaText": false,
      "hasLoginGate": false,
      "hasNewRequest": false,
      "hasPrevRequest": false,
      "hasProMiru": false,
      "hasApplyList": true,
      "hasDuplicateRequest": false
    }
  }
]
```

Screenshot: `docs/locators/screenshots/tasnia1_combination1_20261209T092715Z_after_gate_wait.png`
