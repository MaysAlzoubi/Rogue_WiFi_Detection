import ctypes

import sys

import time

from ctypes import wintypes





# ==========================================================

# Windows WLAN API Structures

# ==========================================================



class GUID(ctypes.Structure):

    _fields_ = [

        ("Data1", wintypes.DWORD),

        ("Data2", wintypes.WORD),

        ("Data3", wintypes.WORD),

        ("Data4", ctypes.c_ubyte * 8),

    ]





class WLAN_INTERFACE_INFO(ctypes.Structure):

    _fields_ = [

        ("InterfaceGuid", GUID),

        ("strInterfaceDescription", wintypes.WCHAR * 256),

        ("isState", wintypes.DWORD),

    ]





class DOT11_SSID(ctypes.Structure):

    _fields_ = [

        ("uSSIDLength", wintypes.ULONG),

        ("ucSSID", ctypes.c_ubyte * 32),

    ]





class WLAN_RATE_SET(ctypes.Structure):

    _fields_ = [

        ("uRateSetLength", wintypes.ULONG),

        ("usRateSet", wintypes.USHORT * 126),

    ]





class WLAN_BSS_ENTRY(ctypes.Structure):

    _fields_ = [

        ("dot11Ssid", DOT11_SSID),

        ("uPhyId", wintypes.ULONG),

        ("dot11Bssid", ctypes.c_ubyte * 6),

        ("dot11BssType", wintypes.DWORD),

        ("dot11BssPhyType", wintypes.DWORD),

        ("lRssi", wintypes.LONG),

        ("uLinkQuality", wintypes.ULONG),

        ("bInRegDomain", wintypes.BOOL),

        ("usBeaconPeriod", wintypes.USHORT),

        ("ullTimestamp", ctypes.c_ulonglong),

        ("ullHostTimestamp", ctypes.c_ulonglong),

        ("usCapabilityInformation", wintypes.USHORT),

        ("ulChCenterFrequency", wintypes.ULONG),

        ("wlanRateSet", WLAN_RATE_SET),

        ("ulIeOffset", wintypes.ULONG),

        ("ulIeSize", wintypes.ULONG),

    ]





# ==========================================================

# Wi-Fi Scanner

# ==========================================================



