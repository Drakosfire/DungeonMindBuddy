# Full conversation benchmark measurement

Use one host monotonic nanosecond clock. Start at command entry before imports or run preparation. Stop after replay and verification of the written report. Include build, registration, setup, browser waits, teardown, grading coordination and verification. Report any shared installation prerequisites separately. No per-run work moves outside the clock.

[Measurement](measurement.py) computes the union of observed model requests, reviewer inference and mandatory external approval waits. Each interval needs a unique evidence ID and timestamps from that clock. Never subtract a whole reviewer process or double-count simultaneous calls. Unmeasured time counts as overhead. Compare integer nanoseconds strictly below 60 seconds. Preserve the raw intervals, category totals, union and wall time.

The caller must independently validate the evidence behind each exclusion and each original Send. The timing calculation alone cannot certify a run. Verify 20 paired positions per arm and 59 candidate supplemental positions against the frozen prompts and identities. Inspect all attempted Sends, including interruptions. Preserve original failed receipts and keep any separately admitted unused positions out of full-run credit. A complete measurement can still demonstrate poor product quality.
