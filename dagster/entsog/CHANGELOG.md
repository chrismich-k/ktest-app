# Changelog

## [0.3.0](https://github.com/chrismich-k/ktest-app/compare/dagster-entsog-v0.2.0...dagster-entsog-v0.3.0) (2026-12-26)


### Features

* **dagster:** run all code location images as an unprivileged user ([#71](https://github.com/chrismich-k/ktest-app/issues/71)) ([a20255d](https://github.com/chrismich-k/ktest-app/commit/a20255dd8df67ae5e46bf649223f705c13dd85ae))


### Bug Fixes

* **deps:** bump pyarrow from 26.0.1 to 27.0.0 in /dagster/entsog ([#125](https://github.com/chrismich-k/ktest-app/issues/125)) ([e5b9a1f](https://github.com/chrismich-k/ktest-app/commit/e5b9a1f155fb57a52e7c62d934c91dd819a33120))
* **deps:** bump the minor-patch group in /dagster/entsog with 7 updates ([#118](https://github.com/chrismich-k/ktest-app/issues/118)) ([bbedddb](https://github.com/chrismich-k/ktest-app/commit/bbedddba6cc79c683846e1a8326e0520308af105))
* **deps:** bump the minor-patch group in /dagster/entsog with 7 updates ([#80](https://github.com/chrismich-k/ktest-app/issues/80)) ([eac98f2](https://github.com/chrismich-k/ktest-app/commit/eac98f2402fd2136efa87d5a00957a3c103d18eb))

## [0.2.0](https://github.com/chrismich-k/ktest-app/compare/dagster-entsog-v0.1.1...dagster-entsog-v0.2.0) (2026-12-11)


### Features

* **dagster:** delete old Iceberg metadata files in entsoe, entsog and gie ([#62](https://github.com/chrismich-k/ktest-app/issues/62)) ([5bab4d8](https://github.com/chrismich-k/ktest-app/commit/5bab4d88d2c13bd8d489d0de3bffcc46a9a7634d))
* **dagster:** retry ENTSOG assets after API outages ([#63](https://github.com/chrismich-k/ktest-app/issues/63)) ([9f66f63](https://github.com/chrismich-k/ktest-app/commit/9f66f63e4cdfe5b080c6880934904f10975b49a8))


### Bug Fixes

* **deps:** bump the minor-patch group across 1 directory with 7 updates ([#33](https://github.com/chrismich-k/ktest-app/issues/33)) ([49a739a](https://github.com/chrismich-k/ktest-app/commit/49a739af252333375228c261e8ec6193c9bda13d))
* **deps:** update pyiceberg[pyarrow,pyiceberg-core] requirement ([#35](https://github.com/chrismich-k/ktest-app/issues/35)) ([20db799](https://github.com/chrismich-k/ktest-app/commit/20db799dfed4047cba6ea68933edd9bd3b7c87d7))


### Code Refactoring

* **dagster:** drop per-table snapshot expiry in favour of dataware maintenance ([#8](https://github.com/chrismich-k/ktest-app/issues/8)) ([c81218e](https://github.com/chrismich-k/ktest-app/commit/c81218efd3b9de96be5b5de2a3d27ccf56ee4850))

## [0.1.1](https://github.com/chrismich-k/ktest-app/compare/dagster-entsog-v0.1.0...dagster-entsog-v0.1.1) (2026-12-04)


### Bug Fixes

* **dagster:** pass secrets as EnvVar in `entsog`, `entsoe` and `gie` ([#6](https://github.com/chrismich-k/ktest-app/issues/6)) ([b462011](https://github.com/chrismich-k/ktest-app/commit/b4620111e204515635f170da8b9080ae76bd8049))
