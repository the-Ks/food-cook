import json
import unittest
from unittest.mock import patch


from vision_proxy_server import (
    call_deepseek,
    extract_responses_output_text,
    normalize_discovered_recipe,
    request_api_key,
)


class _HeaderHandler:
    def __init__(self, headers):
        self.headers = headers


class _FakeUpstreamResponse:
    def __init__(self, payload):
        self.body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.body


class RequestCredentialTests(unittest.TestCase):
    def test_bearer_key_is_read_without_accepting_other_auth_schemes(self):
        self.assertEqual(request_api_key(_HeaderHandler({"Authorization": "Bearer  request-key  "})), "request-key")
        self.assertEqual(request_api_key(_HeaderHandler({"Authorization": "Basic request-key"})), "")

    def test_request_key_overrides_environment_for_upstream_call(self):
        captured = {}

        def fake_urlopen(request, timeout):
            captured["authorization"] = request.get_header("Authorization")
            return _FakeUpstreamResponse({
                "choices": [{"message": {"content": '{"candidates":["番茄"]}'}}],
            })

        with patch("vision_proxy_server.urllib_request.urlopen", fake_urlopen):
            result = call_deepseek(b"image", "image/png", api_key="request-key")

        self.assertEqual(result["candidates"], ["番茄"])
        self.assertEqual(captured["authorization"], "Bearer request-key")


class RecipeDiscoveryNormalizationTests(unittest.TestCase):
    def test_translated_model_fields_are_normalized_to_recipe_contract(self):
        recipe = normalize_discovered_recipe(
            {
                "菜名": "芹菜炒肉",
                "类别": "炒菜",
                "时间": "约 15 分钟",
                "用料": {"芹菜": "200g", "猪肉": "150g", "食用油": "适量"},
                "步骤": [
                    "芹菜洗净切段，猪肉切片。",
                    "锅中加油，猪肉炒至完全变色。",
                    "加入芹菜翻炒至断生。",
                ],
                "来源": "下厨房 - 芹菜炒肉 https://www.xiachufang.com/recipe/12345/。",
            },
            0,
            ["芹菜", "猪肉"],
            "stirfry",
        )

        self.assertIsNotNone(recipe)
        self.assertEqual(recipe["name"], "芹菜炒肉")
        self.assertEqual(recipe["direction"], "stirfry")
        self.assertEqual(recipe["coreIngredients"], ["芹菜", "猪肉"])
        self.assertEqual(recipe["missingIngredients"], [])
        self.assertEqual(len(recipe["steps"]), 3)
        self.assertEqual(recipe["sources"][0]["url"], "https://www.xiachufang.com/recipe/12345/")

    def test_single_recipe_and_source_object_are_accepted(self):
        recipe = normalize_discovered_recipe(
            {
                "title": "番茄豆腐汤",
                "direction": "soup",
                "instructions": [{"title": "煮汤", "instruction": "豆腐和番茄加水煮熟。", "done": "豆腐热透。"}],
                "references": {"title": "公开来源", "url": "https://example.com/tomato-tofu"},
            },
            0,
            ["番茄", "豆腐"],
            "soup",
        )

        self.assertIsNotNone(recipe)
        self.assertEqual(recipe["name"], "番茄豆腐汤")
        self.assertEqual(recipe["steps"][0][0], "煮汤")
        self.assertEqual(recipe["sources"][0]["url"], "https://example.com/tomato-tofu")

    def test_responses_message_content_is_extracted_after_tool_calls(self):
        text = extract_responses_output_text(
            {
                "output": [
                    {"type": "web_search_call", "status": "completed"},
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": '{"recipes": []}'}],
                    },
                ]
            }
        )
        self.assertEqual(text, '{"recipes": []}')


if __name__ == "__main__":
    unittest.main()
