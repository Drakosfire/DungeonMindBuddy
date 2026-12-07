/** Select the run Adventure opens when there are older saved runs for the same Plan. */
export function latestAdventureRun<T extends {
  playable_artifact_id: string;
  run_id: string;
  updated_at: string;
}>(records: readonly T[], planId: string): T | undefined {
  return records
    .filter(record => record.playable_artifact_id === planId)
    .sort((left, right) => right.updated_at.localeCompare(left.updated_at)
      || left.run_id.localeCompare(right.run_id))[0];
}
