# HomePlug pair (experimental, read only)

One virtual switch, two logical endpoints. Each port name gives that adapter’s transmit and receive PHY estimates in Mbps, not Ethernet speed or throughput. Up means reciprocal membership was observed, not that traffic passes. No UBB radio, client placement, Ethernet counters or LLDP claims. A bridged address is not a forwarding table. Controller configuration is acknowledged locally and never sent to hardware.

Use the normal agent settings with a distinct proxy MAC and a switch model in an isolated lab. Add:

```ini
DEVICE_BACKEND=homeplug
PLC_FIRST=02:00:00:00:00:01
PLC_SECOND=02:00:00:00:00:02
PLC_SNAPSHOT=/plc/pair
```

Replace the example addresses. On a trusted Linux host on the same Ethernet segment, use open-plc-utils with raw socket permission. Publish stdout only, in a dedicated directory readable by the agent (the snapshot may contain network identifiers). Mount the **directory** read-only at `/plc`, not the file: each successful sample replaces the inode. The agent needs neither raw sockets nor host networking.

```sh
# Set iface and the two MAC variables on the host. Run once per sample, e.g. every 30 seconds.
set -eu
umask 027
tmp=$(mktemp /srv/plc/.pair.XXXXXX)
trap 'rm -f "$tmp"' EXIT
timeout 5 plctool -i "${iface:?}" -t 350 -m "${PLC_FIRST:?}" "${PLC_SECOND:?}" > "$tmp"
chmod 640 "$tmp"  # use a directory with setgid group shared with the agent
mv -f "$tmp" /srv/plc/pair
```

Use lowercase `-m` only. Missing, expired (>90 seconds), malformed, mismatched or multi-peer samples suppress informs. Loss of monitoring does not prove a powerline failure.

Test basis: NetComm NP511 pair reporting QCA7420 1.1.1.1193-03-20140207-CS; anonymised reply fields replayed through the Python payload builder. No controller adoption or UI behaviour verified. A native Building Bridge personality would need a sanitised real UBB inform and lab validation of pairing and peer fields, not just a model name change.
