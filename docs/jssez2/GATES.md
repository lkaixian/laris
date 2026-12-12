# Gate evidence

Full suite, `pytest -q` on a clean worktree of `jssez-2` @ 244fde3 (all phases plus the public-site redesign), own database:

| | passed | failed | skipped |
|---|---|---|---|
| Before (baseline, origin/laris-2.0-upgrade) | 1623 | 1 | 2 |
| After | 1672 | 1 | 2 |

The one failure is the same pre-existing `test_system_health::test_scheduler_failing_and_failed_check_is_skipped` in both runs.
An earlier full run on f7704b7 showed 23 more failures: `test_finpack` replaced `readiness.facts` without restoring it, so later readiness tests read the stub. Fixed in 244fde3 with `monkeypatch` (test-only bug, no app change).

Web: `npx tsc --noEmit` clean, `npm test` 35 pass / 0 fail, `npm run build` OK. `schema_check`, `db_check`, `roles_check` exit 0.
Not run: `scripts/a11y.mjs` (needs a seeded server with sign-in).
