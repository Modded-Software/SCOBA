"""Requests and the upscaler's worker: waiting jobs fail or are waited for (R-HD-120 to 123)."""

from __future__ import annotations

from hdtex.core import requests
from hdtex.core.interfaces import FAILED
from hdtex.core.requests import RequestError

from testkit.tests.textures.test_requests import RequestCase


class WorkerTest(RequestCase):
    def test_jobs_that_wait_with_no_worker_fail_the_request_with_the_reason(
        self,
    ) -> None:
        self.add()
        self.runner.hold = True
        self.runner.no_worker = "no worker runs on the queue /q"
        waits: list[float] = []
        with self.assertRaises(RequestError) as failed:
            self.make(wait=waits.append)
        self.assertIn(
            "2 jobs waited 30 s and no worker runs on the queue /q",
            str(failed.exception),
        )
        self.assertEqual(sum(waits), requests.IDLE_LIMIT_SECONDS)
        self.assertEqual(
            self.runner.looks, 4, "one look every ten seconds, not one per poll"
        )
        self.assertEqual(self.read()["state"], FAILED)
        self.assertIsNone(self.entry())

    def test_jobs_that_wait_behind_a_worker_are_waited_for(self) -> None:
        self.add()
        self.runner.hold = True
        waits: list[float] = []

        def wait(seconds: float) -> None:
            waits.append(seconds)
            if sum(waits) > 3 * requests.IDLE_LIMIT_SECONDS:
                self.runner.advance()

        self.assertEqual(self.make(wait=wait)["size"], [256, 256])
        self.assertGreater(sum(waits), 3 * requests.IDLE_LIMIT_SECONDS)

    def test_a_worker_that_starts_in_time_is_waited_for(self) -> None:
        self.add()
        self.runner.hold = True
        self.runner.no_worker = "no worker runs"
        waits: list[float] = []

        def wait(seconds: float) -> None:
            waits.append(seconds)
            if sum(waits) >= requests.IDLE_LIMIT_SECONDS - requests.IDLE_LOOK_SECONDS:
                self.runner.no_worker = ""
                self.runner.advance()

        self.assertEqual(self.make(wait=wait)["size"], [256, 256])

    def test_a_second_request_for_a_plane_waits_for_the_job_that_is_asked_for(
        self,
    ) -> None:
        self.add()
        self.runner.hold = True
        self.runner.no_worker = "no worker runs"
        with self.assertRaises(RequestError):
            self.make()
        self.assertEqual(len(self.runner.asked), 2)
        self.runner.no_worker = ""
        self.assertEqual(
            self.make(wait=lambda _seconds: self.runner.advance())["size"], [256, 256]
        )
        self.assertEqual(len(self.runner.asked), 2, "no job is asked for twice")
