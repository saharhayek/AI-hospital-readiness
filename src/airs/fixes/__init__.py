"""One-click fixes for deterministic findings. Every fix backs the original up to data/backups/ first."""
from airs.fixes.actions import (
    fix_duplicates, fix_missing_values, fix_missing_gender_prompt, find_missing,
    fix_negative_values, fix_date_format, fix_unit, unit_translations, guess_day_first, undo,
)
from airs.fixes.tables import BACKUP_ROOT, backup, restore

__all__ = [
    "fix_duplicates", "fix_missing_values", "fix_missing_gender_prompt", "find_missing",
    "fix_negative_values", "fix_date_format", "fix_unit", "unit_translations", "guess_day_first",
    "undo", "BACKUP_ROOT", "backup", "restore",
]
