from unittest import TestCase
from unittest.mock import Mock

from scripts.hosted_conversation_cleanup import CleanupError, HostedBuddy, cleanup, inventory, manifest


WORLD = "test-world"
PATH = f"/api/live/agent/worlds/{WORLD}/conversations"
FIRST = "00000000-0000-0000-0000-000000000001"
SECOND = "00000000-0000-0000-0000-000000000002"


def summary(target, title="[TEST] run"):
    return {"world_id": WORLD, "conversation_id": target, "title": title, "status": "archived"}


def page(status, rows, cursor=None):
    return {"schema": "dmb_conversation_library_v1", "world_id": WORLD, "status": status,
            "items": rows, "next_before": cursor}


def pointer():
    return {"world_id": WORLD, "schema": "dmb_active_conversation_messages_v4",
            "pointer_revision": 7, "active_conversation_id": FIRST}


class HostedConversationCleanupTest(TestCase):
    def test_inventory_pages_owned_world_and_trash_without_writes(self):
        api = Mock()
        api.request.side_effect = [
            {"records": [{"world_id": WORLD}]},
            page("all", [summary(FIRST, "Campaign notes")], FIRST),
            page("all", []),
            page("trashed", [summary(SECOND)]),
        ]
        result = inventory(api, [])
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["test_title_candidate_count"], 1)
        self.assertEqual(result["worlds"][0]["test_title_candidates"][0]["conversation_id"], SECOND)
        self.assertEqual([call.args[0] for call in api.request.call_args_list], [
            "/api/live/world-containers",
            f"{PATH}?status=all&limit=50",
            f"{PATH}?status=all&limit=50&before={FIRST}",
            f"{PATH}?status=trashed&limit=50",
        ])
        self.assertTrue(all(not call.kwargs for call in api.request.call_args_list))
        with self.assertRaises(CleanupError):
            manifest(result)

    def test_preview_never_deletes(self):
        api = Mock()
        api.request.side_effect = [pointer(), summary(FIRST), None]
        reports = []
        cleanup(api, WORLD, [FIRST, SECOND], apply=False, report=reports.append)
        self.assertEqual([row["result"] for row in reports], ["would_delete", "already_absent"])
        self.assertTrue(all("command" not in call.kwargs for call in api.request.call_args_list))

    def test_apply_threads_pointer_receipts_and_verifies_each_target(self):
        api = Mock()
        requests = []

        def request(path, *, command=None, allow_missing=False):
            if "active/messages" in path:
                return pointer()
            if command is None:
                target = path.split("/")[-2]
                return None if target in [item["conversation_id"] for item in requests] else summary(target)
            requests.append(command)
            return {**command, "command_kind": "delete", "active_conversation_id": None,
                    "pointer_revision": command["expected_pointer_revision"] + 1}

        api.request.side_effect = request
        reports = []
        cleanup(api, WORLD, [FIRST, SECOND], apply=True, report=reports.append)
        self.assertEqual([(row["expected_pointer_revision"], row["expected_active_conversation_id"])
                          for row in requests], [(7, FIRST), (8, None)])
        self.assertEqual([row["result"] for row in reports],
                         ["submitted", "verified_absent", "submitted", "verified_absent"])

    def test_uncertain_or_invalid_write_stops_before_second_target(self):
        for response in (CleanupError("transport failure"), {**pointer(), "command_kind": "restore"}):
            with self.subTest(response=response):
                api = Mock()
                api.request.side_effect = [pointer(), summary(FIRST), response]
                reports = []
                with self.assertRaises(CleanupError):
                    cleanup(api, WORLD, [FIRST, SECOND], apply=True, report=reports.append)
                self.assertEqual([row["result"] for row in reports], ["submitted"])
                self.assertEqual(api.request.call_count, 3)

    def test_only_exact_not_found_response_counts_as_absent(self):
        api = HostedBuddy("session=synthetic")
        api.connection = Mock()
        response = api.connection.getresponse.return_value
        response.status = 404
        response.read.return_value = b'{"detail":"Not Found"}'
        with self.assertRaisesRegex(CleanupError, "HTTP 404"):
            api.request(f"{PATH}/{FIRST}/name", allow_missing=True)
        response.read.return_value = b'{"detail":"Conversation not found in this World"}'
        self.assertIsNone(api.request(f"{PATH}/{FIRST}/name", allow_missing=True))

    def test_duplicate_manifest_ids_are_rejected(self):
        with self.assertRaisesRegex(CleanupError, "duplicate"):
            manifest({"world_id": WORLD, "conversation_ids": [FIRST, FIRST]})
