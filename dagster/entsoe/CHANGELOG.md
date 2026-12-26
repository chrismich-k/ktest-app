# Changelog

## [0.3.0](https://github.com/chrismich-k/ktest-app/compare/dagster-entsoe-v0.2.0...dagster-entsoe-v0.3.0) (2026-12-26)


### Features

* **dagster:** run all code location images as an unprivileged user ([#71](https://github.com/chrismich-k/ktest-app/issues/71)) ([a20255d](https://github.com/chrismich-k/ktest-app/commit/a20255dd8df67ae5e46bf649223f705c13dd85ae))


### Bug Fixes

* **deps:** bump pyarrow from 26.0.1 to 27.0.0 in /dagster/entsoe ([#126](https://github.com/chrismich-k/ktest-app/issues/126)) ([1b49197](https://github.com/chrismich-k/ktest-app/commit/1b49197d3bf0951bfdf9bf313b0fca3baba72b96))
* **deps:** bump the minor-patch group in /dagster/entsoe with 7 updates ([#121](https://github.com/chrismich-k/ktest-app/issues/121)) ([f1ce020](https://github.com/chrismich-k/ktest-app/commit/f1ce020fee9e96b584d7271697f8bc6c36b57409))
* **deps:** bump the minor-patch group in /dagster/entsoe with 7 updates ([#79](https://github.com/chrismich-k/ktest-app/issues/79)) ([954d222](https://github.com/chrismich-k/ktest-app/commit/954d22261148fc75df26ceba09bba5b290de60ed))

## [0.2.0](https://github.com/chrismich-k/ktest-app/compare/dagster-entsoe-v0.1.1...dagster-entsoe-v0.2.0) (2026-12-11)


### Features

* **dagster:** delete old Iceberg metadata files in entsoe, entsog and gie ([#62](https://github.com/chrismich-k/ktest-app/issues/62)) ([5bab4d8](https://github.com/chrismich-k/ktest-app/commit/5bab4d88d2c13bd8d489d0de3bffcc46a9a7634d))


### Bug Fixes

* **deps:** bump the minor-patch group across 1 directory with 7 updates ([#34](https://github.com/chrismich-k/ktest-app/issues/34)) ([92e27d1](https://github.com/chrismich-k/ktest-app/commit/92e27d10595317402581f0c6d7c50939469bc52d))
* **deps:** update pyiceberg[pyarrow,pyiceberg-core] requirement ([#36](https://github.com/chrismich-k/ktest-app/issues/36)) ([ea39335](https://github.com/chrismich-k/ktest-app/commit/ea3933586d8692aed8ea64ac46a8b9f8000e579e))


### Code Refactoring

* **dagster:** drop per-table snapshot expiry in favour of dataware maintenance ([#8](https://github.com/chrismich-k/ktest-app/issues/8)) ([c81218e](https://github.com/chrismich-k/ktest-app/commit/c81218efd3b9de96be5b5de2a3d27ccf56ee4850))

## [0.1.1](https://github.com/chrismich-k/ktest-app/compare/dagster-entsoe-v0.1.0...dagster-entsoe-v0.1.1) (2026-12-04)


### Bug Fixes

* **dagster:** pass secrets as EnvVar in `entsog`, `entsoe` and `gie` ([#6](https://github.com/chrismich-k/ktest-app/issues/6)) ([b462011](https://github.com/chrismich-k/ktest-app/commit/b4620111e204515635f170da8b9080ae76bd8049))
