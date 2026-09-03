import os
import sys
import tempfile
import unittest


sys.path.insert(0, os.path.dirname(__file__))

from data_contract import ContractError  # noqa: E402
from data_store import FoodCookStore, StoreConflictError  # noqa: E402


class FoodCookStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = FoodCookStore(os.path.join(self.temp_dir.name, "food-cook.sqlite3"))

    def tearDown(self):
        self.temp_dir.cleanup()

    @staticmethod
    def tutorial_payload():
        return {
            "tutorialObject": "番茄炒蛋",
            "title": "番茄炒蛋 · 可复做教程",
            "objects": [
                {
                    "objectKey": "ingredient:tomato",
                    "sourceType": "ingredient",
                    "sourceId": "tomato",
                    "label": "番茄",
                    "measurement": {"raw": "1~3个"},
                }
            ],
            "steps": [
                {
                    "id": "group-1",
                    "title": "准备食材",
                    "objectRefs": [{"objectKey": "ingredient:tomato", "label": "番茄"}],
                }
            ],
        }

    def test_tutorial_save_normalizes_and_round_trips(self):
        saved = self.store.save_tutorial_draft(self.tutorial_payload())
        self.assertTrue(saved["id"].startswith("tutorial:"))
        self.assertEqual(saved["schemaVersion"], 1)
        self.assertEqual(saved["objects"][0]["measurement"]["display"], "1～3个")

        loaded = self.store.get_tutorial_draft(saved["id"])
        self.assertEqual(loaded["id"], saved["id"])
        self.assertEqual(loaded["steps"][0]["id"], "step-group-1")
        self.assertEqual(loaded["steps"][0]["legacyId"], "group-1")
        self.assertEqual(self.store.list_tutorial_drafts()[0]["id"], saved["id"])

    def test_invalid_tutorial_is_rejected_before_write(self):
        draft = self.tutorial_payload()
        draft["steps"][0]["objectRefs"] = [{"objectKey": "ingredient:salt"}]
        with self.assertRaises(ContractError) as context:
            self.store.save_tutorial_draft(draft)
        self.assertEqual(context.exception.code, "CONTRACT_VALIDATION_FAILED")
        self.assertEqual(self.store.list_tutorial_drafts(), [])

    def test_external_recipe_always_stays_unverified(self):
        saved = self.store.save_external_recipe_draft(
            {
                "name": "番茄鸡蛋汤",
                "sources": [{"title": "公开来源", "url": "https://example.com/recipe"}],
            }
        )
        self.assertEqual(saved["sourceStatus"], "external_draft")
        self.assertTrue(saved["confirmationRequired"])
        self.assertEqual(saved["provenance"]["status"], "unverified")
        self.assertEqual(self.store.get_external_recipe_draft(saved["id"])["id"], saved["id"])

    def test_personal_record_requires_date_and_dish(self):
        with self.assertRaises(ContractError):
            self.store.save_personal_meal_record({"dish": "番茄炒蛋"})
        saved = self.store.save_personal_meal_record(
            {"date": "2026-09-03", "meal": "晚饭", "dish": "番茄炒蛋"}
        )
        self.assertTrue(saved["id"].startswith("meal:"))
        self.assertEqual(self.store.list_personal_meal_records()[0]["mealSlot"], "dinner")

    def test_upsert_keeps_id_and_increments_storage_revision_without_leaking_it(self):
        first = self.store.save_tutorial_draft(self.tutorial_payload())
        updated = self.tutorial_payload()
        updated["id"] = first["id"]
        updated["title"] = "番茄炒蛋 · 更新版"
        second = self.store.save_tutorial_draft(updated, expected_revision=1)
        self.assertEqual(second["id"], first["id"])
        self.assertEqual(second["title"], "番茄炒蛋 · 更新版")
        self.assertNotIn("revision", second)
        self.assertEqual(len(self.store.list_tutorial_drafts()), 1)

        history = self.store.list_history("tutorialDraft", first["id"])
        self.assertEqual([item["revision"] for item in history], [2, 1])
        self.assertEqual(history[0]["data"]["title"], "番茄炒蛋 · 更新版")

        updated["title"] = "冲突版本"
        with self.assertRaises(StoreConflictError) as context:
            self.store.save_tutorial_draft(updated, expected_revision=1)
        self.assertEqual(context.exception.current_revision, 2)
        self.assertEqual(self.store.get_tutorial_draft(first["id"])["title"], "番茄炒蛋 · 更新版")


if __name__ == "__main__":
    unittest.main()
