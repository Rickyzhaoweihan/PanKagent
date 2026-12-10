"""Current query versions must use their retained schema, never legacy rules."""
import unittest
from unittest.mock import patch
from simple_agent.openai_formatter import format_final

class FormatterVersion(unittest.IsolatedAsyncioTestCase):
    async def test_schema_versions_use_schema_formatter(self):
        for version in ('schema-agent-v1','model-owned-v2','model-owned-v3','model-owned-v4','model-owned-v5'):
            with self.subTest(version=version), patch('pankagent_query.formatting.prepare', side_effect=ValueError('schema-route')) as prepare:
                with self.assertRaisesRegex(ValueError, '^schema-route$'):
                    await format_final('question', {'context_identity':{'prompt_version':version}}, 'release')
                prepare.assert_called_once()
