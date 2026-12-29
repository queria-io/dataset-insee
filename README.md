# フランスの小地域境界と市町村・県の統計

|表|単位と時点|
|---|---|
|geography.areas|2025年1月1日のIRISまたは非分割市町村。海外地域を含む49,386区画|
|census.indicators_by_municipality|2023年の人口・年齢・世帯・住宅・所得。本土と海外県（マヨットを除く）34,858市町村|
|local.indicators|23指標の対象年、単位、名称、配布URL。地域の種類・指標・年の組で59行|
|local.observations|市町村34,875件と県101件の公表値と公表状況。欠損等を含め1,918,529行|

## 手元で作る

Python 3.13、uv、Git、libarchive が必要です。リポジトリ直下で `scripts/build.sh` を実行すると、配布ファイルを取得して `target/insee.duckdb` に全国の表を作ります。`scripts/build.sh idf` は同じファイルをイル＝ド＝フランスの表に置き換えます。取得したファイルは data/ に置きます。統計地図のデータは毎回取得します。DuckDB 2.0.1 の spatial 拡張を使います。

## 使い方

上記のファイルを開き、非分割市町村の統計と境界を取ります。面積は陸地に限らず境界が囲む面積です。面積や距離を使うときは座標順を経度、緯度に設定してください。

```sql
SELECT a.area_code, a.area_name, a.area_m2, a.geometry,
       c.population, c.population_under_15, c.population_15_64, c.population_65_over,
       c.households, c.dwellings, c.median_income_eur, c.income_status
FROM insee.geography.areas a
LEFT JOIN insee.census.indicators_by_municipality c
  ON a.area_type = 'Z' AND a.municipality_code = c.municipality_code
WHERE a.area_code = '010010000';
```

パリ市の人口と区画数を取ります。市町村の統計は分割された各IRISの値には使えません。市ごとに区画を数えてから結合します。

```sql
WITH areas AS (
    SELECT municipality_code, count(*) AS area_count
    FROM insee.geography.areas GROUP BY municipality_code
)
SELECT municipality_name, area_count, population, households
FROM insee.census.indicators_by_municipality JOIN areas USING (municipality_code)
WHERE municipality_code = '75056';
```

パリ市の従業地別の仕事の数を3時点で比較します。市内に住む就業者とは範囲が異なります。

```sql
SELECT o.area_name, i.indicator_name, i.unit,
       max(o.value) FILTER (o.year = 2012) AS jobs_2012,
       max(o.value) FILTER (o.year = 2017) AS jobs_2017,
       max(o.value) FILTER (o.year = 2023) AS jobs_2023
FROM insee.local.observations o
JOIN insee.local.indicators i USING (area_level, indicator_code, year)
WHERE o.area_level = 'municipality' AND o.area_code = '75056'
  AND o.indicator_code = 'emploi_lt'
GROUP BY o.area_name, i.indicator_name, i.unit;
```

パリ県の2025年の年平均失業率と出典を取得します。

```sql
SELECT o.area_name, i.indicator_name, o.year, o.value, i.unit, o.status, i.source_url
FROM insee.local.observations o
JOIN insee.local.indicators i USING (area_level, indicator_code, year)
WHERE o.area_level = 'department' AND o.area_code = '75'
  AND o.indicator_code = 'tx_ch_ensemble' AND o.year = 2025;
```

## 指標と対象地域

- local の2表は、2026年の市町村と県の区画にそろえた地域統計です。マヨットを含め、非公表でも行を残します。市町村コードを文字列で扱い、地域の種類・指標・年を指定して使います。
- 市町村では2012・2017・2023年の国勢調査から年齢、雇用、労働力率、非在学者の学歴、世帯・家族、住宅、空き家率、通勤手段を収録します。80歳以上は65歳以上に含まれます。単身世帯・家族は補完集計、一般世帯は主集計のため、別集計どうしの引き算に注意してください。出生・死亡は2023〜2025年の人口動態統計です。
- 2023年の Filosofi 2 は、市町村の生活水準の中央値、県の第1・第9十分位点と貧困率です。県の失業率は2025年の年平均です。分位点や割合は合計できません。
- status が published の行には0を含む公表値があります。missing（欠損、原記号 -9999）、suppressed（秘匿、-99999）、zero_denominator（分母が0、-999999）は値が NULL です。

