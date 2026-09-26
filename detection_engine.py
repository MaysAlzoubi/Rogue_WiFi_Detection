from wifi_scanner import WiFiScanner
from database import Database


class DetectionEngine:
    """
    Main detection engine for the Rogue Wi-Fi Access Point Detection System.

    Workflow:
        1. Scan all nearby Wi-Fi access points.
        2. Compare each BSSID with the trusted network list.
        3. Classify each AP as Trusted or Suspicious.
        4. Save detected AP information.
        5. Generate an alert for suspicious APs.
    """

    def __init__(self):
        self.scanner = WiFiScanner()
        self.database = Database()

    # ======================================================
    # RUN DETECTION
    # ======================================================

    def run_detection(self):

        print()
        print("=" * 70)
        print("        ROGUE WI-FI DETECTION SYSTEM")
        print("              DETECTION ENGINE")
        print("=" * 70)
        print()

        print("Starting Wi-Fi scan...")
        print("Scanning all nearby access points...")
        print()

        # --------------------------------------------------
        # SCAN NEARBY WI-FI
        # --------------------------------------------------

        result = self.scanner.scan()

        if not result["success"]:

            print("SCAN ERROR:")
            print(result["error"])

            return {
                "success": False,
                "error": result["error"],
                "networks": [],
                "total": 0,
                "trusted": 0,
                "suspicious": 0
            }

        networks = result.get(
            "networks",
            []
        )

        # --------------------------------------------------
        # NO NETWORKS FOUND
        # --------------------------------------------------

        if not networks:

            print("No Wi-Fi access points detected.")

            return {
                "success": True,
                "error": None,
                "networks": [],
                "total": 0,
                "trusted": 0,
                "suspicious": 0
            }

        print(
            f"Detected {len(networks)} "
            f"access point(s)."
        )

        print()

        # --------------------------------------------------
        # ANALYZE EVERY ACCESS POINT
        # --------------------------------------------------

        results = []

        trusted_count = 0
        suspicious_count = 0

        for network in networks:

            ssid = network.get(
                "ssid",
                "Hidden Network"
            )

            bssid = network.get(
                "bssid",
                ""
            ).strip().upper()

            signal = network.get(
                "signal",
                0
            )

            channel = network.get(
                "channel",
                None
            )

            authentication = network.get(
                "authentication"
            )

            encryption = network.get(
                "encryption"
            )

            # --------------------------------------------------
            # CHECK TRUSTED NETWORK
            # --------------------------------------------------

            is_trusted = self.database.is_trusted(
                bssid
            )

            if is_trusted:

                status = "Trusted"
                trusted_count += 1

            else:

                status = "Suspicious"
                suspicious_count += 1

            # --------------------------------------------------
            # SAVE DETECTED ACCESS POINT
            # --------------------------------------------------

            self.database.save_detected_ap(
                ssid=ssid,
                bssid=bssid,
                signal=signal,
                channel=channel,
                authentication=authentication,
                encryption=encryption,
                status=status
            )

            # --------------------------------------------------
            # CREATE ALERT FOR SUSPICIOUS AP
            # --------------------------------------------------

            if status == "Suspicious":

                message = (
                    "An unknown wireless access point "
                    "was detected."
                )

                self.database.create_alert(
                    ssid=ssid,
                    bssid=bssid,
                    signal=signal,
                    alert_type="Suspicious Access Point",
                    message=message
                )

            # --------------------------------------------------
            # STORE RESULT
            # --------------------------------------------------

            results.append(
                {
                    "ssid": ssid,
                    "bssid": bssid,
                    "signal": signal,
                    "channel": channel,
                    "authentication": authentication,
                    "encryption": encryption,
                    "status": status
                }
            )

        # ======================================================
        # DISPLAY RESULTS IN TERMINAL
        # ======================================================

        print("-" * 70)

        for index, network in enumerate(
            results,
            start=1
        ):

            print(
                f"AP #{index}"
            )

            print(
                f"SSID: {network['ssid']}"
            )

            print(
                f"BSSID: {network['bssid']}"
            )

            print(
                f"Signal: {network['signal']}%"
            )

            print(
                f"Channel: {network['channel']}"
            )

            print(
                f"Status: {network['status']}"
            )

            print("-" * 70)

        # ======================================================
        # DETECTION SUMMARY
        # ======================================================

        print()

        print("Detection Summary")
        print("-" * 40)

        print(
            f"Total APs:       {len(results)}"
        )

        print(
            f"Trusted APs:     {trusted_count}"
        )

        print(
            f"Suspicious APs:  {suspicious_count}"
        )

        print("-" * 40)

        if suspicious_count > 0:

            print(
                "WARNING: Suspicious "
                "access point(s) detected!"
            )

        else:

            print(
                "No suspicious access points detected."
            )

        print()

        # ======================================================
        # RETURN RESULT TO DASHBOARD
        # ======================================================

        return {
            "success": True,
            "error": None,
            "networks": results,
            "total": len(results),
            "trusted": trusted_count,
            "suspicious": suspicious_count
        }


# ==========================================================
# TEST DETECTION ENGINE
# ==========================================================

if __name__ == "__main__":

    engine = DetectionEngine()

    result = engine.run_detection()

    print()
    print("=" * 70)
    print("Detection engine test completed.")
    print("=" * 70)