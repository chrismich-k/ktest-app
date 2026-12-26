# Changelog

## [0.3.0](https://github.com/chrismich-k/ktest-app/compare/dagster-gie-v0.2.0...dagster-gie-v0.3.0) (2026-12-26)


### Features

* **dagster:** run all code location images as an unprivileged user ([#71](https://github.com/chrismich-k/ktest-app/issues/71)) ([a20255d](https://github.com/chrismich-k/ktest-app/commit/a20255dd8df67ae5e46bf649223f705c13dd85ae))


### Bug Fixes

* **deps:** bump pyarrow from 26.0.1 to 27.0.0 in /dagster/gie ([#119](https://github.com/chrismich-k/ktest-app/issues/119)) ([4eb7c8e](https://github.com/chrismich-k/ktest-app/commit/4eb7c8eeae7ac94ec37fbcf049b74d0f09261e18))
* **deps:** bump the minor-patch group in /dagster/gie with 7 updates ([#115](https://github.com/chrismich-k/ktest-app/issues/115)) ([6147edb](https://github.com/chrismich-k/ktest-app/commit/6147edb49719bac36e481f3d82f0c7e8e6b1cd7d))
* **deps:** bump the minor-patch group in /dagster/gie with 7 updates ([#82](https://github.com/chrismich-k/ktest-app/issues/82)) ([5d0e00c](https://github.com/chrismich-k/ktest-app/commit/5d0e00c23bac8a8f706f24216593325c5d33c4a0))

## [0.2.0](https://github.com/chrismich-k/ktest-app/compare/dagster-gie-v0.1.1...dagster-gie-v0.2.0) (2026-12-11)


### Features

* **dagster:** delete old Iceberg metadata files in entsoe, entsog and gie ([#62](https://github.com/chrismich-k/ktest-app/issues/62)) ([5bab4d8](https://github.com/chrismich-k/ktest-app/commit/5bab4d88d2c13bd8d489d0de3bffcc46a9a7634d))


### Bug Fixes

* **deps:** bump the minor-patch group across 1 directory with 7 updates ([#38](https://github.com/chrismich-k/ktest-app/issues/38)) ([4f03a23](https://github.com/chrismich-k/ktest-app/commit/4f03a2397eeee362681985703530bc3d41f98aa4))
* **deps:** update pyiceberg[pyarrow,pyiceberg-core] requirement ([#40](https://github.com/chrismich-k/ktest-app/issues/40)) ([393a52c](https://github.com/chrismich-k/ktest-app/commit/393a52c78892bb7a952cd6fb2dc4821680745439))


### Code Refactoring

* **dagster:** drop per-table snapshot expiry in favour of dataware maintenance ([#8](https://github.com/chrismich-k/ktest-app/issues/8)) ([c81218e](https://github.com/chrismich-k/ktest-app/commit/c81218efd3b9de96be5b5de2a3d27ccf56ee4850))

## [0.1.1](https://github.com/chrismich-k/ktest-app/compare/dagster-gie-v0.1.0...dagster-gie-v0.1.1) (2026-12-04)


### Bug Fixes

* **dagster:** pass secrets as EnvVar in `entsog`, `entsoe` and `gie` ([#6](https://github.com/chrismich-k/ktest-app/issues/6)) ([b462011](https://github.com/chrismich-k/ktest-app/commit/b4620111e204515635f170da8b9080ae76bd8049))
