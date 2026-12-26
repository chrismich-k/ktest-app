# Changelog

## 0.1.0 (2026-12-26)


### Features

* add meinSonnenstrom frontend and API with Keycloak login ([#85](https://github.com/chrismich-k/ktest-app/issues/85)) ([f9893a2](https://github.com/chrismich-k/ktest-app/commit/f9893a232c130bd5b54e03b395daf8ed17cdbd01))
* let users maintain their PV systems in meinSonnenstrom ([#90](https://github.com/chrismich-k/ktest-app/issues/90)) ([094cd0e](https://github.com/chrismich-k/ktest-app/commit/094cd0ef0092a9a16cf7f1e1c35e21e74ff733dd))
* **mein-sonnenstrom:** add grid import and a key for each device ([#105](https://github.com/chrismich-k/ktest-app/issues/105)) ([3ca02f6](https://github.com/chrismich-k/ktest-app/commit/3ca02f6ea6a5b95ae65bbd536ed4a1d54afa6b63))
* **mein-sonnenstrom:** derive the location of PV systems ([#93](https://github.com/chrismich-k/ktest-app/issues/93)) ([d3cf4d5](https://github.com/chrismich-k/ktest-app/commit/d3cf4d591c9f0d66b1e28b654819497b15aa990d))
* **mein-sonnenstrom:** enter and import meter readings ([#92](https://github.com/chrismich-k/ktest-app/issues/92)) ([5216d6e](https://github.com/chrismich-k/ktest-app/commit/5216d6efd6f1ab83f82d2d652536150377c14009))
* **mein-sonnenstrom:** export all own data as a ZIP file ([#102](https://github.com/chrismich-k/ktest-app/issues/102)) ([fd7b23c](https://github.com/chrismich-k/ktest-app/commit/fd7b23cc901290d3747665bb836ab7ec465e24c0))
* **mein-sonnenstrom:** forecast the energy of PV systems ([#95](https://github.com/chrismich-k/ktest-app/issues/95)) ([9723273](https://github.com/chrismich-k/ktest-app/commit/97232736700c531a538a47d9b0731835de300858))
* **mein-sonnenstrom:** let devices send meter readings ([#96](https://github.com/chrismich-k/ktest-app/issues/96)) ([ee029d4](https://github.com/chrismich-k/ktest-app/commit/ee029d455a01aca093ed22a03dc30a58b1e4f050))
* **mein-sonnenstrom:** let users delete all their data ([#103](https://github.com/chrismich-k/ktest-app/issues/103)) ([4dafeaf](https://github.com/chrismich-k/ktest-app/commit/4dafeaf917f7120d702a08e757bd5b57776011f9))
* **mein-sonnenstrom:** let users delete their login in Keycloak ([#104](https://github.com/chrismich-k/ktest-app/issues/104)) ([a674f53](https://github.com/chrismich-k/ktest-app/commit/a674f53ec0b0ad201418660ec8936a6d1adca5b7))
* **mein-sonnenstrom:** load and show the weather ([#94](https://github.com/chrismich-k/ktest-app/issues/94)) ([cc2e2cc](https://github.com/chrismich-k/ktest-app/commit/cc2e2cc75246b508a781ad86c4c2a4585fd1204d))
* **mein-sonnenstrom:** pick the day of the day curve by date ([#129](https://github.com/chrismich-k/ktest-app/issues/129)) ([0f52607](https://github.com/chrismich-k/ktest-app/commit/0f52607feed0480a08db8421884a26078f222607))
* **mein-sonnenstrom:** show metered and computed energy per hour ([#97](https://github.com/chrismich-k/ktest-app/issues/97)) ([4d64fcb](https://github.com/chrismich-k/ktest-app/commit/4d64fcb4b476fface486c2ea6a395ab56eeb21b2))
* **mein-sonnenstrom:** show the consumption per hour of a day ([#127](https://github.com/chrismich-k/ktest-app/issues/127)) ([31485c5](https://github.com/chrismich-k/ktest-app/commit/31485c534615773cda5fd6a7b16e0534ec03766a))
* **mein-sonnenstrom:** show today's day-ahead forecast in the day curve ([#100](https://github.com/chrismich-k/ktest-app/issues/100)) ([16e35e6](https://github.com/chrismich-k/ktest-app/commit/16e35e6b2ad033de6be3e342f981d8fa568149f4))
* **mein-sonnenstrom:** take over PV data from the Marktstammdatenregister ([#91](https://github.com/chrismich-k/ktest-app/issues/91)) ([d2c9bea](https://github.com/chrismich-k/ktest-app/commit/d2c9bea0191b641487017c90a0f2ead7204f66bf))
* **mein-sonnenstrom:** take the battery into account ([#128](https://github.com/chrismich-k/ktest-app/issues/128)) ([1549b68](https://github.com/chrismich-k/ktest-app/commit/1549b68cc7590b3f098631b3fe0ac519650fb97d))


### Bug Fixes

* **deps:** bump fastapi ([#108](https://github.com/chrismich-k/ktest-app/issues/108)) ([23d4cd5](https://github.com/chrismich-k/ktest-app/commit/23d4cd506a3375b55d1958af840827ce43f34784))
* **deps:** update psycopg[binary] requirement in /mein-sonnenstrom-api ([#112](https://github.com/chrismich-k/ktest-app/issues/112)) ([ca6aa70](https://github.com/chrismich-k/ktest-app/commit/ca6aa708faa82a8e15d14dedcad58d3b0e5f7907))
* **deps:** update pyjwt[crypto] requirement in /mein-sonnenstrom-api ([#86](https://github.com/chrismich-k/ktest-app/issues/86)) ([0187d17](https://github.com/chrismich-k/ktest-app/commit/0187d175a2afeaa2411026edbe50ea7ec048d16e))
* **deps:** update uvicorn[standard] requirement in /mein-sonnenstrom-api ([#110](https://github.com/chrismich-k/ktest-app/issues/110)) ([8fd2c03](https://github.com/chrismich-k/ktest-app/commit/8fd2c038d9371b8d84dbff2d6c915f91ba1e3619))
* **deps:** update uvicorn[standard] requirement in /mein-sonnenstrom-api ([#87](https://github.com/chrismich-k/ktest-app/issues/87)) ([fef19d1](https://github.com/chrismich-k/ktest-app/commit/fef19d151dff5acb041b4abbe5a5bdcb3a218dba))
* **mein-sonnenstrom:** keep no access logs ([#99](https://github.com/chrismich-k/ktest-app/issues/99)) ([e4e5406](https://github.com/chrismich-k/ktest-app/commit/e4e54068636b6cf08bcac68c9e7b4b5dc5bb92b5))
