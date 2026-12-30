import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import tests.util
import dragoman
from homeplug import HomePlugBackend, pair_rates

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
            with self.assertLogs("dragoman.switch", "INFO") as logs:
                pair.tick()
                pair.tick()
            self.assertEqual([r.getMessage() for r in logs.records],
                             ["HomePlug PHY: PLC 1 TX 153 RX 117 Mbps; PLC 2 TX 117 RX 153 Mbps"])
            self.assertFalse(pair.offline())
            state = dict(adopted=False, cfgversion="?", inform_url="http://192.0.2.1:8080/inform")
            body = dragoman.payload(state, pair, "192.0.2.2")
            self.assertEqual([p["name"] for p in body["port_table"]],
                             ["PLC 1 TX 153 RX 117 Mbps", "PLC 2 TX 117 RX 153 Mbps"])
            self.assertFalse(body["lldp_table"])
            for port in body["port_table"]:
                self.assertFalse(port["mac_table"])
                self.assertFalse({"speed", "media", "is_uplink"} & port.keys())
            self.assertNotIn("02:00:00:00:00:03", str(body))
            os.utime(path, (1, 1))
            pair.tick()
            self.assertTrue(pair.offline())

    def test_lost_reply_does_not_refresh_last_good_reading(self):
        with tempfile.TemporaryDirectory() as directory, patch("homeplug.time.time") as now:
            path = Path(directory) / "pair"
            pair = HomePlugBackend(path, A, B)
            first = reply(A, B, 153, 117)
            sample = first + reply(B, A, 117, 153)
            path.write_text(sample)
            os.utime(path, (100, 100))
            now.return_value = 130
            pair.tick()
            ports = pair.table()
            path.write_text(first)
            os.utime(path, (140, 140))
            with self.assertLogs("dragoman.switch", "INFO") as logs:
                for now.return_value in (140, 190):
                    pair.tick()
                    self.assertEqual(pair.table(), ports)
                    self.assertIsNone(pair.problem())
                self.assertTrue(pair.table_stale)
                now.return_value = 191
                pair.tick()
                self.assertTrue(pair.offline())
                self.assertTrue(pair.problem())
                path.unlink()
                pair.tick()
            self.assertEqual(len(logs.output), 2)
            path.write_text(sample.replace("153", "162"))
            os.utime(path, (191, 191))
            pair.tick()
            self.assertFalse(pair.offline())
            self.assertIn("TX 162", pair.table()[0]["name"])
            self.assertFalse(pair.table_stale)

    def test_alternate_rate(self):
        sample = reply(B, A, 117, 153) + reply(A, B, 153, 117)
        self.assertEqual(pair_rates(sample.replace("Primary", "Alternate", 1), A, B),
                         ([153, 117], [117, 153]))
