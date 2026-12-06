"""Tests for the isolated Python execution client."""

import base64
import io
import json
from unittest.mock import patch
from urllib.error import URLError

from django.test import SimpleTestCase

from .judge0_client import Judge0Error, execute_python


@patch.dict("os.environ", {
    "PISTON_URL": "",
    "JUDGE0_RAPIDAPI_KEY": "",
})
class Judge0ClientTests(SimpleTestCase):
    def mock_response(self, result):
        return io.BytesIO(json.dumps(result).encode("utf-8"))

    @patch.dict("os.environ", {
        "JUDGE0_URL": "http://127.0.0.1:2358",
        "JUDGE0_AUTH_TOKEN": "test-token",
    })
    @patch("learning.judge0_client.urllib.request.urlopen")
    def test_successful_execution(self, mock_urlopen):
        output = base64.b64encode(b"Hello\n").decode("ascii")

        mock_urlopen.return_value = self.mock_response({
            "status": {"id": 3},
            "stdout": output,
            "stderr": None,
            "compile_output": None,
            "message": None,
        })

        result = execute_python('print("Hello")')

        self.assertEqual(result["status_id"], 3)
        self.assertEqual(result["stdout"], "Hello\n")

        request = mock_urlopen.call_args.args[0]
        payload = json.loads(request.data)

        self.assertEqual(payload["language_id"], 71)
        self.assertFalse(payload["enable_network"])
        self.assertEqual(
            base64.b64decode(payload["source_code"]).decode(),
            'print("Hello")',
        )
        self.assertEqual(
            request.get_header("X-auth-token"),
            "test-token",
        )

    @patch.dict("os.environ", {"JUDGE0_URL": ""})
    def test_missing_service_configuration(self):
        with self.assertRaises(Judge0Error):
            execute_python("print(1)")

    @patch.dict("os.environ", {
        "JUDGE0_URL": "http://example.com",
        "JUDGE0_AUTH_TOKEN": "test-token",
    })
    def test_rejects_remote_http(self):
        with self.assertRaises(Judge0Error):
            execute_python("print(1)")

    @patch.dict("os.environ", {
        "JUDGE0_URL": "https://example.com",
        "JUDGE0_AUTH_TOKEN": "",
    })
    def test_remote_service_requires_authentication(self):
        with self.assertRaises(Judge0Error):
            execute_python("print(1)")

    @patch.dict("os.environ", {
        "JUDGE0_URL": "http://127.0.0.1:2358",
        "JUDGE0_AUTH_TOKEN": "test-token",
    })
    @patch("learning.judge0_client.urllib.request.urlopen")
    def test_service_failure(self, mock_urlopen):
        mock_urlopen.side_effect = URLError("Connection refused")

        with self.assertRaises(Judge0Error):
            execute_python("print(1)")

    @patch.dict("os.environ", {
        "JUDGE0_URL": "http://127.0.0.1:2358",
        "JUDGE0_AUTH_TOKEN": "test-token",
    })
    @patch("learning.judge0_client.urllib.request.urlopen")
    def test_rejects_incomplete_response(self, mock_urlopen):
        mock_urlopen.return_value = self.mock_response({
            "token": "pending-submission",
        })

        with self.assertRaises(Judge0Error):
            execute_python("print(1)")


@patch.dict("os.environ", {
    "PISTON_URL": "",
    "JUDGE0_RAPIDAPI_KEY": "fake-test-key",
})
class RapidAPIClientTests(SimpleTestCase):
    def mock_response(self, data):
        response = __import__("unittest.mock", fromlist=["Mock"]).Mock()
        response.json.return_value = data
        return response

    @patch("requests.get")
    @patch("requests.post")
    def test_successful_execution(self, mock_post, mock_get):
        mock_post.return_value = self.mock_response({"token": "test-token"})
        mock_get.return_value = self.mock_response({
            "status": {"id": 3},
            "stdout": "5\n",
            "stderr": None,
        })

        result = execute_python("print(2 + 3)")

        self.assertEqual(result["status_id"], 3)
        self.assertEqual(result["stdout"], "5\n")
        self.assertEqual(mock_post.call_args.kwargs["json"]["language_id"], 100)
        self.assertEqual(
            mock_post.call_args.kwargs["headers"]["X-RapidAPI-Key"],
            "fake-test-key",
        )

    @patch("learning.judge0_client.time.sleep")
    @patch("requests.get")
    @patch("requests.post")
    def test_queued_execution(self, mock_post, mock_get, mock_sleep):
        mock_post.return_value = self.mock_response({"token": "test-token"})
        mock_get.side_effect = [
            self.mock_response({"status": {"id": 1}}),
            self.mock_response({"status": {"id": 2}}),
            self.mock_response({"status": {"id": 3}, "stdout": "OK\n"}),
        ]

        result = execute_python("print('OK')")

        self.assertEqual(result["stdout"], "OK\n")
        self.assertEqual(mock_get.call_count, 3)

    @patch("requests.post")
    def test_missing_submission_token(self, mock_post):
        mock_post.return_value = self.mock_response({})

        with self.assertRaises(Judge0Error):
            execute_python("print(1)")

    @patch("requests.post")
    def test_api_failure(self, mock_post):
        import requests

        mock_post.side_effect = requests.ConnectionError("Test failure")

        with self.assertRaises(Judge0Error):
            execute_python("print(1)")