## 数値の読み方と出典

- Source : Insee, [Populations de référence 2023](https://www.insee.fr/fr/statistiques/8680726)（2025-12-18）、[Statistiques locales](https://statistiques-locales.insee.fr/)（RP 2012・2017・2023、Filosofi 2、État civil、taux de chômage localisés、2026-12-29 取得）。[利用条件](https://www.insee.fr/fr/information/2008466)に従います。人口は2025年区画、地域統計は2026年区画です。対象市町村のコード集合が一致することを確認しました。同じコードの境界変更にはご注意ください。
- 人数、世帯数、住宅数は市町村ごとに公表された整数です。標本推計を整数に丸めたため全国の公表値とは差があります。15〜64歳は age15t64 の公表値です。年齢3区分の合計と人口は丸めにより一致しない場合があります。世帯数には主集計を使います。
- 所得は2023年の市町村の消費単位当たり年間可処分所得の中央値（ユーロ）です。合計できません。秘匿は suppressed、欠損は missing とし、どちらも数値は NULL です。公表されたゼロは残します。
- © IGN – Insee, [Contours… IRIS®](https://data.geopf.fr/telechargement/resource/CONTOURS-IRIS) 3.0（2025年区画、2026-06-01更新）、2.1（2022年区画、2023-09-19更新）。2022年ファイルとのコードの一致は境界の一致を意味しません。2022年ファイルはサンピエール島・ミクロン島、サンバルテルミ、サンマルタンを含みません。
- Etalab, [Découpage administratif](https://www.data.gouv.fr/datasets/decoupage-administratif-1) 5.3.0（2026-12-29取得）。人口、市区と地域圏の対応に使います。
- データは Licence Ouverte 2.0 です。再利用時は出典と更新日を明記してください。コードの利用条件は [LICENSE.md](LICENSE.md) にあります。

## 取得した原本から再現する

依存関係と shared/、spatial 拡張を準備済みの場合は、data/ に保存した原本を使って `scripts/build.sh offline` で全国の表を作れます。原本は境界・行政区画の4ファイル、市町村・県コードの2ファイル、各指標・年の59ファイルです。配布URLと保存名は pipelines/boundaries.py と pipelines/statistics.py の定義から取得します。検証には `uv run python scripts/check.py` を使います。引数に前回の DuckDB のコピーを渡すと全行を比較します。

## ローカルの FDL v2 に書き出す

検証済みの data/ を使います。dataset-shared の sync.yml と同じ FDL v2 バイナリの絶対パスを FDL_V2 に、空のローカルディレクトリを FDL_V2_STORE に指定して `scripts/build.sh package` を実行します。通常の DuckDB ビルドと同様に全国のデータが必要です。

## GitHub Actions での公開

2026-12-29 取得の原本65ファイルを GitHub Releases のタグ `inputs-2026-12-29` に `insee-inputs-23.tar` として置きます。出典と利用条件は上記の通りです。原本を更新する場合はタグ、ファイル名、scripts/restore.sh の SHA-256、出典の日付を一緒に変更します。

共通ワークフローが FDL v2 を提供しない場合は scripts/fdl.sh で取得して SHA-256 を照合します。Queria でこのリポジトリから insee への書き込みを許可します。main への push または main での Apply の手動実行により、原本を照合してから共通ワークフローで公開します。認証には GitHub Actions の OIDC を使います。手元では `scripts/restore.sh /path/to/insee-inputs-23.tar` と `scripts/build.sh offline` で同じ原本から表を作れます。
