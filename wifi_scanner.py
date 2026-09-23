import subprocess
import re


class WiFiScanner:

    def scan(self):
        """
        Scan nearby Wi-Fi access points using Windows netsh.
        """

        try:
            result = subprocess.run(
                [
                    "netsh",
                    "wlan",
                    "show",
                    "networks",
                    "mode=bssid"
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore"
            )

        except FileNotFoundError:

            return {
                "success": False,
                "error": "Windows netsh command was not found.",
                "networks": []
            }

        if result.returncode != 0:

            return {
                "success": False,
                "error": (
                    result.stderr.strip()
                    or "Unable to scan Wi-Fi networks."
                ),
                "networks": []
            }

        networks = self.parse_output(
            result.stdout
        )

        return {
            "success": True,
            "error": None,
            "networks": networks
        }

    def parse_output(self, output):

        networks = []

        current_ssid = None
        current_authentication = None
        current_encryption = None

        lines = output.splitlines()

        for line in lines:

            stripped = line.strip()

            # SSID
            ssid_match = re.match(
                r"^SSID\s+\d+\s*:\s*(.*)$",
                stripped,
                re.IGNORECASE
            )

            if ssid_match:

                current_ssid = (
                    ssid_match.group(1).strip()
                )

                current_authentication = None
                current_encryption = None

                continue

            # Authentication
            auth_match = re.match(
                r"^Authentication\s*:\s*(.*)$",
                stripped,
                re.IGNORECASE
            )

            if auth_match:

                current_authentication = (
                    auth_match.group(1).strip()
                )

                continue

            # Encryption
            encryption_match = re.match(
                r"^Encryption\s*:\s*(.*)$",
                stripped,
                re.IGNORECASE
            )

            if encryption_match:

                current_encryption = (
                    encryption_match.group(1).strip()
                )

                continue

            # BSSID / MAC
            bssid_match = re.search(
                r"BSSID\s+\d+\s*:\s*"
                r"([0-9A-Fa-f]{2}"
                r"(?::[0-9A-Fa-f]{2}){5})",
                stripped,
                re.IGNORECASE
            )

            if bssid_match:

                bssid = (
                    bssid_match.group(1)
                    .upper()
                )

                networks.append(
                    {
                        "ssid": (
                            current_ssid
                            if current_ssid
                            else "Hidden Network"
                        ),
                        "bssid": bssid,
                        "signal": None,
                        "channel": None,
                        "authentication": (
                            current_authentication
                        ),
                        "encryption": (
                            current_encryption
                        )
                    }
                )

                continue

            # Signal
            signal_match = re.search(
                r"Signal\s*:\s*(\d+)\s*%",
                stripped,
                re.IGNORECASE
            )

            if signal_match and networks:

                networks[-1]["signal"] = int(
                    signal_match.group(1)
                )

                continue

            # Channel
            channel_match = re.search(
                r"Channel\s*:\s*(\d+)",
                stripped,
                re.IGNORECASE
            )

            if channel_match and networks:

                networks[-1]["channel"] = int(
                    channel_match.group(1)
                )


        return networks


# ==========================================================
# TEST
# ==========================================================

if __name__ == "__main__":

    scanner = WiFiScanner()

    print()
    print("=" * 60)
    print("       ROGUE Wi-Fi DETECTION SYSTEM")
    print("              Wi-Fi Scanner")
    print("=" * 60)
    print()

    print("Scanning nearby Wi-Fi networks...")
    print()

    result = scanner.scan()

    if not result["success"]:

        print("ERROR:")
        print(result["error"])

    else:

        networks = result["networks"]

        if not networks:

            print(
                "No Wi-Fi networks were detected."
            )

        else:

            print(
                f"Detected {len(networks)} "
                f"access point(s)."
            )

            print()

            for index, network in enumerate(
                networks,
                start=1
            ):

                print("-" * 60)

                print(
                    f"AP #{index}"
                )

                print(
                    f"SSID: "
                    f"{network['ssid']}"
                )

                print(
                    f"BSSID: "
                    f"{network['bssid']}"
                )

                print(
                    f"Signal: "
                    f"{network['signal']}%"
                )

                print(
                    f"Channel: "
                    f"{network['channel']}"
                )

                print(
                    f"Authentication: "
                    f"{network['authentication']}"
                )

                print(
                    f"Encryption: "
                    f"{network['encryption']}"
                )

            print("-" * 60)