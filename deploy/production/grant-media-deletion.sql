-- Execute as the App table owner after checking the target database and backup.
GRANT DELETE ON TABLE media.visual_reading, media.map_original, media.storage, media.asset TO dmb_app_runtime;
