import serial
import time


class SpexController:

    def __init__(self, port="COM4", baudrate=9600):
        self.arduino = serial.Serial(
            port=port,
            baudrate=baudrate,
            timeout=0.1
        )

    def motor_busy(self, timeout=15.0):
            inicio = time.monotonic()
            while time.monotonic() - inicio < timeout:
                if self.arduino.in_waiting:
                    resposta = self.arduino.readline().decode(
                        "utf-8", errors="ignore"
                    ).strip()
                    if resposta in ("DONE", "UPPER LIMIT", "LOWER LIMIT"):
                        return True
                time.sleep(0.005)
        
    def move(self, steps, timeout=15.0):
        self.arduino.reset_input_buffer()
        self.arduino.write(f"{steps}\r\n".encode())
        inicio = time.monotonic()
        while time.monotonic() - inicio < timeout:
            resposta = self.arduino.readline().decode(
                "utf-8", errors="ignore"
            ).strip()
            if resposta == "DONE":
                return True

        raise TimeoutError("Tempo limite de movimentação excedido.")

    def close(self):
        if self.arduino.is_open:
            self.arduino.close()