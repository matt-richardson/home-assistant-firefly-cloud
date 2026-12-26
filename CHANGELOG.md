# Changelog

All notable changes to this project will be documented in this file. See [Conventional Commits](https://conventionalcommits.org) for commit guidelines.

## [1.0.2](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v1.0.1...v1.0.2) (2026-12-26)


### Bug Fixes

* **deps:** update booyaka101/hass-breakage-radar action to v1.29.4 ([#84](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/84)) ([b4be85e](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/b4be85e180948e0a91b3128940d56910ad8d8d86))
* **deps:** update booyaka101/hass-breakage-radar action to v1.30.0 ([#86](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/86)) ([fedc632](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/fedc63201391d6f4760199be8446a1ccbabd6690))
* **deps:** update pre-commit hook pre-commit/mirrors-mypy to v2.5.0 ([#87](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/87)) ([3c68bd0](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/3c68bd0c263e913312b3b5dd703ad6e4fd1bf765))
* don't let one empty or short task list wipe due date changes ([f7219e5](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/f7219e592b3cd17a46554918b6eb8ebabdfc212c))
* give each config entry its own repair issues ([47ca6d5](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/47ca6d55e4ae7d5dfe5675b0016e081a076bc38d))
* keep the other children updating when one child's data can't be fetched ([129b7c3](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/129b7c362c6d9ddf5a45423c4926e54cc0a23ee4))
* re-bucket tasks just after midnight ([38dcada](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/38dcada0287274d7b58059453d6d5f3b8a9a1a6e))
* refuse to set up a school whose Firefly address isn't HTTPS ([76489ff](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/76489ff68daff72d7b1f0ab4fcdbc58345adb10e))
* reload once after reauth or an options change ([8a96375](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/8a96375b8270700de056b16d46c3ffa153c8ec2d))
* say the rate limit issue retries on its own, not to raise an interval that can't be changed ([c62ea7f](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/c62ea7ff980246c8ece617b54b8011f5f59b27d7))
* update the current and next class sensors when a lesson starts or ends ([f10c23c](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/f10c23ce00b367b7479019bce54dd4a241e56407))
* use asyncio.timeout instead of the undeclared async_timeout package ([c18f141](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/c18f141c9dc99ddcbe2268421e6392ca908e46dd))
* use the task id alone as the todo item uid ([567b979](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/567b97983429dbe23d1c5e0eb3de48aef2783500))
* work out task buckets and days-until from the current date, not the fetch date ([208b6f1](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/208b6f1aa35b911bbffb4895fefb276ffd2ed2d1))

## [1.0.1](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v1.0.0...v1.0.1) (2026-12-11)


### Bug Fixes

* **deps:** update booyaka101/hass-breakage-radar action to v1.27.0 ([#77](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/77)) ([635eebb](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/635eebb266a0aab2a148d2971e204204b7cac7ce))
* **deps:** update pre-commit hook pre-commit/mirrors-mypy to v2 ([#81](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/81)) ([c863593](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/c8635939a963845152e5a4c88f143eb88c0118ce))
* **deps:** update pre-commit hook psf/black to v26.12.0 ([#79](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/79)) ([639b978](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/639b97807ef61f7479793b2d53baaa4bea6ea49e))
* **deps:** update pre-commit hook pycqa/flake8 to v7.5.0 ([#80](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/80)) ([b6c4b76](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/b6c4b760634f9bf92a28f5d7e18530d7201a37ed))
* **deps:** update pre-commit hook pycqa/isort to v9 ([#82](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/82)) ([b67a049](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/b67a049d74ad6ae7e70ff5f7bf147a75209d62aa))

## [1.0.0](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.8.1...v1.0.0) (2026-12-11)


### ⚠ BREAKING CHANGES

* requires Home Assistant 2026.9.0 or later. Earlier releases do not ship probatio, so the integration would fail to import.

### Bug Fixes

* **deps:** update booyaka101/hass-breakage-radar action to v1.25.0 ([#65](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/65)) ([4813ceb](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/4813ceb1db778e706e787c5306255c0ec3e21e62))
* **deps:** update github actions ([#68](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/68)) ([00435c6](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/00435c60360a85dd82dff16abfa5e21e013e95e0))
* **deps:** update mcr.microsoft.com/devcontainers/python docker tag to v3.15 ([#66](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/66)) ([de9cc97](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/de9cc9728197abcb33590dc003188a2f68e0d64d))
* import probatio for config flow, service and websocket schemas ([#72](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/72)) ([5425caa](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/5425caaf8e8c64e9375aedd3827a3dcadcc3ff10))

## [0.8.1](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.8.0...v0.8.1) (2026-11-16)


### Bug Fixes

* ask to log in again when authentication fails on first load ([#52](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/52)) ([122962f](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/122962fe815cb8b53071c540e2a2ce20ef93e861))
* show completed tasks as completed in the todo list ([#53](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/53)) ([2abceac](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/2abceac747a8546450fa88644b0a668ea5b5375e))
* update entities once per refresh ([#54](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/54)) ([202d13b](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/202d13b4abfd390cace6d4e369e78b0b8bfb1c76))


### Performance Improvements

* fetch each child's lessons once per refresh ([#57](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/57)) ([34752b1](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/34752b1e559fa49d62093e56f2e19ba8469ba975))

## [0.8.0](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.7.0...v0.8.0) (2026-11-15)


### Features

* add tasks and upcoming classes dashboard cards ([#46](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/46)) ([7395dee](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/7395deefc121554b8c0d018ed117cc22c1b50561))


### Bug Fixes

* fetch every page of tasks and reject malformed task listings ([#47](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/47)) ([78f843b](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/78f843b3a5d650d07588d9ef2971a907f0b7b002))
* find task subjects from the timetable ([#48](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/48)) ([5be6de8](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/5be6de840f93aff4c2b21b7aab6615edcf1dd561))
* treat task due dates as local calendar dates ([#44](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/44)) ([548c8f4](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/548c8f4462c12eb2f9545c84b35c941a55c58ed7))

## [0.7.0](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.6.3...v0.7.0) (2026-10-22)


### Features

* Add local brand assets ([#40](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/40)) ([b3bbaff](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/b3bbaff58a10539ae67816cbfe8df86fc84ce853))

## [0.6.3](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.6.2...v0.6.3) (2026-10-11)


### Bug Fixes

* log authentication failures, tolerate more token paste formats, and show HTTP status on verification errors ([#38](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/38)) ([8d4ed7c](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/8d4ed7c8da3ee0a2f17d97e8e78924490e32089a)), closes [#37](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/37)

## [0.6.2](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.6.1...v0.6.2) (2026-06-20)


### Miscellaneous Chores

* add MIT License ([#32](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/32)) ([bfdd117](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/bfdd1174233bd44204556f6f4c94be01899f7a43))
* remove Codecov from CI ([#31](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/31)) ([e650e9e](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/e650e9e86068b8af907fe01b20f4f35056327f0c))

## [0.6.1](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.6.0...v0.6.1) (2026-01-06)


### Bug Fixes

* resolve Python 3.13 CI failures with version-specific dependencies ([#29](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/29)) ([52f8163](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/52f8163e4dd9848cfbcd4cef7602af0b3304c6dc))
* trigger reauthentication flow on token expiration ([#28](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/28)) ([89aa481](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/89aa4816758a93fb99f0475e6dda03f38b792338))

## [0.6.0](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.5.0...v0.6.0) (2025-12-01)


### Features

* add statistics tracking and diagnostics platform ([#22](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/22)) ([806eaa9](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/806eaa9a0fd4ec1e6cef7d83527417b839a8f1e3))

## [0.5.0](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.4.2...v0.5.0) (2025-10-06)


### Features

* removed of guessed task attributes ([#20](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/20)) ([a644657](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/a6446578b8b44055a1d849e63c074ee872d7cdc3))

## [0.4.2](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.4.1...v0.4.2) (2025-10-05)


### Bug Fixes

* dont prefix sensors with school name ([#13](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/13)) ([3746d8f](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/3746d8f35bbfd8377fd90a0a9e478b9fb239e75c))
* use local time for overdue tasks ([#12](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/12)) ([e3aaf3b](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/e3aaf3b5dc39df0f1c27b584f1632797e910eb3c))

## [0.4.1](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.4.0...v0.4.1) (2025-10-05)


### Bug Fixes

* fix mypy linting failure ([#7](https://github.com/matt-richardson/home-assistant-firefly-cloud/issues/7)) ([c9a3391](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/c9a3391f6f600cf165eb2db3717d8fb242c7236d))

## [0.4.0](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.3.1...v0.4.0) (2025-10-05)


### Features

* add overdue tasks sensor ([3c9a630](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/3c9a630191ad5bcf7ab0a47c2f8c04cba6f057b5))


### Bug Fixes

* fix flake8 lining ([907be0e](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/907be0e42263e01070ff668a2b0cd82e79eebee0))
* fix python 3.11 / 2024.x issues ([8e1cd0f](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/8e1cd0f8945f374fa0fa73195f0f83146119bf43))
* fix tests ([9dda1b9](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/9dda1b92d886c9de80670f9aa9966bb1799285ec))
* fix tests for python 3.11 ([d57a90c](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/d57a90c225bb06bb14ef7ca11b8d9f4710ada775))
* fix version compat - subentries_data is required ([aa6bbcc](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/aa6bbcc165559c7da1a6f142673812fbe30ebea3))
* Remove `icon` key - not supported ([5b4c032](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/5b4c032adf77dd408764d4975296bf66708173da))
* Remove `platforms` key - not supported ([3c3490c](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/3c3490c2b43ad9ba356708bd151ea4340935c875))

## [0.3.1](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.3.0...v0.3.1) (2025-10-04)


### Bug Fixes

* show time prefix on now/next class sensors in local time ([177b573](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/177b57359df97bbd22393525d61b33711a05d8a0))

## [0.3.0](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.2.0...v0.3.0) (2025-10-04)


### Features

* add translations and improve options dialog UI ([eecb198](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/eecb1984300e8866a58d08e9bba391a57d1ed99c))

## [0.2.0](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.1.2...v0.2.0) (2025-10-04)


### Features

* add optional time prefix for current and next class sensors ([d924ab6](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/d924ab6bb8efb8038873bb29d8777f0dcfde439e))
* support multi-week timetable fetching for 30-day calendar range ([f5d9500](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/f5d9500c3fb59589d8ce0a5f34a1fff085ad09a7))


### Bug Fixes

* ensure PNG icons are available for Home Assistant UI ([aaa8a4f](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/aaa8a4f98e9fb4899c4a9796e9e4876055bc0958))

## [0.1.2](https://github.com/matt-richardson/home-assistant-firefly-cloud/compare/v0.1.1...v0.1.2) (2025-10-03)


### Bug Fixes

* change current class sensor to display "None" instead of "unknown" ([5e2f256](https://github.com/matt-richardson/home-assistant-firefly-cloud/commit/5e2f256524c0ef8a45e2e693249501c72737758e))

## [Unreleased]

### Added
- Current class sensor - shows actively running classes/lessons
- Next class sensor - shows upcoming scheduled classes/lessons
- Real-time school schedule tracking
- HACS compatibility and metadata
- GitHub release workflow
- Changelog for version tracking

### Fixed
- Code quality improvements and linting fixes

## [0.1.1] - 2024-09-06

### Added
- Calendar platform for school events
- Todo platform for task management
- Sensor entities for upcoming tasks and tasks due today
- Multi-child support for family dashboards
- Comprehensive test coverage (>95%)

### Fixed
- Various bug fixes and stability improvements

## [0.1.0] - 2024-09-05

### Added
- Initial release
- Firefly Cloud integration for Home Assistant
- Authentication flow via browser redirect
- API client for Firefly's GraphQL and REST endpoints
- Data coordinator with 15-minute polling interval
- Configuration flow with school code lookup
