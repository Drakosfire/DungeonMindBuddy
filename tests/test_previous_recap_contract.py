import unittest


class PreviousRecapContract(unittest.TestCase):
    def test_previous_recap_qualifiers_have_a_typed_source(self):
        from apps.live_control_server.services.conversation_document_edit import PreviousRecapArguments, _schema
        schema = _schema(PreviousRecapArguments)
        self.assertIn("destination_source", schema["required"])
        self.assertEqual(schema["properties"]["destination_source"]["enum"], ["instruction", "receipt"])
        self.assertNotIn("destination_source", _schema()["properties"])
