import os
import sys
import unittest


sys.path.insert(0, os.path.dirname(__file__))

from data_contract import (  # noqa: E402
    SCHEMA_VERSION,
    normalize_measurement,
    normalize_personal_records_storage,
    validate_tutorial_draft,
)


class MeasurementContractTests(unittest.TestCase):
    def test_range_keeps_both_endpoints_and_normalizes_separator(self):
        measurement = normalize_measurement({"raw": "1~3个", "manual": True})
        self.assertEqual(measurement["kind"], "range")
        self.assertEqual(measurement["min"], "1")
        self.assertEqual(measurement["max"], "3")
        self.assertEqual(measurement["unit"], "个")
        self.assertEqual(measurement["display"], "1～3个")
        self.assertEqual(measurement["original"], "1~3个")
        self.assertTrue(measurement["manual"])

    def test_optional_water_can_be_empty(self):
        measurement = normalize_measurement({}, optional=True)
        self.assertEqual(measurement["kind"], "optional")
        self.assertEqual(measurement["display"], "数量可选")

    def test_manual_current_value_wins_over_stale_original(self):
        measurement = normalize_measurement(
            {"value": "2", "unit": "个", "original": "1个", "manual": True}
        )
        self.assertEqual(measurement["value"], "2")
        self.assertEqual(measurement["display"], "2个")
        self.assertEqual(measurement["original"], "1个")


class TutorialContractTests(unittest.TestCase):
    def _valid_draft(self):
        return {
            "objects": [
                {
                    "objectKey": "ingredient:tomato",
                    "sourceType": "ingredient",
                    "sourceId": "tomato",
                    "label": "番茄",
                    "measurement": {"raw": "1~3个"},
                },
                {
                    "objectKey": "ingredient:egg",
                    "sourceType": "ingredient",
                    "sourceId": "egg",
                    "label": "鸡蛋",
                    "measurement": {"raw": "2个"},
                },
            ],
            "steps": [
                {
                    "id": "group-1",
                    "title": "准备食材",
                    "objectRefs": [{"objectKey": "ingredient:tomato", "label": "番茄"}],
                },
                {
                    "id": "group-2",
                    "dependsOn": ["group-1"],
                    "title": "炒制",
                    "objectRefs": [{"objectKey": "ingredient:egg", "label": "鸡蛋"}],
                },
            ],
        }

    def test_dependency_ids_are_canonical_and_object_refs_resolve(self):
        validation = validate_tutorial_draft(self._valid_draft())
        self.assertTrue(validation["ok"])
        self.assertEqual(validation["errors"], [])
        self.assertEqual(validation["draft"]["schemaVersion"], SCHEMA_VERSION)
        self.assertEqual(validation["draft"]["steps"][1]["dependsOn"], ["step-group-1"])
        self.assertEqual(validation["draft"]["steps"][0]["objectRefs"][0]["objectKey"], "ingredient:tomato")

    def test_missing_reference_and_cycle_are_rejected(self):
        draft = self._valid_draft()
        draft["steps"][0]["dependsOn"] = ["group-2"]
        draft["steps"][1]["dependsOn"] = ["group-1"]
        draft["steps"][1]["objectRefs"].append({"objectKey": "ingredient:salt"})
        validation = validate_tutorial_draft(draft)
        self.assertFalse(validation["ok"])
        self.assertTrue(any("不存在的对象" in error for error in validation["errors"]))
        self.assertTrue(any("形成循环" in error for error in validation["errors"]))

    def test_duplicate_object_keys_are_rejected(self):
        draft = self._valid_draft()
        draft["objects"].append(draft["objects"][0].copy())
        validation = validate_tutorial_draft(draft)
        self.assertFalse(validation["ok"])
        self.assertTrue(any("对象 key 重复" in error for error in validation["errors"]))

    def test_missing_object_keys_are_rejected_instead_of_dropped(self):
        draft = self._valid_draft()
        draft["objects"].append({"label": "没有稳定身份"})
        draft["steps"][0]["objectRefs"].append({"label": "没有稳定身份"})
        validation = validate_tutorial_draft(draft)
        self.assertFalse(validation["ok"])
        self.assertTrue(any("缺少稳定 objectKey" in error for error in validation["errors"]))


class PersonalRecordContractTests(unittest.TestCase):
    def test_legacy_array_migrates_to_versioned_envelope(self):
        storage = normalize_personal_records_storage(
            [{"date": "2026-09-03", "meal": "晚饭", "dish": "番茄炒蛋"}]
        )
        self.assertEqual(storage["schemaVersion"], SCHEMA_VERSION)
        self.assertEqual(len(storage["records"]), 1)
        self.assertEqual(storage["records"][0]["mealSlot"], "dinner")


if __name__ == "__main__":
    unittest.main()
