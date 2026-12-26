
#!/usr/bin/env python3

import serial
import time
import sys

PORT = "/dev/ttyUSB0"
BAUDRATE = 38400
TIMEOUT = 3

def send_command(elm, command, delay=1.0):
    elm.reset_input_buffer()

    elm.write((command + "\r").encode("ascii"))
    elm.flush()

    time.sleep(delay)

    response = elm.read_until(b">")

    return response.decode("ascii", errors="replace")


def main():
    print("=" * 55)
    print("          ELM327 SERIAL IDENTIFICATION")
    print("=" * 55)

    print(f"\nPort     : {PORT}")
    print(f"Baudrate : {BAUDRATE}")

    try:
        with serial.Serial(
            port=PORT,
            baudrate=BAUDRATE,
            timeout=TIMEOUT,
            write_timeout=TIMEOUT,
            rtscts=False,
            dsrdtr=False,
            xonxoff=False
        ) as elm:

            print("\n[1] Serial port opened successfully")

            time.sleep(2)
            elm.reset_input_buffer()

            commands = [
                ("Reset", "ATZ", 2.0),
                ("Disable Echo", "ATE0", 0.5),
                ("Disable Linefeed", "ATL0", 0.5),
                ("Disable Spaces", "ATS0", 0.5),
                ("Device Identification", "ATI", 1.0),
                ("Alternative Identification", "AT@1", 1.0),
                ("Protocol Description", "ATDP", 1.0),
                ("Protocol Number", "ATDPN", 1.0),
                ("Adapter Voltage", "ATRV", 1.0),
            ]

            for label, command, delay in commands:
                response = send_command(
                    elm,
                    command,
                    delay
                )

                print("\n" + "-" * 55)
                print(f"TEST     : {label}")
                print(f"COMMAND  : {command}")
                print(f"RESPONSE : {response!r}")

                if not response.strip():
                    print("STATUS   : NO RESPONSE")
                elif "?" in response:
                    print("STATUS   : COMMAND NOT RECOGNIZED")
                else:
                    print("STATUS   : RESPONSE RECEIVED")

            print("\n" + "=" * 55)
            print("IDENTIFICATION COMPLETED")
            print("=" * 55)

    except serial.SerialException as e:
        print(f"\nSERIAL ERROR: {e}")
        sys.exit(1)

    except Exception as e:
        print(f"\nERROR: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
