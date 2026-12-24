#!/usr/bin/env python3
"""Verify GitHub API authentication headers without network access."""
import io
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
updater = runpy.run_path(str(ROOT / 'scripts/update-go.py'))


class UpdateGoTest(unittest.TestCase):
    def test_api_request_auth(self):
        seen = []

        class Response(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()

        def urlopen(request, timeout):
            seen.append(request)
            return Response(b'{}')

        api = 'https://api.github.com/repos/golang/go/git/ref/tags/go1.99.0'
        with patch.object(urllib.request, 'urlopen', urlopen):
            with patch.dict(os.environ, {'GH_TOKEN': 'test-token'}, clear=True):
                self.assertEqual(updater['fetch'](api), {})
                headers = {k.lower(): v for k, v in seen[-1].header_items()}
                self.assertEqual(headers.get('user-agent'), 'go-ohos-port-updater')
                self.assertEqual(headers.get('accept'), 'application/vnd.github+json')
                self.assertEqual(headers.get('authorization'), 'Bearer test-token')
                self.assertNotIn('Authorization', seen[-1].headers)
            with patch.dict(os.environ, {}, clear=True):
                updater['fetch'](api)
                headers = {k.lower(): v for k, v in seen[-1].header_items()}
                self.assertNotIn('authorization', headers)
                updater['fetch']('https://go.dev/dl/?mode=json&include=all')
                headers = {k.lower(): v for k, v in seen[-1].header_items()}
                self.assertEqual(headers.get('user-agent'), 'go-ohos-port-updater')
                self.assertNotIn('authorization', headers)


if __name__ == '__main__':
    unittest.main()
