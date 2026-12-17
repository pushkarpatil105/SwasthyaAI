import json
from unittest.mock import patch

from django.core.cache import cache
from django.urls import reverse
from rest_framework.test import APITestCase
from accounts.models import User
from .chat import EMERGENCY_REPLY


@patch("screening.chat.HTTPConnection")
class HealthChatTests(APITestCase):
    url = reverse("health-chat")

    def setUp(self):
        cache.clear()
        self.patient = User.objects.create_user(username="patient1", email="p1@example.test", role="PATIENT")
        self.client.force_authenticate(self.patient)

    def send(self, message="What is a symptom?", **extra):
        return self.client.post(self.url, {"message": message, **extra}, format="json")

    def test_patient_only(self, connection):
        self.client.force_authenticate(None)
        self.assertIn(self.send().status_code, [401, 403])
        for role in ("DOCTOR", "ADMIN"):
            self.client.force_authenticate(User(username=role, role=role))
            self.assertEqual(self.send().status_code, 403)
        connection.assert_not_called()

    def test_reject_bad_inputs(self, connection):
        for data in ({"message": " "}, {"message": "a"*1001}, {"history": "free text"},
                     {"history": [{"role": "system", "content": "test"}]},
                     {"history": [{"role": "user", "content": "test"}]*11}, {"hospitalId": "1"}):
            self.assertEqual(self.send(**data).status_code, 400)
        connection.assert_not_called()

    def test_emergency_precedes_model(self, connection):
        for msg in ("I can't breathe", "I am having chest pain", "Severe bleeding"):
            self.assertEqual(self.send(msg).data["reply"], EMERGENCY_REPLY)
        connection.assert_not_called()

    def test_context_and_isolation(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"response":" Example answer "}'
        history = [{"role": "user", "content": "first question"}, {"role": "bot", "content": "answer"}]
        result = self.send("follow up", history=history)
        self.assertEqual(result.data, {"reply": "Example answer"})
        self.assertIn("no-store", result["Cache-Control"])
        args = connection.return_value.request.call_args.args
        self.assertEqual(args[:2], ("POST", "/api/generate"))
        payload = json.loads(args[2])
        self.assertEqual(json.loads(payload["prompt"]), {"history": history, "user": "follow up"})
        self.assertNotIn(self.patient.email, args[2])
        self.client.force_authenticate(User.objects.create_user(username="p2", email="p2@example.test", role="PATIENT"))
        self.send()
        self.assertNotIn("first question", connection.return_value.request.call_args.args[2])

    def test_model_failures_are_safe(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        for raw in (b"secret stack trace", b'{}', b'{"response":" "}', b'{"response":"partial","done_reason":"length"}'):
            response.read.return_value = raw
            self.assertEqual(self.send().status_code, 503)
        connection.return_value.request.side_effect = TimeoutError("private detail")
        result = self.send()
        self.assertEqual(result.status_code, 503)
        self.assertNotIn("private detail", str(result.data))

    def test_request_limit(self, connection):
        for _ in range(10):
            self.send("chest pain")
        self.assertEqual(self.send().status_code, 429)
        connection.assert_not_called()
