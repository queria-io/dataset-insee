# フランスの地域統計と小地域境界

[Insee の公式 API](https://www.insee.fr/fr/information/8184146) から Melodi の統計表と BDM の年平均失業率を取得します。配布時点の対象年は `local.indicators` で確認できます。

|表|内容|
|---|---|
|catalog.datasets|Melodi の全統計表。対象期間、地域区分、更新日時、配布先、取得対象かどうか|
|local.indicators|市町村・県の23指標。年、単位、原典の統計表 ID と取得先|
|local.observations|地域・指標・年ごとの値、公表状況と観測記号|
|census.indicators_by_municipality|2023年の人口・年齢・世帯・住宅・所得。本土と海外県（マヨットを除く）34,858市町村|
|census.indicators_by_area|2023年の IRIS・非分割市町村 49,219件。人口、年齢3区分、世帯、住宅|
|geography.areas|2025年区画の境界、面積、市町村との対応。海外地域を含む49,386件|

## 手元で作る

Python 3.13、uv、Git、libarchive、curl と DuckDB の spatial 拡張を使います。リポジトリ直下で `scripts/build.sh` を実行すると、共有スクリプト、境界と行政区画を準備し、公式目録と統計表を取得して `target/insee.duckdb` を作ります。以降は同じコマンドで更新できます。`scripts/build.sh offline` は依存関係と保存済み原本が必要です。`scripts/build.sh idf` は同じ DuckDB をイル＝ド＝フランスの表に置き換えます。

## 使い方

統計表 ID から対象期間と公式ファイルの URL を取得します。

```sql
SELECT dataset_code, first_period, last_period, csv_url
FROM insee.catalog.datasets
WHERE dataset_code = 'DS_RP_POPULATION_PRINC_IRIS';
```

分割された IRIS の人口と住宅を境界と一緒に取得します。面積は陸地に限らず境界が囲む面積です。面積や距離を使うときは座標順を経度、緯度に設定してください。

```sql
SELECT c.area_code, a.area_name, a.area_m2, a.geometry,
       c.population, c.population_under_15, c.population_15_64,
       c.population_65_over, c.households, c.dwellings
FROM insee.census.indicators_by_area c
JOIN insee.geography.areas a USING (area_code)
WHERE c.year = 2023 AND c.has_boundary AND c.area_code = '010040101';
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

## 取得と更新

- [Melodi](https://portail-api.insee.fr/catalog/api/a890b735-159c-4c91-90b7-35159c7c9126/doc) の [catalog/all](https://api.insee.fr/melodi/catalog/all) で統計表を列挙します。2026-12-29 時点で167件、うち165件に CSV があり、14件が IRIS の統計表です。数値の抽出対象は [tables.yml](tables.yml) の13表です。全件取得には目録の product.accessURL が示すフランス語の CSV と項目辞書の ZIP を使います。個別照会の data API は既定で1万件までです。
- 統計表と配布物の modified、URL、サイズ、保存済み ZIP の SHA-256 を比較します。初回または変更時にはファイルを取得してサイズと ZIP の整合性を確認します。保存先は data/melodi/ です。県の失業率は [BDM の SDMX](https://bdm.insee.fr/series/sdmx/data/TCRED-TRAVAIL-EMPLOI-TCHOMA-SA?startPeriod=2025) を毎回照会します。公式 API の要求間隔は1秒以上です。エラー時には更新を止めます。
- tables.yml の filters は表に共通の次元、measures は指標別の抽出条件、percentages は分子・分母の順です。from_year 以降の配布年を取り込みます。required_years の年が消えたとき、または IRIS の区画年が変わったときは更新を止めます。分類・地域区分の変更や必須年の欠落は検査してから定義を更新してください。過去の配布物を回収して補う機能はありません。
- GitHub Actions の Build は PR で実際の取得・ビルド・単体テスト・SQL・ローカル FDL を検査します。main への push、毎週水曜 04:27 UTC、main からの手動実行では Apply が更新と OIDC による公開を行います。新しいランナーに原本がない場合は全件を取得します。
- 境界と行政区画は対象時点を固定しています。[配布原本](https://github.com/queria-io/dataset-insee/releases/tag/inputs-2026-12-29) から SHA-256 照合後に areas.parquet、areas.7z、communes.json、regions.json だけを展開します。統計の JSON は使いません。手元での復元は `scripts/restore.sh /path/to/insee-inputs-23.tar` です。

## 指標と対象地域

- Source : Insee, RP 2012・2017・2023、Filosofi 2 2023、État civil 2008〜2025、BDM TCRED 2025（2026-12-29 確認）。出典 URL と地理区分の年は local.indicators を参照してください。Melodi の最新の配布情報は catalog.datasets にあります。
- 市町村と県は人口動態統計の辞書の34,875市町村と101県を基準にしています。市町村の人口総数は [Populations de référence 2023](https://www.insee.fr/fr/statistiques/8680726)（2025-12-18、Etalab 収録）。年齢、住宅、就業などは2026年区画の国勢調査です。80歳以上は65歳以上に含まれます。単身世帯・家族は補完集計、一般世帯は主集計です。推計の小数を保持しています。
- 労働力率、高等教育修了者割合、公共交通・自動車の通勤割合、空き家率は公表された分子と分母から百分率を計算します。県別失業率は本土の地域別失業率と海外4県の BIT 基準の年平均です。所得は消費単位当たり年間可処分所得の中央値・十分位点と貧困率です。割合や分位点は合計できません。
- status は published（0を含む）、suppressed（CONF_STATUS=C）、missing（欠損・対象外・他地域に含まれる値）、zero_denominator（分母0）です。非公表値は NULL です。W は他地域を含む公表値です。計算した指標も observation_flag と一緒に確認してください。
- [IRIS 人口](https://www.insee.fr/fr/statistiques/9054332) と [住宅](https://www.insee.fr/fr/statistiques/9061333) は2025年区画、2026-10-15公開。非分割市町村の COM コードには 0000 を付けます。15〜64歳は公表された4階級の合計です。2023年の数値49,219件のうち境界と区分・コードが一致するのは49,209件。残り10件には境界を割り当てず、境界のみの177件にも値を補いません。市町村の所得を分割 IRIS に転記しません。
- © IGN – Insee, [Contours… IRIS®](https://data.geopf.fr/telechargement/resource/CONTOURS-IRIS) 3.0（2025年区画、2026-06-01更新）、2.1（2022年区画、2023-09-19更新）。2022年ファイルとのコードの一致は境界の一致を意味しません。2022年ファイルはサンピエール島・ミクロン島、サンバルテルミ、サンマルタンを含みません。
- Etalab, [Découpage administratif](https://www.data.gouv.fr/datasets/decoupage-administratif-1) 5.3.0（2026-12-29取得）。人口、市区と地域圏の対応に使います。
- データは Licence Ouverte 2.0 です。再利用時は出典と更新日を明記してください。コードの利用条件は [LICENSE.md](LICENSE.md) にあります。

## 検証

`uv run python -m unittest discover -s tests` と `uv run python scripts/check.py` を実行します。後者に前回の DuckDB のコピーを渡すと全行を比較します。FDL v2 の検証は、共通ワークフローと同じ実行ファイルの絶対パスを FDL_V2 に、空のディレクトリを FDL_V2_STORE に指定して `scripts/build.sh package` を実行します。
