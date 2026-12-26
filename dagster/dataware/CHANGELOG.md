# Changelog

## [0.3.0](https://github.com/chrismich-k/ktest-app/compare/dagster-dataware-v0.2.1...dagster-dataware-v0.3.0) (2026-12-26)


### Features

* **dagster:** run dataware dbt and Iceberg maintenance one at a time ([#64](https://github.com/chrismich-k/ktest-app/issues/64)) ([f4586b7](https://github.com/chrismich-k/ktest-app/commit/f4586b7213573dbe2a2b08af0e892cecf97c1ebf))
* **dagster:** run the dataware image as an unprivileged user ([#68](https://github.com/chrismich-k/ktest-app/issues/68)) ([805578b](https://github.com/chrismich-k/ktest-app/commit/805578b260e8f854dc6e108def50602489ec92d7))


### Bug Fixes

* **dagster:** let dbt write its run artifacts in the dataware image ([#70](https://github.com/chrismich-k/ktest-app/issues/70)) ([822a95f](https://github.com/chrismich-k/ktest-app/commit/822a95fc794d160b4e3682f603baa1708589b086))
* **deps:** bump the minor-patch group ([#116](https://github.com/chrismich-k/ktest-app/issues/116)) ([8ebea9d](https://github.com/chrismich-k/ktest-app/commit/8ebea9ddc7c9284824b6400e78453403cd9649b2))
* **deps:** bump the minor-patch group ([#83](https://github.com/chrismich-k/ktest-app/issues/83)) ([f6bd67f](https://github.com/chrismich-k/ktest-app/commit/f6bd67fd7ce5434ffc8628f777f4adaf641384bf))

## [0.2.1](https://github.com/chrismich-k/ktest-app/compare/dagster-dataware-v0.2.0...dagster-dataware-v0.2.1) (2026-12-11)


### Bug Fixes

* **dagster:** resolve ty findings in dataware, mastr and tradinghub_eu ([#60](https://github.com/chrismich-k/ktest-app/issues/60)) ([026aa38](https://github.com/chrismich-k/ktest-app/commit/026aa3843e2e34c88e1606509955e6f565b11b27))
* **deps:** bump the minor-patch group across 1 directory with 10 updates ([#41](https://github.com/chrismich-k/ktest-app/issues/41)) ([8e5b8d5](https://github.com/chrismich-k/ktest-app/commit/8e5b8d511b1346efe74c024004108d9178beb7e4))


### Code Refactoring

* **dagster:** drop per-table snapshot expiry in favour of dataware maintenance ([#8](https://github.com/chrismich-k/ktest-app/issues/8)) ([c81218e](https://github.com/chrismich-k/ktest-app/commit/c81218efd3b9de96be5b5de2a3d27ccf56ee4850))

## [0.2.0](https://github.com/chrismich-k/ktest-app/compare/dagster-dataware-v0.1.0...dagster-dataware-v0.2.0) (2026-12-04)


### Features

* **dagster:** weekly Iceberg maintenance via Trino in code location `dataware` ([#2](https://github.com/chrismich-k/ktest-app/issues/2)) ([f1b5403](https://github.com/chrismich-k/ktest-app/commit/f1b5403e8ae197d608bdd9c73ce2aa57371de1f4))


### Bug Fixes

* **dagster:** skip the Iceberg connector's system schema in maintenance ([#7](https://github.com/chrismich-k/ktest-app/issues/7)) ([861fe83](https://github.com/chrismich-k/ktest-app/commit/861fe83160238afcc21b00a275eafa0067c699c1))
