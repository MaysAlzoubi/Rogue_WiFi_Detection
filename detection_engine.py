from wifi_scanner import WiFiScanner
from database import Database


class DetectionEngine:
    """
    Main detection engine for the Rogue Wi-Fi Detection System.

    Workflow:
        1. Scan nearby Wi-Fi networks.
        2. Compare each BSSID with trusted networks.
        3. Save detected AP information.
        4. Generate an alert for suspicious APs.
    """

    def __init__(self):

        self.scanner = WiFiScanner()
        self.database = Database()

    # ======================================================
    # RUN DETECTION
    # ======================================================

    def run_detection(self):

        print()
        print("=" * 65)
        print("          ROGUE Wi-Fi DETECTION SYSTEM")
        print("              Detection Engine")
        print("=" * 65)
        print()

        print("Starting Wi-Fi scan...")
        print()

        # --------------------------------------------------
        # SCAN
        # --------------------------------------------------

        result = self.scanner.scan()

        if not result["success"]:

            print("SCAN ERROR:")
            print(result["error"])

            return {
                "success": False,
                "error": result["error"],
                "networks": []
            }

        networks = result["networks"]

        if not networks:

            print("No Wi-Fi access points detected.")

            return {
                "success": True,
                "error": None,
                "networks": []
            }

        print(
            f"Detected {len(networks)} "
            f"access point(s)."
        )

        print()

        # --------------------------------------------------
        # ANALYZE EACH ACCESS POINT
        # --------------------------------------------------

        results = []

        trusted_count = 0
        suspicious_count = 0

        for network in networks:

            ssid = network["ssid"]
            bssid = network["bssid"]
            signal = network["signal"]
            channel = network["channel"]
            authentication = network["authentication"]
            encryption = network["encryption"]

            # ----------------------------------------------
            # CHECK TRUSTED NETWORK
            # ----------------------------------------------

            is_trusted = self.database.is_trusted(
                bssid
            )

            if is_trusted:

                status = "Trusted"

                trusted_count += 1

            else:

                status = "Suspicious"

                suspicious_count += 1

            # ----------------------------------------------
            # SAVE DETECTED AP
            # ----------------------------------------------

            self.database.save_detected_ap(
                ssid=ssid,
                bssid=bssid,
                signal=signal,
                channel=channel,
                authentication=authentication,
                encryption=encryption,
                status=status
            )

            # ----------------------------------------------
            # CREATE ALERT
            # ----------------------------------------------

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

            # ----------------------------------------------
            # STORE RESULT
            # ----------------------------------------------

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

        # --------------------------------------------------
        # DISPLAY RESULTS
        # --------------------------------------------------

        print("-" * 65)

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

            print("-" * 65)

        # --------------------------------------------------
        # SUMMARY
        # --------------------------------------------------

        print()
        print("Detection Summary")
        print("-" * 35)

        print(
            f"Total APs:       {len(networks)}"
        )

        print(
            f"Trusted APs:     {trusted_count}"
        )

        print(
            f"Suspicious APs:  {suspicious_count}"
        )

        print("-" * 35)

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

        return {
            "success": True,
            "error": None,
            "networks": results,
            "total": len(networks),
            "trusted": trusted_count,
            "suspicious": suspicious_count
        }


# ==========================================================
# TEST DETECTION ENGINE
# ==========================================================

if __name__ == "__main__":

    engine = DetectionEngine()

    engine.run_detection()