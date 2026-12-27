"""Read a two-station plctool -m snapshot. No raw socket or device commands in the agent."""
import os
import re
import time

from backend import Backend


def pair_rates(text, first, second):
    rates = {}
    for block in text.lower().split("source address = ")[1:]:
        source = block.split("\n", 1)[0].strip()
        fields = {}
        for line in block.splitlines()[1:]:
            key, _, value = line.strip().partition(" = ")
            if key.startswith(("station->", "network->")):
                if key in fields:
                    raise ValueError("duplicate field")
                fields[key] = value
        if source in rates or fields.get("network->stations") != "1":
            raise ValueError("expected a single peer")
        speeds = []
        for direction in ("tx", "rx"):
            match = re.fullmatch(r"([0-9]{1,5}) mbps primary", fields.get("station->avgphydr_" + direction, ""))
            if not match:
                raise ValueError("missing or invalid primary PHY rate")
            speeds.append(int(match[1]))
        rates[source] = (fields.get("station->mac"), speeds)
    if (first == second or set(rates) != {first, second} or
            rates[first][0] != second or rates[second][0] != first):
        raise ValueError("expected reciprocal replies from the configured pair")
    return rates[first][1], rates[second][1]


class HomePlugBackend(Backend):
    features = frozenset({"device-ssh"})  # agent only

    def __init__(self, path, first, second):
        self.path = path
        self.pair = first.lower(), second.lower()
        self.rates = None

    def tick(self):
        self.rates = None
        try:
            with open(self.path, encoding="ascii") as snapshot:
                stat = os.fstat(snapshot.fileno())
                if stat.st_size > 65536 or not 0 <= time.time() - stat.st_mtime <= 90:
                    raise ValueError("oversized or expired snapshot")
                self.rates = pair_rates(snapshot.read(65536), *self.pair)
        except (OSError, ValueError) as exc:
            self.error = str(exc)

    def offline(self):
        return self.rates is None

    def problem(self):
        return getattr(self, "error", "no HomePlug reading") if self.offline() else None

    def table(self):
        return [dict(port_idx=i, name=f"PLC {i} TX {tx} RX {rx} Mbps", up=True, enable=True,
                     mac_table=[]) for i, (tx, rx) in enumerate(self.rates or (), 1)]

    def inform(self, body):
        body["if_table"] = []  # no measured Ethernet negotiation or counters
        return body

    def environment(self):
        return dict(has_temperature=False, general_temperature=None, has_fan=False, fan_level=None)

    def apply(self, system_cfg):
        return True  # acknowledge proxy config only; no path to the adapters
