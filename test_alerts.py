from database import Database


def main():

    database = Database()

    alerts = database.get_alerts()

    print()
    print("=" * 70)
    print("              ROGUE Wi-Fi DETECTION SYSTEM")
    print("                     ALERTS")
    print("=" * 70)
    print()

    if not alerts:

        print("No alerts found.")

        return

    print(
        f"Total alerts: {len(alerts)}"
    )

    print()

    for index, alert in enumerate(
        alerts,
        start=1
    ):

        print("-" * 70)

        print(
            f"Alert #{index}"
        )

        print(
            f"SSID: {alert['ssid']}"
        )

        print(
            f"BSSID: {alert['bssid']}"
        )

        print(
            f"Signal: {alert['signal']}%"
        )

        print(
            f"Type: {alert['alert_type']}"
        )

        print(
            f"Message: {alert['message']}"
        )

        print(
            f"Created: {alert['created_at']}"
        )

        print(
            f"Status: {alert['status']}"
        )

    print("-" * 70)

    print()
    print("Alert system is working.")
    print()


if __name__ == "__main__":

    main()