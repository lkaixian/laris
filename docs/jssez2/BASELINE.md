# Baseline before JS-SEZ 2.0 (branch `laris-2.0-upgrade` @ 1b5d14d)
- pytest: 1623 passed, 1 failed, 2 skipped. The one failure, `tests/test_system_health.py::test_scheduler_failing_and_failed_check_is_skipped`, fails on the base code too.
- Web: `npm test` 35 pass, 0 fail; `npm run build` OK. `schema_check`, `db_check`, `roles_check` exit 0.
- Readiness: 9 checks, demo score 89 of 100.
