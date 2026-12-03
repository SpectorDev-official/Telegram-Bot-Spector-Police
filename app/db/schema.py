"""Database schema creation and idempotent column migrations."""

from __future__ import annotations

from app.db.pool import acquire_conn

TABLE_DDL = (
    """
    CREATE TABLE IF NOT EXISTS `groups` (
      `group_id` BIGINT NOT NULL,
      `max_warnings` INT DEFAULT 3,
      `warning_action` INT DEFAULT 1,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `group_locks` (
      `group_id` BIGINT NOT NULL,
      `lock_key` VARCHAR(50) NOT NULL,
      `status_index` TINYINT DEFAULT 0,
      PRIMARY KEY (`group_id`, `lock_key`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `user_warnings` (
      `group_id` BIGINT NOT NULL,
      `user_id` BIGINT NOT NULL,
      `warnings_count` INT DEFAULT 0,
      PRIMARY KEY (`group_id`, `user_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `temp_media_settings` (
      `group_id` BIGINT NOT NULL,
      `media_type` VARCHAR(20) NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `duration_minutes` INT DEFAULT 1,
      PRIMARY KEY (`group_id`, `media_type`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `admin_permissions` (
      `group_id` BIGINT NOT NULL,
      `admin_id` BIGINT NOT NULL,
      `can_use_commands` BOOLEAN DEFAULT TRUE,
      `can_access_panel` BOOLEAN DEFAULT TRUE,
      `can_manage_locks` BOOLEAN DEFAULT TRUE,
      `can_manage_group_mode` BOOLEAN DEFAULT TRUE,
      PRIMARY KEY (`group_id`, `admin_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `group_deletion_settings` (
      `group_id` BIGINT NOT NULL,
      `auto_delete_bot_msgs` BOOLEAN DEFAULT FALSE,
      `bot_msgs_delete_delay` INT DEFAULT 60,
      `delete_service_msgs` BOOLEAN DEFAULT FALSE,
      `mute_spam_notifications` BOOLEAN DEFAULT FALSE,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `spam_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `max_violations` INT DEFAULT 4,
      `punishment_action` INT DEFAULT 0,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `user_spam_violations` (
      `group_id` BIGINT NOT NULL,
      `user_id` BIGINT NOT NULL,
      `lock_key` VARCHAR(50) NOT NULL,
      `violation_count` INT DEFAULT 0,
      `last_violation_time` TIMESTAMP NULL,
      PRIMARY KEY (`group_id`, `user_id`, `lock_key`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `anti_betrayal_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `mode` TINYINT DEFAULT 0,
      `timeframe_minutes` INT DEFAULT 2,
      `sensitivity` INT DEFAULT 8,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `anti_theft_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `announce_in_group` BOOLEAN DEFAULT TRUE,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `panel_timers` (
      `chat_id` BIGINT NOT NULL,
      `message_id` BIGINT NOT NULL,
      `close_at` TIMESTAMP NOT NULL,
      PRIMARY KEY (`chat_id`, `message_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `tabchi_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `mode` TINYINT DEFAULT 0,
      `punishment_action` TINYINT DEFAULT 1,
      `delete_notification_delay` INT DEFAULT 60,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `global_tabchi_users` (
      `user_id` BIGINT NOT NULL,
      `reason` VARCHAR(255),
      `added_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      PRIMARY KEY (`user_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `auto_cleanup_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `schedule_1` VARCHAR(5) DEFAULT NULL, `last_run_1` DATE DEFAULT NULL,
      `schedule_2` VARCHAR(5) DEFAULT NULL, `last_run_2` DATE DEFAULT NULL,
      `schedule_3` VARCHAR(5) DEFAULT NULL, `last_run_3` DATE DEFAULT NULL,
      `schedule_4` VARCHAR(5) DEFAULT NULL, `last_run_4` DATE DEFAULT NULL,
      `schedule_5` VARCHAR(5) DEFAULT NULL, `last_run_5` DATE DEFAULT NULL,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `auto_lock_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `is_locked` BOOLEAN DEFAULT FALSE,
      `absolute_mute` BOOLEAN DEFAULT FALSE,
      `lock_time` VARCHAR(5) DEFAULT NULL,
      `unlock_time` VARCHAR(5) DEFAULT NULL,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `auto_post_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `schedule_1` VARCHAR(5) DEFAULT NULL, `post_ref_1` VARCHAR(100) DEFAULT NULL, `last_run_1` DATE DEFAULT NULL,
      `schedule_2` VARCHAR(5) DEFAULT NULL, `post_ref_2` VARCHAR(100) DEFAULT NULL, `last_run_2` DATE DEFAULT NULL,
      `schedule_3` VARCHAR(5) DEFAULT NULL, `post_ref_3` VARCHAR(100) DEFAULT NULL, `last_run_3` DATE DEFAULT NULL,
      `schedule_4` VARCHAR(5) DEFAULT NULL, `post_ref_4` VARCHAR(100) DEFAULT NULL, `last_run_4` DATE DEFAULT NULL,
      `schedule_5` VARCHAR(5) DEFAULT NULL, `post_ref_5` VARCHAR(100) DEFAULT NULL, `last_run_5` DATE DEFAULT NULL,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `forced_join_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `join_target_mode` TINYINT DEFAULT 0,
      `target_channel_id` VARCHAR(100) DEFAULT NULL,
      `message_mode` TINYINT DEFAULT 0,
      `custom_message` TEXT DEFAULT NULL,
      `delete_delay_seconds` INT DEFAULT 15,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `forced_add_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `target_users_mode` TINYINT DEFAULT 0,
      `add_count` INT DEFAULT 3,
      `message_mode` TINYINT DEFAULT 0,
      `custom_message` TEXT DEFAULT NULL,
      `delete_delay_seconds` INT DEFAULT 30,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `user_adds` (
      `group_id` BIGINT NOT NULL,
      `user_id` BIGINT NOT NULL,
      `added_count` INT DEFAULT 0,
      PRIMARY KEY (`group_id`, `user_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `group_new_members` (
      `group_id` BIGINT NOT NULL,
      `user_id` BIGINT NOT NULL,
      `joined_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      PRIMARY KEY (`group_id`, `user_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `bot_config` (
      `key` VARCHAR(255) NOT NULL,
      `value` TEXT,
      PRIMARY KEY (`key`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `limit_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `limit_target` TINYINT DEFAULT 0,
      `message_limit` INT DEFAULT 5,
      `timeframe_seconds` INT DEFAULT 86400,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `flood_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `max_messages` INT DEFAULT 5,
      `time_window_seconds` INT DEFAULT 5,
      `punishment_action` INT DEFAULT 0,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `strict_mode_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `punishment_action` TINYINT DEFAULT 0,
      `mute_duration_seconds` INT DEFAULT 3600,
      `auto_delete_notification` BOOLEAN DEFAULT FALSE,
      `notification_delete_delay` INT DEFAULT 60,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `member_verification_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `verification_mode` TINYINT DEFAULT 0,
      `captcha_delete_delay` INT DEFAULT 120,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `verified_users` (
      `group_id` BIGINT NOT NULL,
      `user_id` BIGINT NOT NULL,
      PRIMARY KEY (`group_id`, `user_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
    """
    CREATE TABLE IF NOT EXISTS `welcome_settings` (
      `group_id` BIGINT NOT NULL,
      `is_enabled` BOOLEAN DEFAULT FALSE,
      `message_mode` TINYINT DEFAULT 0,
      `custom_message` TEXT DEFAULT NULL,
      `auto_delete` BOOLEAN DEFAULT FALSE,
      `delete_delay_seconds` INT DEFAULT 60,
      `media_type` VARCHAR(20) DEFAULT NULL,
      `media_file_id` TEXT DEFAULT NULL,
      PRIMARY KEY (`group_id`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
    """,
)

MIGRATIONS = (
    "ALTER TABLE `groups` ADD COLUMN `max_warnings` INT DEFAULT 3;",
    "ALTER TABLE `groups` ADD COLUMN `warning_action` INT DEFAULT 1;",
    "ALTER TABLE `group_deletion_settings` ADD COLUMN `mute_spam_notifications` BOOLEAN DEFAULT FALSE;",
    "ALTER TABLE `tabchi_settings` ADD COLUMN `delete_notification_delay` INT DEFAULT 60;",
    "ALTER TABLE `strict_mode_settings` ADD COLUMN `auto_delete_notification` BOOLEAN DEFAULT FALSE;",
    "ALTER TABLE `strict_mode_settings` ADD COLUMN `notification_delete_delay` INT DEFAULT 60;",
    "ALTER TABLE `welcome_settings` ADD COLUMN `media_type` VARCHAR(20) DEFAULT NULL;",
    "ALTER TABLE `welcome_settings` ADD COLUMN `media_file_id` TEXT DEFAULT NULL;",
)


async def initialize_database() -> None:
    """Create tables and apply idempotent column migrations."""
    async with acquire_conn() as conn:
        async with conn.cursor() as cur:
            for ddl in TABLE_DDL:
                await cur.execute(ddl)
            for sql in MIGRATIONS:
                try:
                    await cur.execute(sql)
                except Exception:
                    pass
            for i in range(1, 6):
                for table in ("auto_cleanup_settings", "auto_post_settings"):
                    try:
                        await cur.execute(
                            f"ALTER TABLE `{table}` ADD COLUMN `last_run_{i}` DATE DEFAULT NULL;"
                        )
                    except Exception:
                        pass
