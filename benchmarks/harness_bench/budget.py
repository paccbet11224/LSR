"""Conservative, shared HTTP-attempt reservation across every child session."""

import json

from lsr.errors import BudgetExceeded


class AttemptMeter:
    def __init__(
        self, max_tokens, context_window, max_output_tokens, max_cost=None, maximum_rate=None
    ):
        self.max_tokens = max_tokens
        self.reservation = context_window + max_output_tokens
        self.max_cost = max_cost
        self.maximum_rate = maximum_rate
        self.records = {}
        self.next_id = 0

    @property
    def consumed(self):
        return sum(
            v["actual"] if v["actual"] is not None else v["reserved"] for v in self.records.values()
        )

    def reserve(self):
        future = self.consumed + self.reservation
        if future > self.max_tokens:
            raise BudgetExceeded("Aggregate HTTP token reservation exhausted")
        if self.max_cost is not None and (
            self.maximum_rate is None or future * self.maximum_rate / 1e6 > self.max_cost
        ):
            raise BudgetExceeded("Aggregate HTTP cost reservation exhausted")
        self.next_id += 1
        self.records[self.next_id] = {"reserved": self.reservation, "actual": None}
        return self.next_id

    def settle(self, key, total):
        if total < 0 or total > self.records[key]["reserved"]:
            raise BudgetExceeded(
                "Provider usage violated configured maximum context/output contract"
            )
        self.records[key]["actual"] = total

    async def before_http(self, request):
        request.extensions["hb_reservation"] = self.reserve()

    async def after_http(self, response):
        await response.aread()
        try:
            usage = json.loads(response.content).get("usage")
            if isinstance(usage, dict) and isinstance(usage.get("total_tokens"), int):
                self.settle(response.request.extensions["hb_reservation"], usage["total_tokens"])
        except (ValueError, KeyError, TypeError):
            pass  # Unknown responses retain the full conservative reservation.