class WiFiScanner:



    def __init__(self):



        if sys.platform != "win32":

            raise RuntimeError(

                "This Wi-Fi scanner requires Windows."

            )



        # Windows WLAN API

        self.wlan = ctypes.WinDLL(

            "wlanapi.dll",

            use_last_error=True

        )



        self._configure_api()



    # ======================================================

    # Configure Windows WLAN API

    # ======================================================



    def _configure_api(self):



        # WlanOpenHandle

        self.wlan.WlanOpenHandle.argtypes = [

            wintypes.DWORD,

            ctypes.c_void_p,

            ctypes.POINTER(wintypes.DWORD),

            ctypes.POINTER(wintypes.HANDLE),

        ]



        self.wlan.WlanOpenHandle.restype = wintypes.DWORD



        # WlanEnumInterfaces

        self.wlan.WlanEnumInterfaces.argtypes = [

            wintypes.HANDLE,

            ctypes.c_void_p,

            ctypes.POINTER(ctypes.c_void_p),

        ]



        self.wlan.WlanEnumInterfaces.restype = wintypes.DWORD



        # WlanScan

        self.wlan.WlanScan.argtypes = [

            wintypes.HANDLE,

            ctypes.POINTER(GUID),

            ctypes.c_void_p,

            ctypes.c_void_p,

            ctypes.c_void_p,

        ]



        self.wlan.WlanScan.restype = wintypes.DWORD



        # WlanGetNetworkBssList

        self.wlan.WlanGetNetworkBssList.argtypes = [

            wintypes.HANDLE,

            ctypes.POINTER(GUID),

            ctypes.c_void_p,

            wintypes.DWORD,

            wintypes.BOOL,

            ctypes.c_void_p,

            ctypes.POINTER(ctypes.c_void_p),

        ]



        self.wlan.WlanGetNetworkBssList.restype = wintypes.DWORD



        # WlanFreeMemory

        self.wlan.WlanFreeMemory.argtypes = [

            ctypes.c_void_p

        ]



        self.wlan.WlanFreeMemory.restype = None



        # WlanCloseHandle

        self.wlan.WlanCloseHandle.argtypes = [

            wintypes.HANDLE,

            ctypes.c_void_p,

        ]



        self.wlan.WlanCloseHandle.restype = wintypes.DWORD



    # ======================================================

    # Convert Frequency to Wi-Fi Channel

    # ======================================================



    @staticmethod

    def frequency_to_channel(frequency_khz):



        mhz = frequency_khz / 1000



        # 2.4 GHz

        if mhz == 2484:

            return 14



        if 2412 <= mhz <= 2472:

            return round((mhz - 2407) / 5)



        # 5 GHz

        if 5000 <= mhz < 5950:

            return round((mhz - 5000) / 5)



        # 6 GHz

        if 5955 <= mhz <= 7115:

            return round((mhz - 5950) / 5)



        return None



    # ======================================================

    # Convert Windows SSID to Text

    # ======================================================



    @staticmethod

    def decode_ssid(ssid):



        length = min(

            int(ssid.uSSIDLength),

            32

        )



        raw = bytes(

            ssid.ucSSID[:length]

        )



        if not raw:

            return "Hidden Network"



        return raw.decode(

            "utf-8",

            errors="replace"

        )



    # ======================================================

    # Format BSSID

    # ======================================================



    @staticmethod

    def format_bssid(bssid):



        return ":".join(

            f"{byte:02X}"

            for byte in bssid

        )



    # ======================================================

    # Windows Error Message

    # ======================================================



    @staticmethod

    def error_message(operation, code):



        try:

            message = ctypes.FormatError(code).strip()

        except Exception:

            message = "Unknown Windows error."



        return (

            f"{operation} failed "

            f"({code}): {message}"

        )



    # ======================================================

    # Get Wi-Fi Interfaces

    # ======================================================



    def get_interfaces(

        self,

        handle

    ):



        interface_list_pointer = ctypes.c_void_p()



        code = self.wlan.WlanEnumInterfaces(

            handle,

            None,

            ctypes.byref(

                interface_list_pointer

            ),

        )



        if code != 0:



            raise RuntimeError(

                self.error_message(

                    "WlanEnumInterfaces",

                    code

                )

            )



        if not interface_list_pointer.value:



            return []



        try:



            # WLAN_INTERFACE_INFO_LIST:

            #

            # DWORD dwNumberOfItems

            # DWORD dwIndex

            # WLAN_INTERFACE_INFO InterfaceInfo[1]

            #

            # The first interface starts after 8 bytes.



            interface_count = ctypes.cast(

                interface_list_pointer,

                ctypes.POINTER(

                    wintypes.DWORD

                )

            )[0]



            if interface_count == 0:

                return []



            interfaces_address = (

                interface_list_pointer.value

                + 8

            )



            interfaces = (

                WLAN_INTERFACE_INFO

                * interface_count

            ).from_address(

                interfaces_address

            )



            return list(interfaces)



        finally:



            self.wlan.WlanFreeMemory(

                interface_list_pointer

            )



    # ======================================================

    # Scan

    # ======================================================




    @staticmethod
    def _parse_security_ies(ie_data, capability_information):
        """
        Read 802.11 information elements and identify the advertised
        authentication/security mode. Returns (security, authentication,
        encryption).
        """
        privacy_enabled = bool(int(capability_information) & 0x0010)
        rsn_found = False
        wpa_vendor_found = False
        akm_types = set()
        cipher_types = set()

        def parse_rsn_body(body, is_wpa=False):
            # RSN element: version, group cipher, pairwise suites,
            # AKM suites, then optional capabilities/PMKID/group-management.
            offset = 4 if is_wpa else 0
            if len(body) < offset + 2:
                return
            version = int.from_bytes(body[offset:offset + 2], "little")
            if version != 1:
                return
            offset += 2

            # Group cipher suite (OUI + suite type).
            if len(body) < offset + 4:
                return
            group_suite = body[offset:offset + 4]
            if group_suite[:3] in (b"\x00\x0f\xac", b"\x00\x50\xf2"):
                cipher_types.add(group_suite[3])
            offset += 4

            if len(body) < offset + 2:
                return
            pairwise_count = int.from_bytes(body[offset:offset + 2], "little")
            offset += 2
            if pairwise_count > 64 or len(body) < offset + pairwise_count * 4 + 2:
                return
            for index in range(pairwise_count):
                suite = body[offset + index * 4: offset + (index + 1) * 4]
                if suite[:3] in (b"\x00\x0f\xac", b"\x00\x50\xf2"):
                    cipher_types.add(suite[3])
            offset += pairwise_count * 4

            akm_count = int.from_bytes(body[offset:offset + 2], "little")
            offset += 2
            if akm_count > 64 or len(body) < offset + akm_count * 4:
                return
            expected_oui = b"\x00\x50\xf2" if is_wpa else b"\x00\x0f\xac"
            for index in range(akm_count):
                suite = body[offset + index * 4: offset + (index + 1) * 4]
                if suite[:3] == expected_oui:
                    akm_types.add(suite[3])

        # Parse tagged information elements (Element ID, length, payload).
        offset = 0
        while offset + 2 <= len(ie_data):
            element_id = ie_data[offset]
            element_length = ie_data[offset + 1]
            offset += 2
            if offset + element_length > len(ie_data):
                break
            body = ie_data[offset:offset + element_length]
            offset += element_length

            if element_id == 48:  # RSN (WPA2/WPA3)
                rsn_found = True
                parse_rsn_body(body, is_wpa=False)
            elif element_id == 221 and len(body) >= 4:
                # WPA vendor-specific IE: OUI 00:50:F2, type 1.
                if body[:4] == b"\x00\x50\xf2\x01":
                    wpa_vendor_found = True
                    parse_rsn_body(body[4:], is_wpa=True)

        if 8 in akm_types:
            security = "WPA3"
            authentication = "WPA3-Personal (SAE)"
        elif rsn_found:
            security = "WPA2"
            if 2 in akm_types:
                authentication = "WPA2-Personal (PSK)"
            elif 1 in akm_types:
                authentication = "WPA2-Enterprise (802.1X)"
            else:
                authentication = "RSN"
        elif wpa_vendor_found:
            security = "WPA"
            authentication = "WPA-Personal/Enterprise"
        elif privacy_enabled:
            security = "WEP"
            authentication = "Legacy privacy (WEP)"
        else:
            security = "Open"
            authentication = "Open (no link-layer authentication)"

        cipher_names = {
            2: "TKIP",
            4: "AES-CCMP",
            8: "GCMP",
            9: "GCMP-256",
            10: "CCMP-256",
        }
        encryption = ", ".join(
            sorted({cipher_names[c] for c in cipher_types if c in cipher_names})
        )
        if not encryption:
            encryption = "WEP" if security == "WEP" else (
                "None" if security == "Open" else "Not identified"
            )

        return security, authentication, encryption

    @classmethod
    def _get_entry_security(cls, entry_address, entry):
        # ulIeOffset is relative to the beginning of WLAN_BSS_ENTRY.
        ie_offset = int(entry.ulIeOffset)
        ie_size = int(entry.ulIeSize)
        ie_data = b""
        if 0 < ie_size <= 65535 and ie_offset >= ctypes.sizeof(WLAN_BSS_ENTRY):
            try:
                ie_data = ctypes.string_at(entry_address + ie_offset, ie_size)
            except (ValueError, OSError):
                ie_data = b""
        return cls._parse_security_ies(
            ie_data,
            int(entry.usCapabilityInformation)
        )

    def scan(self):



        handle = wintypes.HANDLE()

        client_version = wintypes.DWORD()



        try:



            # ------------------------------------------------

            # Open Windows WLAN

            # ------------------------------------------------



            code = self.wlan.WlanOpenHandle(

                2,

                None,

                ctypes.byref(

                    client_version

                ),

                ctypes.byref(

                    handle

                ),

            )



            if code != 0:



                return {

                    "success": False,

                    "error": self.error_message(

                        "WlanOpenHandle",

                        code

                    ),

                    "networks": []

                }



            # ------------------------------------------------

            # Get Wi-Fi adapters

            # ------------------------------------------------



            interfaces = self.get_interfaces(

                handle

            )



            if not interfaces:



                return {

                    "success": False,

                    "error": (

                        "No Wi-Fi adapter was found."

                    ),

                    "networks": []

                }



            # ------------------------------------------------

            # Request a new scan

            # ------------------------------------------------



            scan_errors = []



            for interface in interfaces:



                # Skip only interfaces that are

                # completely not ready.



                if interface.isState == 0:

                    continue



                code = self.wlan.WlanScan(

                    handle,

                    ctypes.byref(

                        interface.InterfaceGuid

                    ),

                    None,

                    None,

                    None,

                )



                if code != 0:



                    scan_errors.append(

                        self.error_message(

                            "WlanScan",

                            code

                        )

                    )



            # ------------------------------------------------

            # Wait for Windows Wi-Fi scan

            # ------------------------------------------------



            time.sleep(5)



            # ------------------------------------------------

            # Read all Access Points

            # ------------------------------------------------



            networks = []

            seen_bssids = set()



            for interface in interfaces:



                if interface.isState == 0:

                    continue



                bss_list_pointer = ctypes.c_void_p()



                try:



                    code = (

                        self.wlan

                        .WlanGetNetworkBssList(

                            handle,

                            ctypes.byref(

                                interface.InterfaceGuid

                            ),

                            None,

                            3,

                            False,

                            None,

                            ctypes.byref(

                                bss_list_pointer

                            ),

                        )

                    )



                    if code != 0:



                        scan_errors.append(

                            self.error_message(

                                "WlanGetNetworkBssList",

                                code

                            )

                        )



                        continue



                    if not bss_list_pointer.value:

                        continue



                    # First DWORD:

                    # Total size

                    #

                    # Second DWORD:

                    # Number of BSS entries



                    bss_count = ctypes.cast(

                        bss_list_pointer,

                        ctypes.POINTER(

                            wintypes.DWORD

                        )

                    )[1]



                    if bss_count == 0:

                        continue



                    # BSS entries start after

                    # the first 8 bytes.



                    entries_address = (

                        bss_list_pointer.value

                        + 8

                    )



                    entries = (

                        WLAN_BSS_ENTRY

                        * bss_count

                    ).from_address(

                        entries_address

                    )



                    # ----------------------------------------

                    # Read every AP

                    # ----------------------------------------



                    for entry_index, entry in enumerate(entries):
                        entry_address = entries_address + entry_index * ctypes.sizeof(WLAN_BSS_ENTRY)



                        ssid = self.decode_ssid(

                            entry.dot11Ssid

                        )



                        bssid = self.format_bssid(

                            entry.dot11Bssid

                        )



                        # Remove duplicate BSSIDs

                        if bssid in seen_bssids:

                            continue



                        seen_bssids.add(

                            bssid

                        )



                        signal = int(

                            entry.uLinkQuality

                        )



                        channel = (

                            self.frequency_to_channel(

                                entry.ulChCenterFrequency

                            )

                        )



                        security, authentication, encryption = self._get_entry_security(
                            entry_address, entry
                        )

                        networks.append({
                            "ssid": ssid,
                            "bssid": bssid,
                            "signal": signal,
                            "channel": channel,
                            "security": security,
                            "authentication": authentication,
                            "encryption": encryption
                        })



                finally:



                    if bss_list_pointer.value:



                        self.wlan.WlanFreeMemory(

                            bss_list_pointer

                        )



            # ------------------------------------------------

            # Sort by signal strength

            # ------------------------------------------------



            networks.sort(

                key=lambda network:

                network["signal"],

                reverse=True

            )



            return {

                "success": True,

                "error": None,

                "networks": networks,

                "warnings": scan_errors

            }



        except Exception as error:



            return {

                "success": False,

                "error": str(error),

                "networks": []

            }



        finally:



            # ------------------------------------------------

            # Close WLAN handle

            # ------------------------------------------------



            if handle.value:



                self.wlan.WlanCloseHandle(

                    handle,

                    None

                )





# ==========================================================

# TEST

# ==========================================================



if __name__ == "__main__":



    print()

    print("=" * 70)

    print(

        "       ROGUE WI-FI ACCESS POINT DETECTION SYSTEM"

    )

    print(

        "                         WI-FI SCANNER"

    )

    print("=" * 70)

    print()



    print(

        "Using the computer's Wi-Fi adapter..."

    )



    print(

        "Scanning nearby Wi-Fi access points..."

    )



    print()



    try:



        scanner = WiFiScanner()



        result = scanner.scan()



        if not result["success"]:



            print("SCAN ERROR:")

            print(

                result["error"]

            )



        else:



            networks = result["networks"]



            print(

                f"Detected {len(networks)} "

                f"access point(s)."

            )



            print()



            for index, network in enumerate(

                networks,

                start=1

            ):



                print(

                    "-" * 70

                )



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



            print()

            print("=" * 70)



            if result.get("warnings"):



                print()

                print("Warnings:")



                for warning in result["warnings"]:



                    print(

                        warning

                    )



    except Exception as error:



        print()

        print("UNEXPECTED ERROR:")

        print(error)
