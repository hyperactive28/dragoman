import os
import tempfile
import unittest
from pathlib import Path

import tests.util
import dragoman
from homeplug import HomePlugBackend

A, B = "02:00:00:00:00:01", "02:00:00:00:00:02"


def reply(src, peer, tx, rx):
    return f"""source address = {src}
    network->STATIONS = 1
        station->MAC = {peer}
        station->BDA = 02:00:00:00:00:03
        station->AvgPHYDR_TX = {tx} mbps Primary
        station->AvgPHYDR_RX = {rx} mbps Primary
"""


class HomePlugTest(unittest.TestCase):
    def test_snapshot_to_inform(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pair"
            pair = HomePlugBackend(path, A, B)
            sample = reply(B, A, 117, 153) + reply(A, B, 153, 117)
            for bad in (None, sample[:80], sample.replace(B, A), sample.replace("153", "-1"),
                        sample.replace("STATIONS = 1", "STATIONS = 2")):
                if bad is not None:
                    path.write_text(bad)
                pair.tick()
                self.assertTrue(pair.offline())
            path.write_text(sample)
            pair.tick()
            self.assertFalse(pair.offline())
            state = dict(adopted=False, cfgversion="?", inform_url="http://192.0.2.1:8080/inform")
            body = dragoman.payload(state, pair, "192.0.2.2")
            self.assertEqual([p["name"] for p in body["port_table"]],
                             ["PLC 1 TX 153 RX 117 Mbps", "PLC 2 TX 117 RX 153 Mbps"])
            self.assertFalse(body["lldp_table"])
            self.assertNotIn("02:00:00:00:00:03", str(body))
            os.utime(path, (1, 1))
            pair.tick()
            self.assertTrue(pair.offline())
