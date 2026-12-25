import unittest


class PreviousRecapContract(unittest.TestCase):
    def test_resolved_recap_qualifiers_have_a_typed_source(self):
        from apps.live_control_server.services.conversation_document_edit import RecapEditArguments, _schema
        schema = _schema(RecapEditArguments)
        self.assertIn("destination_source", schema["required"])
        self.assertEqual(schema["properties"]["destination_source"]["enum"], ["instruction", "document"])
        self.assertNotIn("destination_source", _schema()["properties"])
